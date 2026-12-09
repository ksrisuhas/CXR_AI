import hashlib
from pathlib import Path
from datetime import datetime, timezone

try:  # Supports both script execution and package imports.
    from .document_loader import SUPPORTED_EXTENSIONS
except ImportError:  # pragma: no cover - exercised by the standalone CLI path
    from document_loader import SUPPORTED_EXTENSIONS


def calculate_file_hash(file_path):
    """Calculate the SHA-256 hash of a file."""

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(lambda: file.read(65536), b""):
            sha256.update(block)

    return sha256.hexdigest()


def extract_metadata(file_path):
    """Extract metadata from a supported document."""

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Document not found: {file_path}"
        )

    extension = file_path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )

    metadata = {
        "file_name": file_path.name,
        "file_type": extension.lstrip("."),
        "file_size": file_path.stat().st_size,
        "file_hash": calculate_file_hash(file_path),
        "created_at": datetime.now(timezone.utc)
    }

    return metadata
