import os
import re
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from google import genai
from sentence_transformers import SentenceTransformer


MODEL_NAME = "all-MiniLM-L6-v2"
GEMINI_MODEL = "gemini-3.5-flash-lite"

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "chroma_db"
COLLECTION_NAME = "knowledge_documents"


def main():
    load_dotenv()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY was not found. Check your .env file.")

    # Connect to the saved ChromaDB collection
    db_client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = db_client.get_or_create_collection(name=COLLECTION_NAME)

    chunk_count = collection.count()
    if chunk_count == 0:
        print("The database is empty. Run src.store_chunks first.")
        return

    # Load the same embedding model used when storing the chunks
    embedding_model = SentenceTransformer(MODEL_NAME)

    question = input("Ask a question about your PDF: ").strip()
    if not question:
        print("Please enter a question.")
        return

    # Convert the question into an embedding
    question_embedding = embedding_model.encode(question).tolist()

    # Retrieve up to 10 relevant chunks
    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=min(10, chunk_count),
    )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    # Give each retrieved chunk a source ID
    context_parts = []
    source_map = {}

    for index, (document, metadata) in enumerate(
        zip(documents, metadatas), start=1
    ):
        source_id = f"Source {index}"
        source = metadata.get("source", "Unknown")
        page = metadata.get("page", "Unknown")

        source_map[source_id] = (source, page)

        context_parts.append(
            f"[{source_id} | {source}, page {page}]\n{document}"
        )

    context = "\n\n---\n\n".join(context_parts)

    # Ask Gemini to answer using the retrieved PDF text
    gemini_client = genai.Client(api_key=api_key)

    prompt = f"""
You answer questions using the provided PDF context.

Instructions:
- Answer using only the provided context.
- Cite the source ID(s) that support your answer, using this format: [Source 1].
- Put citations next to the statements they support.
- If the context does not contain the answer, say:
  "I couldn't find that information in the provided PDF."
- Do not make up facts.

PDF context:
{context}

User question:
{question}
"""

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )

    answer = response.text or "Gemini did not return a text answer."

    print("\nAnswer:\n")
    print(answer)

    # Find source IDs cited in Gemini's answer
    cited_numbers = set(re.findall(r"\[Source\s+(\d+)\]", answer))

    print("\nSources cited:")
    if cited_numbers:
        unique_pages = set()

        for number in sorted(cited_numbers, key=int):
            source_id = f"Source {number}"

            if source_id in source_map:
                source, page = source_map[source_id]
                unique_pages.add((source, page))

        for source, page in sorted(
            unique_pages,
            key=lambda item: (str(item[0]), str(item[1]))
        ):
            print(f"- {source}, page {page}")
    else:
        print("Gemini did not cite any source IDs.")

    gemini_client.close()


if __name__ == "__main__":
    main()