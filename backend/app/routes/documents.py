import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from ..auth import get_current_user_id
from ..services.document_processor import process_document
from ..services.document_storage import delete_document, list_documents, store_document
from ..services.embedding_service import generate_embeddings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents")

CHUNK_SIZE = 1024 * 1024
MAX_UPLOAD_SIZE = 10 * CHUNK_SIZE


@router.get("")
def get_documents(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    try:
        return {"documents": list_documents(user_id, limit)}
    except Exception as error:
        logger.exception("Failed to list documents.")
        raise HTTPException(
            status_code=500, detail="Failed to list documents."
        ) from error


@router.delete("/{document_id}")
def remove_document(
    document_id: UUID,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, str]:
    try:
        deleted = delete_document(str(document_id), user_id)
    except Exception as error:
        logger.exception("Failed to delete document.")
        raise HTTPException(
            status_code=500, detail="Failed to delete document."
        ) from error

    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"message": "Document deleted successfully."}


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
) -> dict[str, str | int]:
    try:
        filename = file.filename
        extension = Path(filename or "").suffix.lower()
        if not filename or not filename.strip() or extension not in {".pdf", ".txt"}:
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

        if not chunks:
            raise HTTPException(
                status_code=400, detail="Document contains no extractable text."
            )

        chunk_texts = [chunk["text"] for chunk in chunks]
        try:
            embeddings = generate_embeddings(chunk_texts)
            if len(embeddings) != len(chunks):
                raise ValueError("Embedding count does not match chunk count.")
        except Exception as error:
            raise HTTPException(
                status_code=502, detail="Failed to generate embeddings."
            ) from error

        for chunk, embedding in zip(chunks, embeddings):
            chunk["embedding"] = embedding

        try:
            document_id = store_document(filename, file_bytes, chunks, user_id)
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
