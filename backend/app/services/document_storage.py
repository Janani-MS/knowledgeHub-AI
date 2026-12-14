from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

from ..supabase_client import supabase


class ProcessedChunk(TypedDict):
    chunk_index: int
    page_number: int | None
    text: str
    embedding: list[float]


def _rollback_document(document_id: str, storage_path: str) -> list[str]:
    cleanup_actions: tuple[tuple[str, Callable[[], object]], ...] = (
        (
            "delete chunks",
            lambda: supabase.schema("public")
            .table("document_chunks")
            .delete()
            .eq("document_id", document_id)
            .execute(),
        ),
        (
            "delete metadata",
            lambda: supabase.schema("public")
            .table("documents")
            .delete()
            .eq("id", document_id)
            .execute(),
        ),
        (
            "remove uploaded file",
            lambda: supabase.storage.from_("documents").remove([storage_path]),
        ),
    )
    failed_actions: list[str] = []
    for action_name, action in cleanup_actions:
        try:
            action()
        except Exception:
            failed_actions.append(action_name)
    return failed_actions


def store_document(
    filename: str, file_bytes: bytes, chunks: Sequence[ProcessedChunk]
) -> str:
    document_id = str(uuid4())
    extension = Path(filename).suffix.lower()
    storage_path = f"{document_id}{extension}"

    try:
        supabase.storage.from_("documents").upload(storage_path, file_bytes)

        supabase.schema("public").table("documents").insert(
            {
                "id": document_id,
                "filename": filename,
                "file_type": extension.lstrip("."),
                "file_size": len(file_bytes),
                "storage_path": storage_path,
            }
        ).execute()

        if chunks:
            chunk_rows = [
                {
                    "document_id": document_id,
                    "chunk_index": chunk["chunk_index"],
                    "page_number": chunk["page_number"],
                    "content": chunk["text"],
                    "embedding": chunk["embedding"],
                }
                for chunk in chunks
            ]
            supabase.schema("public").table("document_chunks").insert(
                chunk_rows
            ).execute()
    except Exception as error:
        cleanup_errors = _rollback_document(document_id, storage_path)
        if cleanup_errors:
            raise RuntimeError(
                "Document insertion failed and rollback was incomplete: "
                + ", ".join(cleanup_errors)
            ) from error
        raise

    return document_id
