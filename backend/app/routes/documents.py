import logging
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..services.document_processor import process_document
from ..services.document_storage import store_document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents")

CHUNK_SIZE = 1024 * 1024
MAX_UPLOAD_SIZE = 10 * CHUNK_SIZE


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
) -> dict[str, str | int]:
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

        await file.seek(0)
        file_bytes = await file.read()
        try:
            chunks = process_document(filename, file_bytes)
        except ValueError as error:
            raise HTTPException(
                status_code=400, detail=f"Failed to process document: {error}"
            ) from error

        try:
            document_id = store_document(filename, file_bytes, chunks)
        except Exception as error:
            logger.exception("Failed to store document.")
            raise HTTPException(
                status_code=500, detail="Failed to store document."
            ) from error

        return {
            "filename": filename,
            "extension": extension,
            "size": size,
            "chunk_count": len(chunks),
            "document_id": document_id,
        }
    finally:
        await file.close()
