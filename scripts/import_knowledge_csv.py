"""
Import XR knowledge entries from a CSV into public.knowledge_base.

Run from the repository root:
    python scripts/import_knowledge_csv.py --csv scripts/cxr_ai_knowledge_entries_50.csv
    python scripts/import_knowledge_csv.py --csv scripts/cxr_ai_knowledge_entries_50.csv --apply

The first command is a dry run. The second performs the database insert.
Existing titles are skipped case-insensitively. CSV IDs and created_at are ignored;
PostgreSQL generates IDs and embeddings are generated locally with the project's
existing all-MiniLM-L6-v2 embedder.
"""

import argparse
import csv
import sys
from pathlib import Path

# Make the project root importable when this script is run from /scripts.
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from Backend.database.connection import SessionLocal
from Backend.models.kbEntry_db import Entry_Model
from Backend.semantic_search_engine.app.embedder import generate_embedding


def parse_tags(value: str | None) -> list[str]:
    if not value:
        return []
    return [tag.strip() for tag in value.split(";") if tag.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Path to the source CSV")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Commit inserts. Without this flag, only show a dry-run summary.",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv).resolve()
    if not csv_path.is_file():
        print(f"CSV file not found: {csv_path}")
        return 1

    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    required = {"title", "category", "problem", "solution"}
    if not rows or not required.issubset(rows[0].keys()):
        print(f"CSV must contain columns: {', '.join(sorted(required))}")
        return 1

    db = SessionLocal()
    inserted = 0
    skipped = 0
    try:
        existing_titles = {
            (title or "").strip().casefold()
            for (title,) in db.query(Entry_Model.title).all()
        }

        pending = []
        for line_number, row in enumerate(rows, start=2):
            title = (row.get("title") or "").strip()
            category = (row.get("category") or "").strip()
            problem = (row.get("problem") or "").strip()
            solution = (row.get("solution") or "").strip()

            if not all((title, category, problem, solution)):
                raise ValueError(
                    f"CSV row {line_number} has an empty required field."
                )

            normalized_title = title.casefold()
            if normalized_title in existing_titles:
                skipped += 1
                continue

            tags = parse_tags(row.get("tags"))
            code_snippet = (row.get("code_snippet") or "").strip()
            embedding = generate_embedding(f"{title} {problem}")

            pending.append(
                Entry_Model(
                    title=title,
                    category=category,
                    problem=problem,
                    solution=solution,
                    codeSnippet=code_snippet,
                    tags=tags,
                    embedding=embedding,
                )
            )
            existing_titles.add(normalized_title)

        if args.apply:
            db.add_all(pending)
            db.commit()
            inserted = len(pending)
            print("Import committed successfully.")
        else:
            inserted = len(pending)
            print("DRY RUN ONLY — no database changes were made.")

        print(f"CSV rows read: {len(rows)}")
        print(f"New entries {'to insert' if not args.apply else 'inserted'}: {inserted}")
        print(f"Skipped existing/duplicate titles: {skipped}")
        print("Existing knowledge_chunks rows are not modified.")
        if not args.apply:
            print("Re-run with --apply to perform the insert.")

        return 0

    except Exception as exc:
        db.rollback()
        print(f"Import failed; transaction rolled back: {exc}")
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
