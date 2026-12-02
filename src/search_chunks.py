from sentence_transformers import SentenceTransformer, util

from extract_pdf import extract_text_from_pdf, PDF_PATH
from chunk_text import create_chunk_records


MODEL_NAME = "all-MiniLM-L6-v2"


def main():
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
        return

    # 1. Read the PDF and create source-aware chunks
    pages = extract_text_from_pdf(PDF_PATH)
    records = create_chunk_records(pages, PDF_PATH.name)

    if not records:
        print("No text chunks were found.")
        return

    # 2. Create embeddings for all chunks
    model = SentenceTransformer(MODEL_NAME)
    chunk_texts = [record["text"] for record in records]
    chunk_embeddings = model.encode(
        chunk_texts,
        convert_to_tensor=True
    )

    # 3. Get a question from the user
    question = input("Ask a question about your PDF: ")

    # 4. Create an embedding for the question
    question_embedding = model.encode(
        question,
        convert_to_tensor=True
    )

    # 5. Compare the question with each chunk
    similarities = util.cos_sim(
        question_embedding,
        chunk_embeddings
    )[0]

    # 6. Show the three most relevant chunks
    top_results = similarities.topk(k=min(3, len(records)))

    print("\nMost relevant chunks:\n")

    for score, index in zip(top_results.values, top_results.indices):
        record = records[index.item()]

        print(
            f"Similarity: {score.item():.3f} | "
            f"Source: {record['source']} | "
            f"Page: {record['page']} | "
            f"Chunk: {record['chunk_number']}"
        )
        print(record["text"])
        print("-" * 60)


if __name__ == "__main__":
    main()