"""Explicit, additive PostgreSQL migration for document registration.

This module never connects to a database when imported. Run it only after a
verified backup and explicit approval for the target database:

    python -m Backend.semantic_search_engine.app.migrate_documents
"""

from sqlalchemy import inspect, text


LOCK_TIMEOUT = "5s"


def _validate_existing_columns(connection):
    inspector = inspect(connection)
    if not inspector.has_table("knowledge_chunks", schema="public"):
        raise RuntimeError("public.knowledge_chunks does not exist; migration stopped")

    columns = {column["name"]: column for column in inspector.get_columns("knowledge_chunks", schema="public")}
    expected = {
        "document_id": "INTEGER",
        "chunk_index": "INTEGER",
        "page_number": "INTEGER",
    }
    for name, type_name in expected.items():
        if name in columns and str(columns[name]["type"]).upper() != type_name:
            raise RuntimeError(f"public.knowledge_chunks.{name} has incompatible type")


def migrate(engine):
    """Apply the additive registry schema in one transaction, safely rerunnable."""
    with engine.begin() as connection:
        connection.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtext('cxr_ai_documents_migration_v1'))"))
        _validate_existing_columns(connection)

        connection.execute(text("""
            CREATE TABLE IF NOT EXISTS public.documents (
                id SERIAL PRIMARY KEY,
                file_name TEXT NOT NULL,
                file_type VARCHAR(10) NOT NULL,
                file_hash VARCHAR(64) NOT NULL,
                file_size BIGINT NOT NULL CHECK (file_size >= 0),
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                chunk_count INTEGER NOT NULL DEFAULT 0 CHECK (chunk_count >= 0),
                CONSTRAINT uq_documents_file_hash UNIQUE (file_hash)
            )
        """))

        connection.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_documents_file_hash
            ON public.documents (file_hash)
        """))

        connection.execute(text("""
            ALTER TABLE public.knowledge_chunks
            ADD COLUMN IF NOT EXISTS document_id INTEGER,
            ADD COLUMN IF NOT EXISTS chunk_index INTEGER,
            ADD COLUMN IF NOT EXISTS page_number INTEGER
        """))

        connection.execute(text("""
            DO $$ BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'public.knowledge_chunks'::regclass
                      AND conname = 'fk_knowledge_chunks_document_id'
                ) THEN
                    ALTER TABLE public.knowledge_chunks
                    ADD CONSTRAINT fk_knowledge_chunks_document_id
                    FOREIGN KEY (document_id) REFERENCES public.documents(id);
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'public.knowledge_chunks'::regclass
                      AND conname = 'uq_knowledge_chunks_document_chunk'
                ) THEN
                    ALTER TABLE public.knowledge_chunks
                    ADD CONSTRAINT uq_knowledge_chunks_document_chunk
                    UNIQUE (document_id, chunk_index);
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'public.knowledge_chunks'::regclass
                      AND conname = 'ck_knowledge_chunks_chunk_index_nonnegative'
                ) THEN
                    ALTER TABLE public.knowledge_chunks
                    ADD CONSTRAINT ck_knowledge_chunks_chunk_index_nonnegative
                    CHECK (chunk_index IS NULL OR chunk_index >= 0);
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'public.knowledge_chunks'::regclass
                      AND conname = 'ck_knowledge_chunks_document_chunk_index_required'
                ) THEN
                    ALTER TABLE public.knowledge_chunks
                    ADD CONSTRAINT ck_knowledge_chunks_document_chunk_index_required
                    CHECK (document_id IS NULL OR chunk_index IS NOT NULL);
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conrelid = 'public.knowledge_chunks'::regclass
                      AND conname = 'ck_knowledge_chunks_page_number_positive'
                ) THEN
                    ALTER TABLE public.knowledge_chunks
                    ADD CONSTRAINT ck_knowledge_chunks_page_number_positive
                    CHECK (page_number IS NULL OR page_number >= 1);
                END IF;
            END $$
        """))

        constraints = inspect(connection).get_unique_constraints("knowledge_chunks", schema="public")
        unique_columns = {tuple(item.get("column_names") or ()) for item in constraints}
        if ("document_id", "chunk_index") not in unique_columns:
            raise RuntimeError("Migration verification failed for document/chunk uniqueness")

        foreign_keys = inspect(connection).get_foreign_keys("knowledge_chunks", schema="public")
        if not any(
            fk.get("constrained_columns") == ["document_id"]
            and fk.get("referred_table") == "documents"
            and fk.get("referred_schema") == "public"
            for fk in foreign_keys
        ):
            raise RuntimeError("Migration verification failed for document foreign key")

        checks = inspect(connection).get_check_constraints("knowledge_chunks", schema="public")
        check_texts = [str(item.get("sqltext", "")).lower().replace(" ", "") for item in checks]
        for fragment, name in (
            ("chunk_index>=0", "nonnegative chunk index"),
            ("document_idisnullorchunk_indexisnotnull", "required chunk index for registered rows"),
            ("page_number>=1", "positive page number"),
        ):
            if not any(fragment in check for check in check_texts):
                raise RuntimeError(f"Migration verification failed for {name}")

        document_column_info = inspect(connection).get_columns("documents", schema="public")
        document_columns = {column["name"] for column in document_column_info}
        required = {"id", "file_name", "file_type", "file_hash", "file_size", "created_at", "chunk_count"}
        if not required <= document_columns:
            raise RuntimeError("Migration verification failed for public.documents columns")
        document_by_name = {column["name"]: column for column in document_column_info}
        if any(document_by_name[name].get("nullable", True) for name in ("id", "file_name", "file_type", "file_hash", "file_size", "created_at", "chunk_count")):
            raise RuntimeError("Migration verification failed for required public.documents columns")
        if inspect(connection).get_pk_constraint("documents", schema="public").get("constrained_columns") != ["id"]:
            raise RuntimeError("Migration verification failed for public.documents primary key")
        document_unique_indexes = inspect(connection).get_indexes("documents", schema="public")
        if not any(index.get("unique") and index.get("column_names") == ["file_hash"] for index in document_unique_indexes):
            raise RuntimeError("Migration verification failed for document hash uniqueness")


def main():
    from .database import engine

    migrate(engine)
    print("Document registry migration applied and verified.")


if __name__ == "__main__":
    main()
