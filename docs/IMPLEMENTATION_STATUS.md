# CXR AI implementation status

**Updated:** 27 December 2026 (Asia/Calcutta)
**Branch/checkpoint:** `master`, base commit `90c20a0` (`Add XR knowledge CSV and import script`)
**Scope:** Continue the existing CXR AI capstone. The schema migration was applied on 15 December. The approved pilot and the later approved project-document batch are ingested. Current code and documentation changes are local and uncommitted; do not assume they have been pushed.

## Verified checkpoint and environment

- Read the supplied `AGENTS.md` and `CXR_CODEX_HANDOVER.md` completely. Neither file is present in the repository root; the supplied copies were used.
- Local `master` initially matched `origin/master` at `90c20a0`. The checkpoint work was already present but uncommitted: document loader/metadata/database inspection scripts and tests, sample files, and the semantic engine requirements update. These files were reviewed and preserved.
- Interpreter used: `D:\CXR_AI\.venv\Scripts\python.exe`, Python 3.14.5. The originally specified adjacent path `D:\CXR_AI.venv\Scripts\python.exe` was absent; the user approved using the existing workspace `.venv`. No environment was recreated and no global Python was used.
- Verified installed versions: FastAPI 0.136.1, SQLAlchemy 2.0.49, pgvector 0.4.2, sentence-transformers 5.5.0, pypdf 7.3.0, python-docx 1.2.0, httpx 0.28.1, Uvicorn 0.46.0, Ollama client 0.6.2. `pytest` is not installed; the tests use `unittest`.
- Unity project version: 2022.3.62f3. The Editor is installed at `D:\2022.3.62f3\Editor\Unity.exe` and was opened on `MainScene` on 12 December. The CLI's editor lookup had reported it missing, so that check does not reflect the installed Editor path.
- `.env` exists and is ignored. Its values were not read or recorded.
- At migration time, local `master` and `origin/master` both pointed to `9762565` (`Fix search fallback before document migration`). This update changes only the three documentation files listed in current Git status.

## Completed implementation

### Safe database registry

- Added `documents` registry and nullable document provenance fields on `knowledge_chunks` to the semantic ORM mapping.
- Added explicit migration command `python -m Backend.semantic_search_engine.app.migrate_documents`. It uses one transaction, an advisory transaction lock, a 5-second lock timeout, additive DDL, and post-migration checks. It does not run on import or FastAPI startup.
- Migration leaves existing rows, embeddings, and `knowledge_base` unchanged. Legacy chunks with null document IDs remain unregistered. New registered chunks require nonnegative chunk indices and unique `(document_id, chunk_index)` values.
- Added checks for registry file-hash uniqueness, foreign-key shape, and provenance checks. Mocked migration tests exercise DDL generation and incompatibility aborts. The approved live migration was applied and verified on 15 December; isolated PostgreSQL migration/write tests remain unavailable while the Docker engine is down.

### Extraction and ingestion

- Retained the existing PDF/DOCX/TXT/Markdown extractor API; added page-aware PDF extraction and package-safe metadata imports.
- Replaced the old import-time database-writing `ingest.py` with an explicit dry-run-first CLI. It discovers supported files recursively in deterministic order, checks file stability around extraction, hashes exact source bytes, validates 384 finite embedding values, skips existing hashes before embedding, commits each registry record and its chunks together, rolls back per-file failures, and closes its session.
- Ingestion is opt-in (`--write`) and accepts only explicit paths. Distinct file hashes are kept as document versions; no previous version is replaced or deleted. OCR and legacy chunk backfill are not included.
- Replaced a slow import-time LangChain splitter dependency with a small deterministic overlapping character splitter, preserving default 200/50 settings. SentenceTransformer loading is lazy, CPU-only, and local-files-only.
- Added root PDF/DOCX requirements and ignore rules for local document folders, evaluation outputs, backups, and dumps.

### Retrieval, answers, API, and Unity

- Removed automatic `Base.metadata.create_all()` from FastAPI startup so importing the app does not attempt schema mutation.
- Extended `/search` additively: old `{"query": ...}` requests still work; optional `top_k` and source scope are supported. Structured entry `results` remain available before and after migration; if document columns are absent, structured search proceeds with a migration-needed status. Registered document chunks join retrieval after migration.
- Updated the separate `/semantic-search` route with top-k and provenance fields, bounded sessions, and a legacy-schema fallback.
- Added reciprocal rank fusion across independent result lists, source metadata/citations, page and chunk references, configurable cosine-distance filtering (`RETRIEVAL_MAX_COSINE_DISTANCE`, provisional default `0.45`, lower is more similar), and database-unavailable HTTP 503 handling.
- RAG abstains without evidence, treats retrieved text as untrusted evidence, asks the local model to cite returned `[S#]` labels, strips labels that do not match retrieved evidence, and distinguishes local answer-service failure from no evidence.
- Extended the existing Knowledge Search window to show and export citations, retain existing entry behavior, validate query length, report errors, and use a request timeout. Extended the existing Knowledge Assistant with backend validation/status, timeout handling, and non-sensitive logs while preserving the structured form and local JSON save.
- Unity screenshots verified connected search, grounded structured answers, larger typography, and the unrelated-query abstention. The user later verified the approved pilot document citation in Unity (filename and page 3) and the Conversenow milestone answer with citations to its project PDF. The latest UI path works; Knowledge Assistant save/sync and every Search filter/sort/export combination still need a focused manual pass.
- Latest user logs showed `/search` first returned 200, then 500 because Ollama generation raised `httpx.ReadTimeout` at the configured 60-second timeout. RAG now catches `httpx.HTTPError` and returns the existing answer-service-unavailable status while preserving retrieved citations. The focused grounding suite passes 6/6. User has stopped Uvicorn; restart is needed to load this fix.

### Evaluation and documentation

- Added a labelled synthetic relevance evaluation with separate development and held-out queries. The development-selected cutoff of 0.45 retrieved 5/8 answerable held-out queries and abstained on 5/5 unrelated queries. This small sample does not establish production accuracy.
- Added citation validation and cleared unrelated sources when the answer abstains. Connected Unity source scope, structured field filtering, sorting and export controls. Added local pending-save recovery for the Knowledge Assistant. A title-aware lexical fallback now recovers relevant named documents when vector distance ranks them below cutoff; title/content candidate validation and chunk deduplication are covered by the latest API regression run.
- Added [SEMESTER_REVIEW_RUNBOOK.md](SEMESTER_REVIEW_RUNBOOK.md) for the review demonstration and remaining checks.

- Added an offline retrieval metric calculator for Precision@K, Recall@K, and MRR plus a synthetic qrels template. The synthetic IDs are placeholders, not evaluation results.
- Updated the root README with Windows setup, dry-run ingestion, explicit migration safety, API compatibility, evaluation, and verification limits.
- Added [CHANGE_SUMMARY_AND_PRE_GITHUB_CHECKLIST.md](CHANGE_SUMMARY_AND_PRE_GITHUB_CHECKLIST.md) to explain the changes and list checks to complete before a GitHub push.

### Changed files by area

- Document extraction, hashing, chunking, registry, migration, and ingestion: `Backend/semantic_search_engine/app/{document_loader.py,document_metadata.py,chunker.py,models.py,migrate_documents.py,ingest.py,embedder.py,database.py,inspect_database.py}`; synthetic samples under `Backend/semantic_search_engine/test_data/`; semantic engine requirements and root Python manifests/lock.
- API, retrieval, and RAG: `Backend/main.py`, `Backend/models/{searchQuery.py,response.py}`, `Backend/semantic_search_engine/app/{api.py,search.py}`, `Backend/rag_response_engine/rag/{llm_service.py,prompt_builder.py,rag_pipeline.py,retrieval.py}`.
- Unity: `Unity/Assets/Editor/KnowledgeAssistantWindow.cs` and `Unity/Assets/Editor/KnowledgeSearchWindow.cs`.
- Tests: document extraction/metadata/ingestion/migration/semantic search, API search, RAG grounding/retrieval, and `scripts/test_evaluate_retrieval.py`.
- Evaluation and operator docs: `scripts/evaluate_retrieval.py`, `scripts/evaluation/`, `README.md`, and this status file.

## Tests and checks run

All commands below used `D:\CXR_AI\.venv\Scripts\python.exe`.

| Command/check | Observed result |
| --- | --- |
| `python test_document_loader.py` from `Backend/semantic_search_engine/app` | PASS, 4/4 sample formats; 499 extracted characters combined in this run |
| `python test_document_metadata.py` from `Backend/semantic_search_engine/app` | PASS, 5/5 cases (four formats, identical-copy hash, modified-copy hash) |
| `python -m unittest Backend.test_api_search Backend.semantic_search_engine.app.test_ingest Backend.semantic_search_engine.app.test_migration Backend.rag_response_engine.tests.test_grounding Backend.rag_response_engine.tests.test_retrieval` | PASS, 17 tests |
| `python -m compileall -q Backend scripts` | PASS |
| `python -m unittest Backend.test_api_search Backend.semantic_search_engine.app.test_ingest Backend.semantic_search_engine.app.test_migration Backend.semantic_search_engine.app.test_semantic_search Backend.rag_response_engine.tests.test_grounding Backend.rag_response_engine.tests.test_retrieval scripts.test_evaluate_retrieval` | PASS, 29 tests (2026-12-13; includes pre-migration documents-only abstention case) |
| Same full offline suite using `D:\CXR_AI\.venv\Scripts\python.exe` | PASS, 30 tests (2026-12-15; includes Ollama HTTP timeout regression) |
| `python -m Backend.semantic_search_engine.app.ingest Backend\semantic_search_engine\test_data` | PASS dry-run: 4 discovered/processed, 5 chunks, 0 failed, no database writes |
| Standalone loader/metadata scripts | PASS, extraction 4/4 and metadata/hash 5/5 |
| `uv lock --python D:\CXR_AI\.venv\Scripts\python.exe` and `uv lock --check --offline --python D:\CXR_AI\.venv\Scripts\python.exe` | PASS; lock updated and then verified with project interpreter. No packages installed. Registry access was approved for dependency resolution. |
| `unity projects verify D:\CXR_AI\Unity --expect-editor 2022.3.62f3 --json` | PASS, 74 files scanned; 0 errors and 0 warnings |
| `unity editors path 2022.3.62f3 --json` | Reported Editor missing; contradicted by the running Editor at `D:\2022.3.62f3\Editor\Unity.exe` |
| Unity Editor UI check (2026-12-12) | Opened `MainScene` in 2022.3.62f3. Tools menu exposed Knowledge Assistant and Knowledge Search; both windows opened. Console showed zero errors/warnings before the search request. No entry was saved. |
| Ollama check (2026-12-12) | User started Ollama; `GET /api/tags` succeeded and listed `llama3:latest`, `llama3.2:3b`, and `llama3.2:latest`. |
| FastAPI local startup (2026-12-12) | Started with workspace `.venv`, bound only to `127.0.0.1:8000`. Import/startup performs no schema mutation. `GET /openapi.json` returned 200. |
| Read-only `GET /query` (2026-12-12) | Returned HTTP 200 with 51 rows once; a later retry timed out while connecting to PostgreSQL. No row contents were printed. |
| Structured `/search` (2026-12-12) | One read-only request returned HTTP 200, two structured results, three fused sources, and `rag_status=answered` after Ollama was running. |
| Unity Knowledge Search (2026-12-13) | Earlier requests showed status 0 and 503; local lazy-query fallback was fixed and covered by delayed-query regression tests. Latest user screenshots verify backend connected, `GET /` and `POST /search` 200 OK, grounded structured results/citations, and the expected migration notice. No migration was run. |
| Offline tests and dry run (2026-12-13) | Full suite PASS, 29 tests; compileall PASS; PDF/DOCX/TXT/Markdown extraction 4/4; metadata/hash checks 5/5; ingestion dry run 4 files / 5 chunks / 0 failures / 0 writes; Unity integrity 74 files / 0 errors / 0 warnings. |
| Read-only `inspect_database.py` against configured shared server | PASS after approved read-only network access; current user/database/schema are `postgres`/`postgres`/`public`; counts are 51 `knowledge_base`, 305 `knowledge_chunks`; no `documents` table or provenance columns. No migration or write was attempted. |
| Approved live migration preflight (2026-12-15) | Admin-confirmed target and restorable backup. Read-only preflight found PostgreSQL 17.6, pgvector 0.8.2, `postgres`/`postgres`/`public`, counts 51/305, no registry/provenance columns, and required schema/table ownership permissions. |
| Approved live migration and post-check (2026-12-15) | `migrate_documents.py` completed successfully in the approved change window. Post-check: `public.documents` exists with 0 rows; `knowledge_chunks` has nullable `document_id`, `chunk_index`, and `page_number`; 51 `knowledge_base` rows and 305 `knowledge_chunks` rows remain; 0 legacy chunks registered. No documents were ingested. |
| Post-migration document-scoped API check (2026-12-15) | Read-only `POST /search` returned HTTP 200, `document_search_status=available`, zero sources, and `rag_status=insufficient_evidence`, as expected with an empty registry. |
| User Unity search recheck | User reported first search in 2–3 minutes and second in under one minute. Screenshots show connected search, cited answers, larger text, and one `POST /search` 200. Console errors were not shown. |
| Synthetic ingestion dry run | PASS, 4 files processed, 5 chunks, 0 failures. No database writes. An ignored `local_documents/pilot` folder was prepared for an approved sample. |
| Local pilot ingestion dry run | PASS, 1 file discovered and processed, 82 chunks, 0 failures. Extraction, hashing, and chunking completed locally. No database connection or write was used. Duplicate checking against the live registry remains pending. |
| Approved pilot ingestion (2026-12-25) | PASS after one rolled-back attempt. The reviewed file matched its metadata and the preflight counts were 0 documents, 305 chunks and 51 structured rows. The successful transaction produced 1 document, 82 pilot chunks, 387 total chunks and 51 structured rows. The same hash resolved to one registry row with a unique constraint. A document vector search using a pilot chunk as the query returned the pilot in the top five. No document text was logged. |
| User Unity pilot citation check | PASS from screenshots. Knowledge Search showed a grounded answer citing the pilot as `[S1]` on page 3, with additional pilot sources on pages 6 and 7 alongside structured sources. Backend status showed Connected. The answer included raw source metadata, which remains a presentation improvement to consider. |
| User Unity unrelated-query check | The answer correctly returned `Information not found in the knowledge base.` for a bonsai pruning question. Unity still displayed unrelated retrieved sources and structured results. This verifies answer abstention for this example, while retrieval relevance and source display need further calibration. |
| Offline regression after legacy ID fix | PASS, 33 tests. The shared chunk ID column lacks an automatic default. The initial insert failed and the baseline was rechecked before retrying with explicit IDs. The local ingestion code now handles that schema and rolls back on primary key collisions. |
| Local regression suite (2026-12-25) | PASS, 44 tests including isolated SQLite ingestion transaction tests. Python compilation and Git diff whitespace checks passed. SQLite does not verify PostgreSQL/pgvector behavior. |
| Unity editor script compilation | PASS against installed Unity 2022.3 assemblies. The updated Editor UI has not been exercised interactively. |
| Synthetic relevance evaluation | Development 9/9 answerable and 6/6 unrelated correct. Held-out 5/8 answerable and 5/5 unrelated correct. MRR@5 0.625. |
| Runtime dependencies | User subsequently verified live Ollama-backed Unity searches. Docker's engine remains unavailable, so isolated PostgreSQL/pgvector integration is still pending. |
| Approved project-document batch (2026-12-27) | PASS. 20 unique supported files across 11 project folders were staged from the downloaded Drive exports; two byte-identical archive copies were skipped. The approved batch was ingested transactionally. Final reported live counts: 21 registry documents, 1,718 total chunks (1,413 registered document chunks plus 305 legacy chunks), and 51 structured entries. |
| Unity named-document retrieval (2026-12-27) | PASS from user screenshots. “What milestones are planned for Conversenow?” returned a grounded answer and citations from `Conversenow Milestone Plan.pdf`, including pages 1, 4, and 6. |
| Offline regression rerun (2026-12-27) | PASS, 44 tests. The rerun found a fake-row compatibility issue in document candidate deduplication; the fallback now handles rows without IDs and enforces distance/title checks. |

### Failures and blockers observed

- An initial sandboxed read-only database connection was denied by local network policy. Approved read-only access then succeeded and confirmed the current counts above; no write was attempted.
- `uv lock --offline` first failed because required registry metadata was not cached. With approval, `uv lock` resolved the lock using the project interpreter; it changed `uv.lock` only and installed no packages. `uv lock --check --offline` then passed.
- The raw Editor flags were rejected because `unity.exe` here is a CLI wrapper, not the Editor binary. The Editor is now open and both custom windows launch, but a C# compilation result was not captured.
- The first sandboxed preflight could not reach the shared server; the approved read-only retry succeeded. An initial version-query command failed on PowerShell quoting before connecting; the corrected read-only query returned the admin-reported versions. The migration then completed successfully.
- SQLAlchemy emitted a reflection warning for the existing PostgreSQL `vector` column during migration. The migration's own schema checks passed, and the post-migration API query and database inspection both succeeded.
- Ollama cold starts previously caused first-search waits of 2–3 minutes; the user later verified first and subsequent searches succeeded. Docker's engine remains unavailable, so PostgreSQL/pgvector integration tests against an isolated disposable database remain pending. The live project-document batch was ingested only after its approved window and counts were reported unchanged for the 51 structured entries.
- The Unity screenshot's earlier status 0 was a connectivity failure; a later screenshot shows HTTP 200 after the user checked the local server. A separate earlier 503 exposed a local lazy SQLAlchemy query fallback defect; the fix and both all-source/document-only fallback tests now pass.
- The client timeout is now 600 seconds (was 75); the configurable Ollama request timeout default is 240 seconds (was 60); timeout messaging says `Warming up`. The user subsequently reported a successful first search in 2–3 minutes and a second in under a minute. Screenshots show connected Unity search, larger text, a cited answer, and `POST /search` 200. Unity Console cleanliness was not shown.
- The synthetic corrupt PDF and empty TXT cases correctly reported per-file failures in a dry run; valid files continued to process. The final test suite has no failing tests.

The admin verified restoration of a fresh backup before the approved migration. The migration was applied transactionally; post-migration counts still match the baseline (51 structured rows, 305 legacy chunks), and all legacy chunks remain unregistered. No backup file or credential was copied into the repository.

## Technical decisions and limitations

- `file_hash` deduplicates byte-identical documents. It does not detect semantically duplicated or legacy unregistered chunks.
- `created_at` remains the extraction/registration timestamp, not filesystem creation time.
- PDF page numbers are one-based; non-PDF page numbers are null. Scanned PDF OCR is unsupported.
- Each source list uses its own cosine-distance ordering. RRF combines ranks; the raw distances are retained for inspection and are not directly compared across corpora.
- The `0.45` cosine-distance limit was selected on synthetic development queries. Held-out recall was 5/8, so representative labelled evaluation is needed before treating it as a reliable production threshold.
- The schema migration and the two document-ingestion batches completed without changing grants, services, or the 51 structured rows. One failed pilot attempt rolled back; PostgreSQL may advance the document ID sequence on a rolled-back insert. The current reported counts were rechecked after the project batch.
- The curated local stage contains 20 unique supported files from 11 project folders; archive duplicates are recorded as skipped in `_manifest.json`. Excluded files remain only in the original ZIP archives; some requested folders did not yield an eligible standalone document.
- User screenshots verify structured and document retrieval in Unity, including grounded answers, source filenames, and PDF page citations. The Knowledge Assistant full save/sync workflow remains unverified.
- The user pushed commit `9762565` and the preceding implementation commits to `origin/master`. No GitHub action was performed by the assistant. The post-migration documentation updates in the current working tree remain uncommitted.

## Review preparation

### January 18–22, 2027

- Present the existing structured Assistant and Search workflows.
- Demonstrate extraction and dry-run metadata on approved synthetic/sample documents.
- Show schema design and migration checks without running them against CXR Master.
- Bring preliminary labelled queries only after stable evaluation IDs and a target database/corpus are available.

### April 12–16, 2027

- Plan a complete demo with structured save/retrieve, document question with page citation, unknown question abstention, and unavailable-service handling.
- Report actual Precision@K, Recall@K, MRR, citation accuracy, answer faithfulness, latency, and CPU/RAM only after reproducible runs on an approved corpus and recorded hardware conditions.
- Include retrieval misses, extraction quality, OCR limitations, database security/admin dependencies, and Unity manual test evidence.

## Next steps

1. Completed: run the full offline test command (30 tests), compilation, extraction/metadata checks, and dry-run CLI against only the synthetic `Backend/semantic_search_engine/test_data` folder.
2. Completed: recheck README commands, source diff whitespace, Unity project integrity, migration behavior mocks, and current database tables/counts.
3. Completed for the schema migration on 2026-12-15 after administrator-verified backup restore, approval, and target preflight. Apply the same backup/change-window/explicit-approval safeguards before any future shared-database ingestion or schema changes.
4. Run migration and ingestion tests in an isolated disposable PostgreSQL/pgvector environment when available. The local SQLite transaction tests do not cover PostgreSQL behavior.
5. The migration and approved document ingestion are complete. Finish manual Unity coverage for Assistant save/retry and Search scope, filtering, sorting, exports, empty results, and connection failure.
6. Evaluate the provisional relevance cutoff against representative labelled queries; the current synthetic held-out recall is 5/8. Review and commit the local changes, then refresh the remote before pushing. No GitHub action was performed in this pass.

## Change log

| Date | Change |
| --- | --- |
| 2026-12-09 | Began from existing uncommitted extraction/hash checkpoint, implemented migration/ingestion/retrieval/UI/evaluation changes, confirmed shared DB state read-only, and committed milestones `bc12211`, `8f68512`, `d8cc01d`, and `ed65605`. |
| 2026-12-15 | User pushed implementation commits through `9762565`; applied the administrator- and user-approved document registry migration after a verified backup restore; confirmed schema, empty registry, and unchanged legacy counts; recorded post-migration checks. |
| 2026-12-15 | Increased text sizes across the Knowledge Search window, including answer text, citations, result details, fields, and buttons. Corrected editable controls to use dedicated input styles after a user screenshot showed Unity TextEditor null-reference errors; awaiting recompile and UI recheck. |
| 2026-12-15 | Handled Ollama/httpx timeouts as graceful answer-service failures instead of uncaught FastAPI 500 errors; added a timeout regression test (grounding tests 6/6). Increased configurable Ollama timeout default from 60 to 240 seconds for local model cold starts. |
| 2026-12-15 | Increased the Unity search request timeout from 75 to 600 seconds for sequential embedding and Ollama cold starts, and report request timeouts as `Warming up` instead of `Offline`. Unity recompile and first-search retest remain pending. |
| 2026-12-25 | Ingested one separately approved pilot after verifying the backup, target and baseline. The first attempt rolled back because legacy chunk IDs lack a default. Retried with explicit IDs, verified 1/387/51 counts, hash uniqueness and document vector retrieval, and fixed legacy ID allocation in local code. |
| 2026-12-25 | Added relevance evaluation, citation and abstention handling, Search controls and export updates, Assistant pending-save recovery, transaction regression tests and a review runbook. Local tests and Unity script compilation passed. Interactive Unity and isolated PostgreSQL checks remain. |
| 2026-12-27 | Ingested the approved project-document batch; final reported counts are 21 documents, 1,718 chunks (1,413 registered plus 305 legacy), and 51 structured entries. User verified a Conversenow milestone answer with document citations in Unity. Added and verified title-aware retrieval fallback; offline suite passes 44 tests. |
