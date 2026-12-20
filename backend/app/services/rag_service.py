from typing import Any
from uuid import UUID

from .answer_service import generate_answer
from .embedding_service import generate_embedding
from .search_service import search_similar_chunks


def answer_question(
    question: str,
    user_id: str,
    match_count: int = 5,
    document_id: str | None = None,
) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must be a non-empty string.")
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be a non-empty string.")
    if not isinstance(match_count, int) or isinstance(match_count, bool) or match_count <= 0:
        raise ValueError("match_count must be a positive integer.")
    if document_id is not None:
        if not isinstance(document_id, str):
            raise ValueError("document_id must be a valid UUID string or None.")
        try:
            UUID(document_id)
        except ValueError as error:
            raise ValueError("document_id must be a valid UUID string or None.") from error

    embedding = generate_embedding(question)
    chunks = search_similar_chunks(
        embedding,
        user_id=user_id,
        match_count=match_count,
        document_id=document_id,
    )
    if not chunks:
        return {"answer": "No relevant document information was found.", "sources": []}

    answer = generate_answer(question, chunks)
    sources = [
        {
            "document_id": chunk["document_id"],
            "filename": chunk["filename"],
            "chunk_index": chunk["chunk_index"],
            "page_number": chunk["page_number"],
            "similarity": chunk["similarity"],
        }
        for chunk in chunks
    ]
    return {"answer": answer, "sources": sources}
