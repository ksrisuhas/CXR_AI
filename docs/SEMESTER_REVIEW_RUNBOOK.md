# CXR AI semester review runbook

## Prepare

Use the existing workspace virtual environment and start Ollama before the
backend. From the repository root run

```powershell
D:\CXR_AI\.venv\Scripts\python.exe -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000
```

Open the Unity project and wait for compilation. Use Tools → Knowledge Search.
The first search can take several minutes while local models initialize.

## Demonstrate

1. Search a known structured Unity issue. Show the answer, source labels and
   expandable structured results.
2. Select Documents and ask a question answered by the approved pilot. Compare
   the displayed filename and page with the original document.
3. Search for an unrelated topic such as bonsai pruning. Show the insufficient
   evidence response and absence of supporting sources.
4. Select Structured knowledge, choose a field and enter its value in Contains.
   Try the title and ID sort options. ID order approximates insertion order.
5. Export the displayed results as TXT and CSV to a chosen local location.
6. Open Tools → Knowledge Assistant and show the form. Saving changes the
   configured database. Demonstrate saving only against an approved isolated
   database or with explicit authorization and a verified backup.

## Verify locally

```powershell
D:\CXR_AI\.venv\Scripts\python.exe -m unittest `
  Backend.test_api_search `
  Backend.semantic_search_engine.app.test_ingest `
  Backend.semantic_search_engine.app.test_ingest_integration `
  Backend.semantic_search_engine.app.test_migration `
  Backend.semantic_search_engine.app.test_semantic_search `
  Backend.rag_response_engine.tests.test_grounding `
  Backend.rag_response_engine.tests.test_retrieval `
  scripts.test_evaluate_retrieval scripts.test_evaluate_relevance
D:\CXR_AI\.venv\Scripts\python.exe -m scripts.evaluate_relevance
```

The transaction integration tests use an in-memory SQLite database. PostgreSQL
and pgvector behavior still needs an isolated PostgreSQL integration run.
The relevance fixture is synthetic and its metrics should be presented as such.

## Evidence to collect

Record the Unity version, model name, cold and warm search latency, query
labels, retrieval metrics and whether each citation matches the source page.
Record failures and abstentions alongside successful examples. Keep document
text, credentials, database backups and local exports out of Git.
