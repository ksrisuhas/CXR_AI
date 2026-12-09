from pathlib import Path
from io import BytesIO

from pypdf import PdfReader
from docx import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def extract_pdf_pages(file_path):
    """Return extracted PDF text paired with its one-based page number."""

    reader = PdfReader(file_path)

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text()

        if text:
            text = text.strip()
            if text:
                pages.append((page_number, text))

    return pages


def extract_pdf(file_path):
    """Extract text from a PDF document, preserving the legacy string API."""
    return "\n\n".join(text for _, text in extract_pdf_pages(file_path))


def extract_docx(file_path):
    """Extract paragraphs and tables from a Word document."""

    return _extract_docx_document(Document(file_path))


def _extract_docx_document(document):

    text_parts = []

    for block in document.iter_inner_content():

        if hasattr(block, "text"):
            if block.text.strip():
                text_parts.append(block.text)

        elif hasattr(block, "rows"):
            for row in block.rows:
                row_text = " | ".join(
                    cell.text for cell in row.cells
                )

                if row_text.strip():
                    text_parts.append(row_text)

    return "\n".join(text_parts)


def extract_plain_text(file_path):
    """Extract text from TXT and Markdown documents."""

    return Path(file_path).read_text(encoding="utf-8-sig")


def load_document_pages(file_path):
    """Load text blocks with optional page provenance.

    PDF blocks retain their one-based page number. Other formats return one
    block with a null page number because the source format has no stable page
    concept in this extractor.
    """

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

    return load_document_bytes(file_path.read_bytes(), extension, file_path.name)


def load_document_bytes(content, extension, file_name="document"):
    """Extract already-read bytes so ingestion hashes the exact parsed data."""
    extension = extension.lower()
    if not extension.startswith("."):
        extension = "." + extension
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file format: {extension}")

    if extension == ".pdf":
        reader = PdfReader(BytesIO(content))
        blocks = []
        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text()
            if text and text.strip():
                blocks.append((page_number, text.strip()))

    elif extension == ".docx":
        text = _extract_docx_document(Document(BytesIO(content)))
        blocks = [(None, text)]

    else:
        text = content.decode("utf-8-sig")
        blocks = [(None, text)]

    blocks = [(page, text.strip()) for page, text in blocks if text.strip()]

    if not blocks:
        raise ValueError(
            f"No extractable text found: {file_name}"
        )

    return blocks


def load_document(file_path):
    """Load a supported document into one string (backward-compatible API)."""
    return "\n\n".join(text for _, text in load_document_pages(file_path))
