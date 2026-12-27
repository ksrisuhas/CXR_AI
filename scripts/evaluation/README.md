# Retrieval evaluation

`evaluate_retrieval.py` calculates macro and per-query Precision@K, Recall@K,
and MRR from human-labelled qrels and a ranked result file. It is deliberately
offline and does not contact PostgreSQL, Ollama, or external services.

`synthetic_qrels.json` is a starter label template using synthetic IDs. It is
not a measured corpus and cannot produce meaningful project performance until
its IDs are replaced with stable IDs from an approved evaluation corpus and
reviewed by a human. Keep confidential query text out of committed result
files.

Example invocation:

```powershell
D:\CXR_AI\.venv\Scripts\python.exe scripts\evaluate_retrieval.py `
  --qrels scripts\evaluation\synthetic_qrels.json `
  --run path\to\ranked-results.json --top-k 5
```

Run files are JSON objects keyed by query ID. Each value is a list of result
objects in returned order, each with a `source_id` field. By default metrics
are printed only; `--output` writes a JSON report. No metrics are claimed in
this repository until an actual labelled retrieval run is conducted.

## Local relevance calibration

Run the synthetic fixture with the cached embedding model

```powershell
D:\CXR_AI\.venv\Scripts\python.exe -m scripts.evaluate_relevance
```

The script selects a cosine distance cutoff on the development split, then
reports metrics on the held out split. It does not connect to PostgreSQL or
Ollama. The fixture's structured texts represent title and problem embeddings.
Use `--max-distance 0.45` to measure a fixed cutoff and `--fixture` to
evaluate a separately prepared labelled fixture. Keep private fixtures local.

The 25 December synthetic run selected 0.45. On the held out split, 5 of 8
answerable queries retrieved a relevant source and all 5 unanswerable queries
abstained. MRR@5 was 0.625. This small fixture does not establish performance on
the project corpus. Include representative paraphrases and difficult
unanswerable questions when collecting evaluation labels.
