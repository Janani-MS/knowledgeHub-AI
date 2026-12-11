from pathlib import Path

from .chunker import chunk_text
from .pdf_reader import extract_pdf_pages
from .text_reader import extract_text


def process_document(filename: str, file_bytes: bytes) -> list[dict[str, str | int | None]]:
    extension = Path(filename).suffix.lower()
    pages: list[tuple[int | None, str]] = []
    if extension == ".pdf":
        for page in extract_pdf_pages(file_bytes):
            page_number = page["page"]
            text = page["text"]
            if not isinstance(page_number, int) or not isinstance(text, str):
                raise ValueError("Invalid page data returned by the PDF reader.")
            pages.append((page_number, text))
    elif extension == ".txt":
        pages.append((None, extract_text(file_bytes)))
    else:
        raise ValueError("Only PDF and TXT files are supported.")

    chunks: list[dict[str, str | int | None]] = []
    for number, page_text in pages:
        for chunk in chunk_text(page_text):
            chunks.append(
                {
                    "document_name": filename,
                    "page_number": number,
                    "chunk_index": len(chunks),
                    "text": chunk["text"],
                }
            )

    return chunks
