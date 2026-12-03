from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


MODEL_NAME = "all-MiniLM-L6-v2"
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "chroma_db"
COLLECTION_NAME = "knowledge_documents"


def main():
    # Connect to the saved database
    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    # Load the same model used to create the stored embeddings
    model = SentenceTransformer(MODEL_NAME)

    question = input("Ask a question about your PDF: ")

    # Convert the question into an embedding
    question_embedding = model.encode(question).tolist()

    # Search ChromaDB for the three closest chunks
    results = collection.query(
    query_embeddings=[question_embedding],
    n_results=min(10, collection.count()),
)

    print("\nMost relevant chunks:\n")

    for document, metadata, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        print(
            f"Source: {metadata['source']} | "
            f"Page: {metadata['page']} | "
            f"Chunk: {metadata['chunk_number']} | "
            f"Distance: {distance:.3f}"
        )
        print(document)
        print("-" * 60)


if __name__ == "__main__":
    main()