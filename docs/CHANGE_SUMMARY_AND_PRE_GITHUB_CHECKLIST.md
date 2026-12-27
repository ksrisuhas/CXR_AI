# CXR AI change summary and pre-GitHub checklist

**Prepared:** 27 December 2026
**Project:** `D:\CXR_AI`
**Branch:** `master`

## What changed and why it matters

### 1. Document registry and safe migration

Added a `documents` registry model and an explicit PostgreSQL migration command. The registry stores file name/type, size, SHA-256 hash, registration time, and chunk count. `knowledge_chunks` can now point to a document and record its chunk index and optional PDF page.

The migration is additive, transactional, lock-bounded, and rerunnable. FastAPI no longer creates or changes tables when it starts. Existing structured rows and legacy chunks are left alone; legacy chunks remain unregistered.

**Why it matters:** The approved migration was applied on 15 December. The registry now supports stable document identity, exact-file deduplication, and page/chunk citations.

### 2. Document extraction and ingestion

Kept the existing PDF, DOCX, TXT, and Markdown extraction interface. Added one-based PDF page provenance and byte-based extraction so the SHA-256 hash describes the exact bytes that were parsed. The existing metadata and hash tests are retained.

Replaced the old import-time writer with an explicit CLI. It scans only paths supplied by the operator, defaults to dry-run, handles each file in its own transaction when `--write` is selected, skips registered hashes before embedding, rolls back a failed file, and never logs document text. Embeddings remain 384-dimensional, CPU-only, and model loading is lazy and local-only.

**Why it matters:** A normal import or preview cannot accidentally write to the configured database. Re-ingesting an identical file is protected by both a pre-check and database uniqueness. A modified file is retained as a separate version.

### 3. Search and RAG

Extended `/search` without removing the existing structured-entry response. It now supports optional top-k and source scope settings and can retrieve registered document chunks. When the document schema is not present yet, structured search continues and the API reports that document retrieval needs the migration.

Combined independently ranked structured and document results with reciprocal rank fusion; raw cosine distances from the two sources are not assumed to be directly comparable. Added a provisional maximum cosine-distance setting (`RETRIEVAL_MAX_COSINE_DISTANCE=1.0` by default; lower distance means closer match).

RAG now abstains when retrieval supplies no evidence, treats retrieved text as untrusted evidence, requests `[S#]` citations, and removes citation labels that do not match retrieved evidence. A local Ollama failure is reported separately from an evidence-based abstention. The separate `/semantic-search` route retains a fallback for the old schema and now closes its database session reliably.

**Why it matters:** Existing clients can continue using their old query shape; new responses add source IDs, filenames, page/chunk references, excerpts, and distances. The relevance cutoff is provisional and still needs calibration with labelled project questions.

### 4. Unity Editor windows

Kept both editor windows and their roles:

- **Knowledge Assistant:** preserves the structured entry form and local JSON save, adds backend field validation, synchronization status, request timeout, and safer logs.
- **Knowledge Search:** preserves search and entry display, adds source citations and excerpts, includes sources in exports, and reports document-migration and request errors.

**Why it matters:** Developers can add structured knowledge in the Assistant and retrieve it alongside document evidence in Search. User screenshots verify pilot retrieval and page citations, plus a later Conversenow answer citing `Conversenow Milestone Plan.pdf`. Assistant save/sync and exhaustive filter/sort/export coverage still need a manual pass.

### 5. Tests, setup, and evaluation

Added offline tests for API compatibility, ingestion deduplication/rollback, migration checks, page provenance, old-schema fallback, citation filtering, and retrieval metrics. Added a synthetic qrels template and a script for Precision@K, Recall@K, and MRR. Updated dependency manifests and `uv.lock` for PDF/DOCX extraction. No packages were installed into the project environment.

**Why it matters:** The project has a repeatable local verification path and metric calculator, without inventing corpus results. The synthetic IDs are placeholders, not evaluation data.

## Verification completed

- Offline automated suite: **44 passed** on 27 December (including API retrieval, ingestion transaction, migration, grounding, and evaluation tests).
- Extraction: **4/4** sample formats passed.
- Metadata/hash: **5/5** cases passed.
- Dry-run ingestion: four sample files discovered and processed into five chunks; zero failures and zero database writes.
- Python syntax compilation: passed.
- Unity project integrity: 74 files scanned, zero errors and zero warnings.
- User-verified Unity runtime before migration: structured `POST /search` returned HTTP 200, with answer, citations, and the migration-required notice.
- The approved live migration was applied on 15 December after the administrator verified a backup restore. Post-check: `public.documents` exists with 0 rows; nullable provenance columns exist; `knowledge_base` remains at 51 rows and `knowledge_chunks` at 305, with 0 registered legacy chunks.
- A post-migration read-only document-scoped API check returned HTTP 200 with `document_search_status=available`, no sources, and `insufficient_evidence`, as expected for an empty registry.
- On 25 December, the approved pilot document was ingested transactionally; duplicate-hash prevention and document retrieval passed.
- On 27 December, 20 unique supported project documents from 11 folders were staged and ingested; two identical archive copies were skipped. Final reported counts are 21 documents, 1,718 total chunks (1,413 registered plus 305 legacy), and 51 structured rows.
- Unity screenshots verify the pilot citation on page 3 and the Conversenow answer with source citations. The unrelated bonsai query correctly abstained and displayed no supporting sources.
- A 27 December regression rerun found a fake-row compatibility issue in retrieval fallback. It was corrected, and the 44-test offline suite now passes.

The exact interpreter was `D:\CXR_AI\.venv\Scripts\python.exe` (Python 3.14.5). See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for commands and detailed outcomes.

## What still needs verification before a GitHub push

1. **Review the pushed commits and current diff.** The user pushed implementation commit `9762565` and its preceding commits to `origin/master`. The post-migration updates to this status, checklist, and README are currently uncommitted; review and commit them before a later push. Fetch the remote before that future push.
2. **Inspect repository contents for sensitive files.** `.env` and `.venv` are ignored and were not staged. Confirm there are no credentials, laboratory documents, database exports/backups, Unity caches, or local evaluation outputs in the commits. The committed `test_data` files are synthetic extraction fixtures.
3. **Run integration tests against an isolated PostgreSQL/pgvector database.** Verify migration twice, preserve the pre-migration row, ingest the same file and renamed copy only once, retain a modified version, check page/chunk provenance, and force a transaction failure. Do not point the test URL at CXR Master.
4. **Verify old-schema and migrated API behavior.** Check structured search before migration, mixed and document-only retrieval after migration, no-evidence abstention, citation IDs/pages, and service/database error responses.
5. **Verify Ollama grounding.** Run with the configured local model, test a supported question, an unknown question, and retrieved text containing misleading instructions. Confirm citations point to returned sources and the distance cutoff is useful on labelled queries.
6. **Finish Unity manual checks.** Document citations and unrelated-query abstention are verified from screenshots. Check Knowledge Assistant save/sync, export contents, each filter/sort option, empty results, and connection failure in Unity 2022.3.62f3. Use a safe approved test destination for writes.
7. **Run a labelled evaluation.** Replace synthetic qrels IDs with reviewed IDs from an authorized evaluation corpus, run the evaluator, and retain only approved non-confidential results.
8. **Before pushing, refresh and inspect the remote.** Check for new commits on `origin/master`, reconcile them without rewriting history, run the final tests on the resulting tree, and verify the staged commit range and contents.

The user pushed the implementation commits to GitHub. The assistant did not push. Post-migration documentation updates remain local and uncommitted.

## Current external dependencies

- The shared migration and project-document ingestion were completed in their approved change windows. Latest reported database state: 21 documents, 1,718 chunks (including 305 legacy chunks), and 51 structured entries.
- Docker’s local Linux engine was unavailable during earlier checks, so isolated pgvector migration/write tests remain pending. The user verified structured and document RAG in Unity, including page citations and unrelated-query abstention.
- A curated stage of 20 unique supported project documents across 11 folders is retained under the gitignored `local_documents` directory with its manifest. No project corpus document content was added to Git.

## Remaining work

- Run migration and ingestion integration tests against an isolated PostgreSQL/pgvector instance; Docker was unavailable during earlier checks. Current automated transaction coverage uses SQLite.
- Build a reviewed, representative labelled evaluation set and report retrieval and citation metrics. The current small synthetic held-out set is preliminary (5/8 answerable queries retrieved).
- Finish the Knowledge Assistant save/sync and Knowledge Search controls manual checks in Unity.
- Review the current working-tree diff and sensitive-file staging, then commit. The user handles GitHub push.

## Local commits

- `bc12211` — Add safe document registry and ingestion
- `8f68512` — Integrate grounded document search and citations
- `d8cc01d` — Bound PostgreSQL connection waits
- `ed65605` — Document implementation and evaluation workflow
- `78d3561` — Record final implementation status
- `6be6ac4` — Record unavailable local service dependencies
- `c6e513e` — Add change summary and pre-GitHub checklist
- `9762565` — Fix search fallback before document migration (pushed by user)
