from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TypedDict
from uuid import uuid4

from ..supabase_client import supabase


class ProcessedChunk(TypedDict):
    chunk_index: int
    page_number: int | None
    text: str
    embedding: list[float]


def list_documents(user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100.")

    response = (
        supabase.schema("public")
        .table("documents")
        .select("id,filename,file_type,file_size,created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    if not isinstance(response.data, list) or not all(
        isinstance(record, dict) for record in response.data
    ):
        raise ValueError("The document listing response is invalid.")
    return response.data


def delete_document(document_id: str, user_id: str) -> bool:
    response = (
        supabase.schema("public")
        .table("documents")
        .select("storage_path")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not isinstance(response.data, list):
        raise ValueError("The document lookup response is invalid.")
    if not response.data:
        return False

    storage_path = response.data[0].get("storage_path")
    if not isinstance(storage_path, str) or not storage_path:
        raise ValueError("The document has an invalid storage path.")

    supabase.storage.from_("documents").remove([storage_path])
    try:
        supabase.schema("public").table("documents").delete().eq(
            "id", document_id
        ).eq("user_id", user_id).execute()
    except Exception as error:
        raise RuntimeError(
            "Storage deletion succeeded, but document metadata deletion failed."
        ) from error
    return True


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
    filename: str,
    file_bytes: bytes,
    chunks: Sequence[ProcessedChunk],
    user_id: str,
) -> str:
    document_id = str(uuid4())
    extension = Path(filename).suffix.lower()
    storage_path = f"{user_id}/{document_id}{extension}"

    try:
        supabase.storage.from_("documents").upload(storage_path, file_bytes)

        supabase.schema("public").table("documents").insert(
            {
                "id": document_id,
                "user_id": user_id,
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
