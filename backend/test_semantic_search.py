import argparse

from app.services.embedding_service import generate_embedding
from app.services.search_service import search_similar_chunks


def main(user_id: str) -> None:
    question = "How does KnowledgeHub AI find relevant information?"
    print(f"Question: {question}")

    embedding = generate_embedding(question)
    results = search_similar_chunks(embedding, user_id=user_id, match_count=5)

    if not results:
        print("No matching chunks found.")
        return

    for result in results:
        print(f"\nDocument ID: {result['document_id']}")
        print(f"Filename: {result['filename']}")
        print(f"Chunk index: {result['chunk_index']}")
        print(f"Page number: {result['page_number']}")
        print(f"Similarity: {result['similarity']}")
        print(f"Content: {result['content']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("user_id", help="Supabase user UUID to scope the search.")
    main(parser.parse_args().user_id)
