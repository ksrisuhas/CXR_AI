from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import engine


def main():

    print("\nDATABASE INSPECTION")
    print("=" * 60)

    try:
      with engine.connect() as conn:

        # Database connection information
        result = conn.execute(text("""
            SELECT
                current_user,
                current_database(),
                current_schema()
        """)).fetchone()

        print("\nCONNECTION DETAILS")
        print("-" * 60)

        print(f"Database user: {result[0]}")
        print(f"Database name: {result[1]}")
        print(f"Current schema: {result[2]}")

        # Existing database tables
        print("\nEXISTING TABLES")
        print("-" * 60)

        tables = conn.execute(text("""
            SELECT tablename, tableowner
            FROM pg_tables
            WHERE schemaname = current_schema()
            ORDER BY tablename
        """))

        for table in tables:
            print(f"Table: {table[0]} | Owner: {table[1]}")

        for table_name in ("knowledge_base", "knowledge_chunks", "documents"):
            exists = conn.execute(text("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = current_schema() AND table_name = :name
                )
            """), {"name": table_name}).scalar()
            if exists:
                count = conn.execute(text(f'SELECT COUNT(*) FROM "{table_name}"')).scalar()
                print(f"{table_name} row count: {count}")

        # Existing knowledge chunk count
        print("\nKNOWLEDGE CHUNK COUNT")
        print("-" * 60)

        # Legacy chunk rows remain unregistered until an explicit backfill plan.
        registered = conn.execute(text("""
            SELECT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = 'knowledge_chunks'
                  AND column_name = 'document_id'
            )
        """)).scalar()
        if registered:
            linked = conn.execute(text("""
                SELECT COUNT(*) FROM knowledge_chunks WHERE document_id IS NOT NULL
            """)).scalar()
            print(f"Registered document chunks: {linked}")

        # Current table structure
        print("\nKNOWLEDGE_CHUNKS STRUCTURE")
        print("-" * 60)

        columns = conn.execute(text("""
            SELECT
                column_name,
                data_type,
                is_nullable
            FROM information_schema.columns
            WHERE table_name = 'knowledge_chunks'
              AND table_schema = current_schema()
            ORDER BY ordinal_position
        """))

        for column in columns:
            print(
                f"{column[0]} | "
                f"Type: {column[1]} | "
                f"Nullable: {column[2]}"
            )

        # Schema permissions
        print("\nSCHEMA PERMISSIONS")
        print("-" * 60)

        can_create = conn.execute(text("""
            SELECT has_schema_privilege(
                current_user,
                current_schema(),
                'CREATE'
            )
        """)).scalar()

        print(f"CREATE permission: {can_create}")

        # Table permissions
        print("\nTABLE PERMISSIONS")
        print("-" * 60)

        for privilege in [
            "SELECT",
            "INSERT",
            "UPDATE",
            "DELETE"
        ]:

            allowed = conn.execute(
                text("""
                    SELECT has_table_privilege(
                        current_user,
                        'knowledge_chunks',
                        :privilege
                    )
                """),
                {"privilege": privilege}
            ).scalar()

            print(f"{privilege}: {allowed}")

      print("\n" + "=" * 60)
      print("Database inspection completed.")
    except SQLAlchemyError as error:
        # Avoid echoing the connection URL, remote address, or driver details.
        print(f"Read-only database inspection failed: {type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
