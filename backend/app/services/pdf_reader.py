import pymupdf

MAX_PDF_PAGES = 200


def extract_pdf_pages(pdf_bytes: bytes) -> list[dict[str, int | str]]:
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
            if not document.is_pdf:
                raise ValueError("Invalid or corrupted PDF.")
            if document.needs_pass:
                raise ValueError("Cannot extract text from an encrypted PDF.")
            if document.page_count > MAX_PDF_PAGES:
                raise ValueError("PDF exceeds the 200-page limit.")

            return [
                {"page": index + 1, "text": page.get_text()}
                for index, page in enumerate(document)
            ]
    except RuntimeError as error:
        raise ValueError("Invalid or corrupted PDF.") from error
