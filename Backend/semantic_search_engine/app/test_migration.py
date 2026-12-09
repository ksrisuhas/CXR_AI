import unittest
from unittest.mock import patch

from . import migrate_documents


class FakeConnection:
    def __init__(self):
        self.statements = []

    def execute(self, statement):
        self.statements.append(str(statement))


class FakeBegin:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self.connection

    def __exit__(self, *_args):
        return False


class FakeEngine:
    def __init__(self):
        self.connection = FakeConnection()

    def begin(self):
        return FakeBegin(self.connection)


class FakeInspector:
    def has_table(self, name, schema=None):
        return name == "knowledge_chunks" and schema == "public"

    def get_columns(self, table, schema=None):
        if table == "knowledge_chunks":
            return [{"name": key, "type": "INTEGER"} for key in ("id", "document_id", "chunk_index", "page_number")]
        return [{"name": key, "nullable": False} for key in ("id", "file_name", "file_type", "file_hash", "file_size", "created_at", "chunk_count")]

    def get_unique_constraints(self, *_args, **_kwargs):
        return [{"column_names": ["document_id", "chunk_index"]}]

    def get_foreign_keys(self, *_args, **_kwargs):
        return [{"constrained_columns": ["document_id"], "referred_table": "documents", "referred_schema": "public"}]

    def get_indexes(self, *_args, **_kwargs):
        return [{"unique": True, "column_names": ["file_hash"]}]

    def get_pk_constraint(self, *_args, **_kwargs):
        return {"constrained_columns": ["id"]}

    def get_check_constraints(self, *_args, **_kwargs):
        return [
            {"sqltext": "chunk_index IS NULL OR chunk_index >= 0"},
            {"sqltext": "document_id IS NULL OR chunk_index IS NOT NULL"},
            {"sqltext": "page_number IS NULL OR page_number >= 1"},
        ]


class MigrationTests(unittest.TestCase):
    def test_migration_is_explicit_transactional_and_rerunnable_ddl(self):
        engine = FakeEngine()
        with patch.object(migrate_documents, "inspect", return_value=FakeInspector()):
            migrate_documents.migrate(engine)
        sql = "\n".join(engine.connection.statements)
        self.assertIn("SET LOCAL lock_timeout", sql)
        self.assertIn("pg_advisory_xact_lock", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS public.documents", sql)
        self.assertIn("ADD COLUMN IF NOT EXISTS document_id", sql)
        self.assertIn("uq_knowledge_chunks_document_chunk", sql)

    def test_incompatible_existing_column_stops_migration(self):
        inspector = FakeInspector()
        inspector.get_columns = lambda *_args, **_kwargs: [{"name": "document_id", "type": "TEXT"}]
        with patch.object(migrate_documents, "inspect", return_value=inspector):
            with self.assertRaisesRegex(RuntimeError, "incompatible type"):
                migrate_documents.migrate(FakeEngine())


if __name__ == "__main__":
    unittest.main()
