"""Load resumes from PDF, DOCX, TXT, and plain text sources."""

from __future__ import annotations

import io
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document


def load_text_file(path: Path) -> str:
    """Read a plain text file."""
    return path.read_text(encoding="utf-8", errors="replace")


def load_pdf(path: Path) -> str:
    """Extract text from a PDF using PyMuPDF."""
    doc = fitz.open(str(path))
    pages: list[str] = []
    for page in doc:
        pages.append(page.get_text())
    doc.close()
    return "\n".join(pages)


def load_docx(path: Path) -> str:
    """Extract text from a DOCX file using python-docx."""
    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs]
    # Also extract text from tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                paragraphs.append(cell.text)
    return "\n".join(paragraphs)


def load_resume(source: str) -> str:
    """Load resume text from a file path or raw text.

    Supports: .pdf, .docx, .txt, .md, and plain text (auto-detected).

    Args:
        source: File path or raw resume text.

    Returns:
        Extracted text content.

    Raises:
        FileNotFoundError: If file path does not exist.
        ValueError: If file format is unsupported.
    """
    path = Path(source)

    if path.is_file():
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return load_pdf(path)
        if suffix in (".docx", ".doc"):
            return load_docx(path)
        if suffix in (".txt", ".md", ".rst"):
            return load_text_file(path)
        raise ValueError(f"Unsupported file format: {suffix}")

    # Treat source as raw text if it contains newlines or is long enough
    if "\n" in source or len(source) > 50:
        return source

    raise FileNotFoundError(f"File not found and input too short for raw text: {source}")


def detect_format(source: str) -> str:
    """Detect the format of a resume source.

    Returns: 'pdf', 'docx', 'txt', or 'unknown'
    """
    path = Path(source)
    if path.is_file():
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return "pdf"
        if suffix in (".docx", ".doc"):
            return "docx"
        return "txt"
    return "txt"
