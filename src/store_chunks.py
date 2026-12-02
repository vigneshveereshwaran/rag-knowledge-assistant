from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from extract_pdf import extract_text_from_pdf, PDF_PATH
from chunk_text import create_chunk_records


MODEL_NAME = "all-MiniLM-L6-v2"
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "chroma_db"
COLLECTION_NAME = "knowledge_documents"


def main():
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
        return

    # Read the PDF and create chunks with source/page information
    pages = extract_text_from_pdf(PDF_PATH)
    records = create_chunk_records(pages, PDF_PATH.name)

    if not records:
        print("No text chunks were found.")
        return

    # Create embeddings for the chunks
    print("Loading embedding model...")
    model = SentenceTransformer(MODEL_NAME)
    texts = [record["text"] for record in records]
    embeddings = model.encode(texts).tolist()

    # Open a persistent ChromaDB database
    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    # Add the chunks, embeddings, and source metadata
    ids = [f"{record['source']}-page{record['page']}-chunk{record['chunk_number']}"
           for record in records]

    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {
                "source": record["source"],
                "page": record["page"],
                "chunk_number": record["chunk_number"],
            }
            for record in records
        ],
    )

    print(f"Stored {len(records)} chunks in ChromaDB.")
    print(f"Database location: {DB_PATH}")


if __name__ == "__main__":
    main()