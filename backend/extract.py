"""Text extraction from uploaded files (Part A).

Supported types: PDF (.pdf), Word (.docx), plain text (.txt).
"""
import io
import os

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class ExtractionError(Exception):
    """Raised when text cannot be read from the uploaded file."""


def get_extension(filename):
    return os.path.splitext(filename or "")[1].lower()


def is_allowed(filename):
    return get_extension(filename) in ALLOWED_EXTENSIONS


def _extract_pdf(data):
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("This PDF is password protected.")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("Could not read this PDF file.") from exc
    return "\n".join(pages)


def _extract_docx(data):
    import docx

    try:
        document = docx.Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs]
        # Text inside tables is not part of document.paragraphs.
        for table in document.tables:
            for row in table.rows:
                parts.extend(cell.text for cell in row.cells)
    except Exception as exc:
        raise ExtractionError("Could not read this Word file.") from exc
    return "\n".join(parts)


def _extract_txt(data):
    for encoding in ("utf-8-sig", "utf-8", "cp1250", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ExtractionError("Could not read this text file.")


def extract_text(filename, data):
    """Return the text of an uploaded file.

    filename: original file name (used to decide the type)
    data: the file contents as bytes
    """
    extension = get_extension(filename)
    if extension == ".pdf":
        text = _extract_pdf(data)
    elif extension == ".docx":
        text = _extract_docx(data)
    elif extension == ".txt":
        text = _extract_txt(data)
    else:
        raise ExtractionError("Unsupported file type. Use PDF, DOCX or TXT.")

    text = text.strip()
    if not text:
        raise ExtractionError("No text found in the file (it may be a scanned image).")
    return text
