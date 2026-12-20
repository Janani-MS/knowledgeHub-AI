from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TypedDict
from unicodedata import category
from uuid import uuid4

from ..supabase_client import supabase


class ProcessedChunk(TypedDict):
    chunk_index: int
    page_number: int | None
    text: str
    embedding: list[float]


def sanitize_filename(filename: str) -> str:
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    sanitized = "".join(
        char
        for char in basename
        if char not in '<>:"/\\|?*' and category(char) not in {"Cc", "Cf"}
    )
    suffix = Path(sanitized).suffix
    if sanitized.lower() in {".pdf", ".txt"}:
        raise ValueError("Filename must have a valid basename.")
    stem = sanitized[:-len(suffix)] if suffix else sanitized
    if not any(char != "." and not char.isspace() for char in stem):
        raise ValueError("Filename must have a valid basename.")
    return sanitized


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


def _rollback_document(
    document_id: str,
    storage_path: str,
    *,
    chunks_may_exist: bool,
    metadata_may_exist: bool,
    storage_file_may_exist: bool,
) -> list[str]:
    cleanup_actions: list[tuple[str, Callable[[], object]]] = []
    if chunks_may_exist:
        cleanup_actions.append(
            (
                "delete chunks",
                lambda: supabase.schema("public")
                .table("document_chunks")
                .delete()
                .eq("document_id", document_id)
                .execute(),
            )
        )
    if metadata_may_exist:
        cleanup_actions.append(
            (
                "delete metadata",
                lambda: supabase.schema("public")
                .table("documents")
                .delete()
                .eq("id", document_id)
                .execute(),
            )
        )
    if storage_file_may_exist:
        cleanup_actions.append(
            (
                "remove uploaded file",
                lambda: supabase.storage.from_("documents").remove([storage_path]),
            )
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
    sanitized_filename = sanitize_filename(filename)
    extension = Path(sanitized_filename).suffix.lower()
    if extension not in {".pdf", ".txt"}:
        raise ValueError("Only PDF and TXT files are supported.")
    document_id = str(uuid4())
    storage_path = f"{user_id}/{document_id}{extension}"
    storage_file_may_exist = False
    metadata_may_exist = False
    chunks_may_exist = False

    try:
        storage_bucket = supabase.storage.from_("documents")
        storage_file_may_exist = True
        storage_bucket.upload(storage_path, file_bytes)

        metadata_insert = supabase.schema("public").table("documents").insert(
            {
                "id": document_id,
                "user_id": user_id,
                "filename": sanitized_filename,
                "file_type": extension.lstrip("."),
                "file_size": len(file_bytes),
                "storage_path": storage_path,
            }
        )
        metadata_may_exist = True
        metadata_insert.execute()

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
            chunks_insert = supabase.schema("public").table(
                "document_chunks"
            ).insert(chunk_rows)
            chunks_may_exist = True
            chunks_insert.execute()
    except Exception as error:
        cleanup_errors = _rollback_document(
            document_id,
            storage_path,
            chunks_may_exist=chunks_may_exist,
            metadata_may_exist=metadata_may_exist,
            storage_file_may_exist=storage_file_may_exist,
        )
        if cleanup_errors:
            raise RuntimeError(
                "Document insertion failed and rollback was incomplete: "
                + ", ".join(cleanup_errors)
            ) from error
        raise

    return document_id
