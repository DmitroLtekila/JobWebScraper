# NLP vs. LLM Text Extraction and Analysis
In this project, I built a data analysis pipeline using two different approaches to extract required technologies from Polish data analyst job postings: 
1. **Natural Language Processing (NLP):** Tokenizing text, removing stop words, lemmatizing (separately for English and Polish), and using `CountVectorizer()` to convert cleaned text into vectors for analysis.
2. **Large Language Model (LLM):** Feeding raw job text to OpenAI's `gpt-4o-mini` with structured outputs and prompt engineering to extract technologies directly.

## Interactive dashboard
I built a static webpage where I compared two approaches and analysed where they disagreed. Click on image below to visit a full page hosted on GitHub Pages:

[![NLP vs LLM Comparison Dashboard](docs/assets/techchart.jpg)](https://dmitroltekila.github.io/NLP-vs-LLM-Job-Market-Analysis-Pipeline/)

---

## Dataset & Pipeline

For data preparation I scraped **5281** job posting URLs from website [pracuj.pl](https://www.pracuj.pl/). After removing empty links and duplicate URLs, I got a clean data set of **4657** job postings stored in PostgreSQL.

1. Scrape job posts using Playwright and BeautifulSoup.
2. Load cleaned postings into PostgreSQL using `psycopg`.
3. Run the NLP pipeline:
    - Detect each posting's language with `langdetect` (only one posting in the dataset was neither English nor Polish).
    - Process English postings with NLTK.
    - Process Polish postings with spaCy.
    - count technology mentions with `CountVectorizer`.
4. Run the LLM extraction pipeline:
    - Define a schema for structured JSON output.
    - Extract technologies per posting using `gpt-4o-mini` (~8M tokens total, **$1.43** API cost).
    - Aggregate final counts in SQL and Pandas.
5. Normalize aliases (e.g., `ms excel` → `excel`) and compare both pipelines in Pandas.
6. Visualize the comparison on GitHub Pages.

---

## Key Results: Classical NLP vs. LLM
Across shared technologies, both approaches agree closely on overall market demand—the **top 8 technologies match 1-for-1 in rank**, with a Spearman rank correlation of **0.845**.
Differences in results expose engineering tradeoffs between two approaches:
1. **Cost & Speed**
    - LLM API cost  **$1.43** which scales with dataset size.
    - NLP approach is free to run locally and isn't limited by API requests.
2. **Determinism**
    - LLM is non-deterministic and can give different results even on the same dataset.
    - NLP and Pandas aggregation are 100% deterministic.
3. **Context awareness**
    - LLM undestands context of specific sub-services (like *Azure DevOps* vs. *Azure*) and picks up tools only mentioned in free text (like `VBA`).
    - Bag-of-words NLP lacks context and misses any tool absent from its predefined vocabulary.

## Conclusion & Model Evaluation
Evaluating both approaches on the same dataset highlighted their different strengths. The LLM is much more reliable for extracting technologies—especially from unstructured free text—while deterministic tools like SQL, Pandas, and classical NLP are better suited for counting, alias normalization, and reproducible analysis. In a real work environment, it is important to understand the tradeoffs of both approaches and combine them to get the most reliable data insights.


 


