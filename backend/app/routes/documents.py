from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..services.pdf_reader import extract_pdf_pages
from ..services.text_reader import extract_text

router = APIRouter(prefix="/documents")

CHUNK_SIZE = 1024 * 1024
MAX_UPLOAD_SIZE = 10 * CHUNK_SIZE


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
) -> dict[str, str | int | list[dict[str, int | str]]]:
    try:
        filename = file.filename
        extension = Path(filename or "").suffix.lower()
        if not filename or extension not in {".pdf", ".txt"}:
            raise HTTPException(status_code=400, detail="Only PDF and TXT files are supported.")

        size = 0
        while chunk := await file.read(CHUNK_SIZE):
            size += len(chunk)
            if size > MAX_UPLOAD_SIZE:
                raise HTTPException(status_code=413, detail="File exceeds the 10 MB limit.")

        response: dict[str, str | int | list[dict[str, int | str]]] = {
            "filename": filename,
            "extension": extension,
            "size": size,
        }
        if extension == ".pdf":
            await file.seek(0)
            pdf_bytes = await file.read()
            try:
                response["pages"] = extract_pdf_pages(pdf_bytes)
            except ValueError as error:
                raise HTTPException(
                    status_code=400, detail=f"Failed to extract PDF text: {error}"
                ) from error
        elif extension == ".txt":
            await file.seek(0)
            text_bytes = await file.read()
            try:
                response["text"] = extract_text(text_bytes)
            except ValueError as error:
                raise HTTPException(
                    status_code=400, detail=f"Failed to decode TXT text: {error}"
                ) from error

        return response
    finally:
        await file.close()
