import asyncio
from multiprocessing import pool
import psycopg
from psycopg2 import connect
import psycopg_pool
import nltk #import nltk library
from nltk.tokenize import sent_tokenize
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords 
from nltk.stem import WordNetLemmatizer
from nltk import pos_tag # for part-of-speech recognition
from nltk import ne_chunk # named entity recognition / worked really bad
import spacy
from spacy.lang.pl.examples import sentences  
from langdetect import detect
from langdetect import DetectorFactory, LangDetectException
from sklearn.feature_extraction.text import CountVectorizer
import pandas as pd
import re
import json

# nltk.download('stopwords')
# nltk.download('averaged_perceptron_tagger')
# nltk.download('maxent_ne_chunker')
# nltk.download('maxent_ne_chunker')
# nltk.download('words')

connect = "dbname=jobdata user=postgres password=1234 host=localhost port=5432"

LEMMATIZER = WordNetLemmatizer()
STOP_WORDS = set(stopwords.words("english"))
DetectorFactory.seed = 0
nlp = spacy.load("pl_core_news_sm", disable=["parser", "ner"])

async def get_text_from_db(pool) -> list[str]:
    final_data = []
    async with pool.connection() as conn:
            async with conn.cursor() as acur:
                await acur.execute("""
                SELECT expected_technologies, requirements
                FROM job_data
                """)
                async for row in acur:
                    expected_technologies, requirements = row
                    tech_text = " ".join(expected_technologies or [])
                    requ_text = " ".join(requirements or [])
                    final_data.append(f"{tech_text} {requ_text}".strip())
            return final_data
async def get_technologies_from_db(pool) -> list[str]:
    final_data = []
    async with pool.connection() as conn:
            async with conn.cursor() as acur:
                await acur.execute("""
                SELECT expected_technologies
                FROM job_data
                """)
                async for row in acur:
                    (expected_technologies, ) = row
                    # tech_text = " ".join(expected_technologies or [])
                    final_data.append(f"{expected_technologies}".strip())
            return final_data
async def get_vocabulary(pool, min_occurrences: int = 5) -> list[str]:
    async with pool.connection() as conn:
        async with conn.cursor() as acur:
            await acur.execute(
                """
                SELECT LOWER(TRIM(tag)) AS clean_tag
                FROM job_data, unnest(expected_technologies) AS tag
                WHERE tag IS NOT NULL AND TRIM(tag) <> ''
                GROUP BY clean_tag
                HAVING COUNT(*) >= %s
                """,
                (min_occurrences,),
            )
            return [tag async for (tag,) in acur]   
                    
def clean_english(text: str) -> str:       
    tokens = word_tokenize(text.lower())
    filteredTokens = [word for word in tokens if word not in STOP_WORDS and word.isalpha()]

    lemmatized = [LEMMATIZER.lemmatize(word) for word in filteredTokens]

    #I thought about using set for removing duplicates, but because set is unordered, new problems arise such as technology like Power BI is lost.
    # final_list_of_words = {word for word in lemmatized}
    # print(final_list_of_words)    
    # return " ".join(lemmatized)
    return " ".join(lemmatized)
def clean_polish(text: str) -> str:
    cleaned_text = nlp(text)
    return " ".join(token.lemma_.lower() 
        for token in cleaned_text if not token.is_stop and token.is_alpha
    )
polish_count = 0
english_count = 0
other_count = 0
def determine_language(text: str):
    global polish_count, english_count, other_count
    
    language = detect(text)
    if language == "en":
        # english_count += 1
        return clean_english(text)
    elif language == "pl":
        # polish_count += 1
        return clean_polish(text)
    else:
        # other_count += 1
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

async def main():
    async with psycopg_pool.AsyncConnectionPool(connect, max_size=15) as pool: #fix this line
        raw_jobs = await get_text_from_db(pool)
        raw_vocabulary = await get_vocabulary(pool, 5)    
    vocabulary = sorted({ALIASES.get(tag, tag) for tag in raw_vocabulary})
    vectoriser = CountVectorizer(
            ngram_range=(1,3),
            binary=True,
            min_df=10,
            token_pattern=r"(?u)\b\w+\b",
            vocabulary=vocabulary,
        )
    # technologies = await get_technologies_from_db(pool)
    # print(clean_polish(raw_jobs[0]))
    clean_jobs = [apply_aliases(determine_language(job)) for job in raw_jobs]
    # print("None count:", sum(job is None for job in clean_jobs))
    X = vectoriser.fit_transform(clean_jobs)
    # X = vectoriser.fit_transform(technologies)
    words = vectoriser.get_feature_names_out()
    df_matrix = pd.DataFrame.sparse.from_spmatrix(X, columns=words) # understand
    df_counts = df_matrix.sum(axis=0).sort_values(ascending=False)
    
    df_counts = df_counts.sparse.to_dense()
    zero_terms = df_counts[df_counts == 0].index

    for term in zero_terms:
        pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
        df_counts[term] = sum(bool(pattern.search(job)) for job in raw_jobs)

    df_counts = df_counts.sort_values(ascending=False)
    # I used X.toarray() and got hit with an error - numpy._core._exceptions._ArrayMemoryError: Unable to allocate 8.09 GiB for an array with shape (4657, 233072) and data type int64
    # print(df_counts[df_counts == 0].index.tolist()[:30])
    df_counts.to_json(
    "all_top_technologies_with_nltk.json",
    indent=4,
    force_ascii=False,
    )
    # print(df_counts.head(25))

if __name__=="__main__":
    asyncio.run(main())
    
    # print("Polish langs: ", polish_count)
    # print("English langs: ", english_count)
    # print("Undefined langs:", other_count)
    # print(words_count("hello my name is Dima Dima and I am a computa programmer"))
    
    #-------------------------Leaving this for later#-------------------------
    # tags = pos_tag(tokens)
    # print("POS tags: ")
    # print(tags)

    # output was really bad: PERSON Azure/NNP, PERSON Strong/NNP
    # entities = ne_chunk(tags)
    # print("Named Entities:")
    # print(entities)