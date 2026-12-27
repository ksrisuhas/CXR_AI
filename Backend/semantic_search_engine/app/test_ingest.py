import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from .ingest import allocate_chunk_ids, discover_documents, ingest_file, prepare_document, run
from .document_loader import load_document, load_document_bytes
from .models import DocumentRecord, KnowledgeChunk


DATA_PATH = Path(__file__).resolve().parent.parent / "test_data"


class FakeQuery:
    def __init__(self, result=None):
        self.result = result

    def filter_by(self, **_kwargs):
        return self

    def one_or_none(self):
        return self.result


class FakeSession:
    def __init__(self, existing=None, fail_commit=False):
        self.existing = existing
        self.fail_commit = fail_commit
        self.added = []
        self.rollbacks = 0
        self.commits = 0

    def query(self, _model):
        return FakeQuery(self.existing)

    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name='sqlite'))

    def add(self, item):
        self.added.append(item)

    def flush(self):
        for item in self.added:
            if isinstance(item, DocumentRecord):
                item.id = 42

    def commit(self):
        if self.fail_commit:
            raise RuntimeError("synthetic commit failure")
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1
        self.added.clear()

    def close(self):
        pass


def fake_embedding(_content):
    return [0.0] * 384


class DocumentIngestionTests(unittest.TestCase):
    def test_legacy_postgres_chunk_ids_are_allocated_only_without_a_default(self):
        session = MagicMock()
        session.get_bind.return_value.dialect.name = 'postgresql'
        session.execute.return_value.scalar_one.side_effect = [False, 305]
        self.assertEqual([306, 307], list(allocate_chunk_ids(session, 2)))
        session.execute.return_value.scalar_one.side_effect = [True]
        self.assertIsNone(allocate_chunk_ids(session, 2))

    def test_legacy_chunk_id_overflow_stops_allocation(self):
        session = MagicMock()
        session.get_bind.return_value.dialect.name = 'postgresql'
        session.execute.return_value.scalar_one.side_effect = [False, 2147483647]
        with self.assertRaisesRegex(ValueError, 'range exhausted'):
            allocate_chunk_ids(session, 1)

    def test_ingestion_sets_allocated_legacy_ids(self):
        session = FakeSession()
        with patch('Backend.semantic_search_engine.app.ingest.allocate_chunk_ids', return_value=range(306, 400)):
            _, count = ingest_file(session, DATA_PATH / 'sample.txt', fake_embedding)
        chunks = [row for row in session.added if isinstance(row, KnowledgeChunk)]
        self.assertEqual(list(range(306, 306 + count)), [row.id for row in chunks])

    def test_all_sample_formats_extract_and_keep_pdf_page(self):
        for extension in (".pdf", ".docx", ".txt", ".md"):
            with self.subTest(extension=extension):
                metadata, chunks = prepare_document(DATA_PATH / f"sample{extension}")
                self.assertGreater(metadata["file_size"], 0)
                self.assertTrue(chunks)
                self.assertTrue(all(content.strip() for content, _page in chunks))
                if extension == ".pdf":
                    self.assertTrue(all(page == 1 for _content, page in chunks))
                else:
                    self.assertTrue(all(page is None for _content, page in chunks))

    def test_byte_extraction_matches_path_extraction_for_all_formats(self):
        for extension in (".pdf", ".docx", ".txt", ".md"):
            with self.subTest(extension=extension):
                path = DATA_PATH / f"sample{extension}"
                self.assertEqual(
                    load_document(path),
                    "\n\n".join(text for _page, text in load_document_bytes(path.read_bytes(), extension, path.name)),
                )

    def test_recursive_case_insensitive_discovery(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested").mkdir()
            (root / "nested" / "A.PDF").write_bytes((DATA_PATH / "sample.pdf").read_bytes())
            (root / "ignore.bin").write_bytes(b"x")
            self.assertEqual(["A.PDF"], [path.name for path in discover_documents(root)])

    def test_empty_and_corrupt_inputs_fail_without_stopping_folder_run(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "empty.txt").write_text("  ", encoding="utf-8")
            (root / "broken.pdf").write_bytes(b"not a PDF")
            with self.assertRaisesRegex(ValueError, "No extractable text"):
                prepare_document(root / "empty.txt")
            with self.assertRaises(Exception):
                prepare_document(root / "broken.pdf")
            result = run([root], write=False)
            self.assertEqual(2, result["failed"])
            self.assertEqual(0, result["processed"])

    def test_dry_run_never_opens_database(self):
        with patch("Backend.semantic_search_engine.app.database.SessionLocal", side_effect=AssertionError("DB opened")):
            result = run([DATA_PATH], write=False)
        self.assertEqual(4, result["processed"])
        self.assertEqual(0, result["failed"])

    def test_duplicate_hash_skips_embedding(self):
        session = FakeSession(existing=object())
        with patch("Backend.semantic_search_engine.app.ingest.prepare_document") as prepare:
            from .document_metadata import extract_metadata
            metadata = extract_metadata(DATA_PATH / "sample.txt")
            prepare.return_value = (metadata, [("text", None)])
            status, count = ingest_file(session, DATA_PATH / "sample.txt", lambda _text: self.fail("embedded duplicate"))
        self.assertEqual(("duplicate", 0), (status, count))
        self.assertEqual(0, session.commits)

    def test_registry_and_chunks_commit_together(self):
        session = FakeSession()
        status, count = ingest_file(session, DATA_PATH / "sample.txt", fake_embedding)
        self.assertEqual("processed", status)
        self.assertGreater(count, 0)
        self.assertEqual(1, session.commits)
        self.assertEqual(1, len([row for row in session.added if isinstance(row, DocumentRecord)]))
        chunks = [row for row in session.added if isinstance(row, KnowledgeChunk)]
        self.assertEqual(list(range(len(chunks))), [row.chunk_index for row in chunks])
        self.assertTrue(all(row.document_id == 42 and row.page_number is None for row in chunks))

    def test_embedding_failure_rolls_back_without_partial_registry(self):
        session = FakeSession()
        with self.assertRaises(ValueError):
            ingest_file(session, DATA_PATH / "sample.txt", lambda _text: [0.0])
        self.assertEqual(1, session.rollbacks)
        self.assertEqual([], session.added)

    def test_commit_failure_rolls_back_registry_and_chunks(self):
        session = FakeSession(fail_commit=True)
        with self.assertRaisesRegex(RuntimeError, "synthetic commit failure"):
            ingest_file(session, DATA_PATH / "sample.txt", fake_embedding)
        self.assertEqual(1, session.rollbacks)
        self.assertEqual([], session.added)


if __name__ == "__main__":
    unittest.main()
