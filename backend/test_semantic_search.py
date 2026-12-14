from app.services.embedding_service import generate_embedding
from app.services.search_service import search_similar_chunks


def main() -> None:
    question = "How does KnowledgeHub AI find relevant information?"
    print(f"Question: {question}")

    embedding = generate_embedding(question)
    results = search_similar_chunks(embedding, match_count=5)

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
    main()
