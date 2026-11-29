import os
import re
from dotenv import load_dotenv
from langdetect import DetectorFactory, detect
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize
import pandas as pd
import psycopg
from sklearn.feature_extraction.text import CountVectorizer
import spacy

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]

LEMMATIZER = WordNetLemmatizer()
STOP_WORDS = set(stopwords.words("english"))
DetectorFactory.seed = 0
nlp = spacy.load("pl_core_news_sm", disable=["parser", "ner"])

def get_text_from_db(conn) -> list[str]:
    final_data = []
    with conn.cursor() as cur:
        cur.execute("""
            SELECT expected_technologies, requirements
            FROM job_data
        """)
        for row in cur:
            expected_technologies, requirements = row
            tech_text = " ".join(expected_technologies or [])
            requ_text = " ".join(requirements or [])
            final_data.append(f"{tech_text} {requ_text}".strip())
    return final_data

def get_vocabulary(conn, min_occurrences: int = 5) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT LOWER(TRIM(tag)) AS clean_tag
            FROM job_data, unnest(expected_technologies) AS tag
            WHERE tag IS NOT NULL AND TRIM(tag) <> ''
            GROUP BY clean_tag
            HAVING COUNT(*) >= %s
            """,
            (min_occurrences,),
        )
        return [tag for (tag,) in cur]  
                    
def clean_english(text: str) -> str:       
    tokens = word_tokenize(text.lower())
    filteredTokens = [word for word in tokens if word not in STOP_WORDS and word.isalpha()]
    lemmatized = [LEMMATIZER.lemmatize(word) for word in filteredTokens]
    return " ".join(lemmatized)
def clean_polish(text: str) -> str:
    cleaned_text = nlp(text)
    return " ".join(token.lemma_.lower() 
        for token in cleaned_text if not token.is_stop and token.is_alpha
    )
def determine_language(text: str):   
    language = detect(text)
    if language == "en":
        return clean_english(text)
    elif language == "pl":
        return clean_polish(text)
    else:
        return ""
    
ALIASES = {
    "ms excel": "excel",
    "microsoft excel": "excel",
    "microsoft power bi": "power bi",
    "microsoft azure": "azure",
    "google cloud platform": "gcp",
    "apache airflow": "airflow",
    "rest api": "rest",
}

ALIAS_PATTERNS = [
    (re.compile(rf"\b{re.escape(alias)}\b"), canonical)
    for alias, canonical in ALIASES.items()
]

def apply_aliases(text: str) -> str:
    for pattern, canonical in ALIAS_PATTERNS:
        text = pattern.sub(canonical, text)
    return text

def main():
    with psycopg.connect(DATABASE_URL) as conn:
        raw_jobs = get_text_from_db(conn)
        raw_vocabulary = get_vocabulary(conn, 5)    
    vocabulary = sorted({ALIASES.get(tag, tag) for tag in raw_vocabulary})
    vectoriser = CountVectorizer(
            ngram_range=(1,3),
            binary=True,
            min_df=10,
            token_pattern=r"(?u)\b\w+\b",
            vocabulary=vocabulary,
        )
    clean_jobs = [apply_aliases(determine_language(job)) for job in raw_jobs]
    X = vectoriser.fit_transform(clean_jobs)
    words = vectoriser.get_feature_names_out()
    df_matrix = pd.DataFrame.sparse.from_spmatrix(X, columns=words)
    df_counts = df_matrix.sum(axis=0).sort_values(ascending=False)
    
    df_counts = df_counts.sparse.to_dense()
    zero_terms = df_counts[df_counts == 0].index

    for term in zero_terms:
        pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
        df_counts[term] = sum(bool(pattern.search(job)) for job in raw_jobs)

    df_counts = df_counts.sort_values(ascending=False)
    df_counts.to_json(
    "docs/data/nlp_counts.json",
    indent=4,
    force_ascii=False,
    )

if __name__=="__main__":
    main()