"""Safe, explicit document ingestion CLI.

Dry-run is the default. Writes require --write and target the configured
database, so only use that flag with an approved isolated database until the
shared CXR Master migration and corpus ingestion are explicitly authorized.
"""

import argparse
import math
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

try:
    from .chunker import chunk_text
    from .document_loader import SUPPORTED_EXTENSIONS, load_document_bytes
    from .document_metadata import calculate_file_hash, extract_metadata
    from .models import DocumentRecord, KnowledgeChunk
except ImportError:  # pragma: no cover - direct script compatibility
    from chunker import chunk_text
    from document_loader import SUPPORTED_EXTENSIONS, load_document_bytes
    from document_metadata import calculate_file_hash, extract_metadata
    from models import DocumentRecord, KnowledgeChunk


def discover_documents(path):
    """Return supported regular files in deterministic, recursive order."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Input path does not exist: {path}")
    if path.is_file():
        candidates = [path]
    elif path.is_dir():
        candidates = sorted((item for item in path.rglob("*") if item.is_file()), key=lambda p: str(p).casefold())
    else:
        raise ValueError(f"Input path is not a file or directory: {path}")
    return [item for item in candidates if item.suffix.lower() in SUPPORTED_EXTENSIONS]


def prepare_document(path, chunk_size=200, chunk_overlap=50):
    """Extract and chunk one stable file, rejecting changes during reading."""
    path = Path(path)
    source_bytes = path.read_bytes()
    metadata = extract_metadata(path)
    source_hash = calculate_file_hash(path)
    if len(source_bytes) != metadata["file_size"] or source_hash != metadata["file_hash"]:
        raise RuntimeError("File changed while its bytes were being read; retry after it is stable")
    blocks = load_document_bytes(source_bytes, path.suffix.lower(), path.name)
    if calculate_file_hash(path) != source_hash:
        raise RuntimeError("File changed during extraction; retry after it is stable")

    chunks = []
    for page_number, text in blocks:
        for content in chunk_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap):
            if content.strip():
                chunks.append((content, page_number))
    if not chunks:
        raise ValueError("No non-empty chunks were produced")
    return metadata, chunks


def allocate_chunk_ids(session, count):
    """Support legacy PostgreSQL tables whose integer primary key has no default.

    The primary key rejects concurrent allocations that collide. The enclosing
    transaction rolls back on a collision, so the caller can retry safely.
    """
    if session.get_bind().dialect.name != "postgresql":
        return None
    has_default = session.execute(text("""
        SELECT column_default IS NOT NULL OR is_identity = 'YES'
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'knowledge_chunks' AND column_name = 'id'
    """)).scalar_one()
    if has_default:
        return None
    last_id = session.execute(select(func.max(KnowledgeChunk.id))).scalar_one() or 0
    if last_id + count > 2147483647:
        raise ValueError("Legacy chunk ID range exhausted")
    return range(last_id + 1, last_id + count + 1)


def ingest_file(session, path, embedding_fn, chunk_size=200, chunk_overlap=50):
    """Register one document and all chunks in a single transaction."""
    try:
        metadata, chunks = prepare_document(path, chunk_size, chunk_overlap)
        existing = session.query(DocumentRecord).filter_by(file_hash=metadata["file_hash"]).one_or_none()
        if existing is not None:
            session.rollback()
            return "duplicate", 0

        vectors = []
        for content, _page in chunks:
            vector = embedding_fn(content)
            if hasattr(vector, "tolist"):
                vector = vector.tolist()
            if len(vector) != 384 or not all(math.isfinite(float(value)) for value in vector):
                raise ValueError("Embedding must contain 384 finite values")
            vectors.append(vector)

        document = DocumentRecord(
            file_name=metadata["file_name"],
            file_type=metadata["file_type"],
            file_hash=metadata["file_hash"],
            file_size=metadata["file_size"],
            created_at=metadata["created_at"],
            chunk_count=len(chunks),
        )
        session.add(document)
        session.flush()
        chunk_ids = allocate_chunk_ids(session, len(chunks))
        for index, ((content, page_number), vector) in enumerate(zip(chunks, vectors)):
            session.add(KnowledgeChunk(
                id=chunk_ids[index] if chunk_ids is not None else None,
                content=content,
                source=metadata["file_name"],
                embedding=vector,
                document_id=document.id,
                chunk_index=index,
                page_number=page_number,
            ))
        session.commit()
        return "processed", len(chunks)
    except IntegrityError:
        session.rollback()
        # A concurrent ingestion may have won the unique-hash race.
        metadata = extract_metadata(path)
        if session.query(DocumentRecord).filter_by(file_hash=metadata["file_hash"]).one_or_none():
            return "duplicate", 0
        raise
    except Exception:
        session.rollback()
        raise


def run(paths, write=False, chunk_size=200, chunk_overlap=50, batch_size=32):
    """Process files and return non-sensitive aggregate counters."""
    files = []
    for path in paths:
        files.extend(discover_documents(path))
    files = sorted(set(files), key=lambda p: str(p).casefold())
    counts = {"processed": 0, "duplicates": 0, "failed": 0, "chunks": 0, "discovered": len(files)}

    session = None
    embedding_fn = None
    if write:
        try:
            from .database import SessionLocal
            from .embedder import generate_embedding
        except ImportError:  # pragma: no cover - direct script compatibility
            from database import SessionLocal
            from embedder import generate_embedding

        session = SessionLocal()
        embedding_fn = generate_embedding

    try:
        for start in range(0, len(files), batch_size):
            for path in files[start:start + batch_size]:
                try:
                    if write:
                        status, chunk_count = ingest_file(session, path, embedding_fn, chunk_size, chunk_overlap)
                        counts["processed" if status == "processed" else "duplicates"] += 1
                        counts["chunks"] += chunk_count
                    else:
                        _metadata, chunks = prepare_document(path, chunk_size, chunk_overlap)
                        counts["processed"] += 1
                        counts["chunks"] += len(chunks)
                except Exception as error:
                    counts["failed"] += 1
                    # Report the filename and exception class only; never log document text.
                    print(f"FAILED {path.name}: {type(error).__name__}")
    finally:
        if session is not None:
            session.close()
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ingest PDF, DOCX, TXT, or Markdown documents")
    parser.add_argument("paths", nargs="+", help="Explicit files or folders to process")
    parser.add_argument("--write", action="store_true", help="Write to configured PostgreSQL database; default is dry-run")
    parser.add_argument("--chunk-size", type=int, default=200)
    parser.add_argument("--chunk-overlap", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args(argv)
    if args.chunk_size < 1 or not 0 <= args.chunk_overlap < args.chunk_size or args.batch_size < 1:
        parser.error("chunk size/batch size must be positive and overlap must be smaller than chunk size")
    counts = run(args.paths, args.write, args.chunk_size, args.chunk_overlap, args.batch_size)
    print("Mode: " + ("database write" if args.write else "dry-run (no database writes)"))
    print(" ".join(f"{key}={value}" for key, value in counts.items()))
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
