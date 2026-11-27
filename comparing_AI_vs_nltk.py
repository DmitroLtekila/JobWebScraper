import pandas as pd
import json
from pathlib import Path

NLP_TOTAL_JOBS = 4657  # SELECT COUNT(*) FROM job_data
LLM_TOTAL_JOBS = 4628  # SELECT COUNT(*) FROM analysed_data

nlp_counts = pd.read_json("all_top_technologies_with_nltk.json", typ="series")
llm_counts = pd.read_json("all_top_technologies.json", typ="series")

# Lowercase both indexes so "SQL" matches "sql"
nlp_counts.index = nlp_counts.index.str.strip().str.lower()
llm_counts.index = llm_counts.index.str.strip().str.lower()

df = pd.DataFrame({"nlp_count": nlp_counts, "llm_count": llm_counts})
df = df.fillna(0).astype(int)

# Turn raw counts into % of total jobs
df["nlp_pct"] = (df["nlp_count"] / NLP_TOTAL_JOBS * 100).round(1)
df["llm_pct"] = (df["llm_count"] / LLM_TOTAL_JOBS * 100).round(1)

# Positive = NLP counted more; Negative = LLM counted more
df["pct_diff"] = (df["nlp_pct"] - df["llm_pct"]).round(1)

shared = df[(df["nlp_count"] > 0) & (df["llm_count"] > 0)]
print("Spearman (shared techs):", round(shared["nlp_count"].corr(shared["llm_count"], method="spearman"), 3))

top_25 = df.sort_values("llm_count", ascending=False).head(25)
print(top_25)

top_20 = df.drop(index=["data analysis"], errors="ignore").sort_values("llm_count", ascending=False).head(20)

payload = {
    "meta": {
        "nlp_total_jobs": NLP_TOTAL_JOBS,
        "llm_total_jobs": LLM_TOTAL_JOBS,
        "spearman_shared": round(float(shared["nlp_count"].corr(shared["llm_count"], method="spearman")), 3),
    },
    "technologies": top_20.rename_axis("technology").reset_index().to_dict(orient="records"),
}

output = Path("comparison.json")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")