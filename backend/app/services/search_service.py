import math
from typing import Any

from ..supabase_client import supabase


def search_similar_chunks(
    query_embedding: list[float],
    user_id: str,
    match_count: int = 5,
    document_id: str | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(query_embedding, list):
        raise ValueError("Query embedding must be a list.")
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be a non-empty string.")
    if len(query_embedding) != 1536:
        raise ValueError("Query embedding must contain exactly 1536 values.")
    try:
        valid_embedding = all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in query_embedding
        )
    except OverflowError as error:
        raise ValueError("Query embedding must contain finite numeric values.") from error
    if not valid_embedding:
        raise ValueError("Query embedding must contain finite numeric values.")
    if not isinstance(match_count, int) or isinstance(match_count, bool) or match_count <= 0:
        raise ValueError("match_count must be a positive integer.")

    response = supabase.rpc(
        "match_document_chunks",
        {
            "query_embedding": query_embedding,
            "filter_user_id": user_id,
            "match_count": match_count,
            "filter_document_id": document_id,
        },
    ).execute()
    if not isinstance(response.data, list) or not all(
        isinstance(row, dict) for row in response.data
    ):
        raise ValueError("The search response must contain a list of matching rows.")
    return response.data
