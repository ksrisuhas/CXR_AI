"""Transaction and duplicate tests against an isolated in-memory SQLite database.

PostgreSQL and pgvector query behavior still require a separate PostgreSQL test.
"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .ingest import ingest_file
from .models import Base, DocumentRecord, KnowledgeChunk


def embedding(_text):
    return [0.0] * 384


class IngestionTransactionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()
        self.directory.cleanup()

    def test_renamed_copy_is_skipped_and_changed_file_is_a_new_version(self):
        original = self.root / "original.txt"
        copy = self.root / "copy.txt"
        changed = self.root / "changed.txt"
        original.write_text("A synthetic Unity scene loading example. " * 12, encoding="utf-8")
        copy.write_bytes(original.read_bytes())
        changed.write_text("A different synthetic Unity animation example. " * 12, encoding="utf-8")
        status, count = ingest_file(self.session, original, embedding)
        self.assertEqual("processed", status)
        self.assertGreater(count, 1)
        self.assertEqual(("duplicate", 0), ingest_file(self.session, copy, embedding))
        status, changed_count = ingest_file(self.session, changed, embedding)
        self.assertEqual("processed", status)
        self.assertEqual(2, self.session.query(DocumentRecord).count())
        self.assertEqual(count + changed_count, self.session.query(KnowledgeChunk).count())
        for document in self.session.query(DocumentRecord):
            chunks = self.session.query(KnowledgeChunk).filter_by(document_id=document.id).all()
            self.assertEqual(document.chunk_count, len(chunks))
            self.assertEqual(set(range(len(chunks))), {chunk.chunk_index for chunk in chunks})

    def test_chunk_constraint_failure_rolls_back_the_document(self):
        path = self.root / "sample.txt"
        path.write_text("A synthetic Unity example. " * 20, encoding="utf-8")

        def fail_chunk(session, _context, _instances):
            for item in session.new:
                if isinstance(item, KnowledgeChunk):
                    item.chunk_index = -1

        event.listen(self.session, "before_flush", fail_chunk)
        with self.assertRaises(IntegrityError):
            ingest_file(self.session, path, embedding)
        self.assertEqual(0, self.session.query(DocumentRecord).count())
        self.assertEqual(0, self.session.query(KnowledgeChunk).count())


if __name__ == "__main__":
    unittest.main()
