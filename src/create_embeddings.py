from sentence_transformers import SentenceTransformer

from extract_pdf import extract_text_from_pdf, PDF_PATH
from chunk_text import create_chunk_records


# A small model suitable for learning semantic search
MODEL_NAME = "all-MiniLM-L6-v2"


def main():
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
        return

    pages = extract_text_from_pdf(PDF_PATH)
    records = create_chunk_records(pages, PDF_PATH.name)

    if not records:
        print("No text chunks were found in the PDF.")
        return

    print("Loading embedding model...")
    model = SentenceTransformer(MODEL_NAME)

    texts = [record["text"] for record in records]
    embeddings = model.encode(texts)

    print(f"\nNumber of chunks: {len(records)}")
    print(f"Embedding dimensions: {len(embeddings[0])}")

    print("\nFirst chunk:")
    print(records[0]["text"][:200])

    print("\nFirst embedding (first 10 numbers):")
    print(embeddings[0][:10])


if __name__ == "__main__":
    main()