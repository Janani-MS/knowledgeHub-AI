from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter(prefix="/documents")

CHUNK_SIZE = 1024 * 1024
MAX_UPLOAD_SIZE = 10 * CHUNK_SIZE


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)) -> dict[str, str | int]:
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

        return {"filename": filename, "extension": extension, "size": size}
    finally:
        await file.close()
