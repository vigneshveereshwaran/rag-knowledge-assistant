import os
import re
import hashlib
from pathlib import Path
from io import BytesIO

import chromadb
import pymupdf
from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer
from google import genai


# --------------------------------------------------
# Configuration
# --------------------------------------------------

app = FastAPI(title="AI Knowledge Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "chroma_db"

COLLECTION_NAME = "knowledge_documents"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
GEMINI_MODEL = "gemini-3.5-flash-lite"

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}

load_dotenv(PROJECT_ROOT / ".env")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


# --------------------------------------------------
# Load embedding model and ChromaDB
# --------------------------------------------------

embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)

chroma_client = chromadb.PersistentClient(path=str(DB_PATH))
collection = chroma_client.get_or_create_collection(
    name=COLLECTION_NAME
)


# --------------------------------------------------
# Extract text from uploaded files
# --------------------------------------------------

def extract_text(filename: str, file_bytes: bytes) -> list[dict]:
    """Return extracted text as page-like records."""

    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        pages = []

        with pymupdf.open(stream=file_bytes, filetype="pdf") as pdf:
            for page_number, page in enumerate(pdf, start=1):
                pages.append({
                    "page": page_number,
                    "text": page.get_text(),
                })

        return pages

    if extension == ".docx":
        document = Document(BytesIO(file_bytes))
        text = "\n".join(
            paragraph.text for paragraph in document.paragraphs
        )

        return [{"page": 1, "text": text}]

    if extension == ".txt":
        text = file_bytes.decode("utf-8", errors="replace")
        return [{"page": 1, "text": text}]

    raise ValueError("Unsupported file type")


# --------------------------------------------------
# Split text into chunks
# --------------------------------------------------

def split_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 100,
) -> list[str]:
    """Split text into overlapping chunks."""

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be between zero and chunk size.")

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


# --------------------------------------------------
# Upload endpoint
# --------------------------------------------------

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename or "uploaded_file"
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF, DOCX, or TXT file.",
        )

    file_bytes = await file.read()

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    try:
        pages = extract_text(filename, file_bytes)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail=(
                "Could not read this file. Make sure it is a valid "
                "PDF, DOCX, or TXT file."
            ),
        )

    records = []

    for page in pages:
        page_chunks = split_text(page["text"])

        for chunk_number, chunk_text in enumerate(page_chunks, start=1):
            records.append({
                "text": chunk_text,
                "source": filename,
                "page": page["page"],
                "chunk_number": chunk_number,
            })

    if not records:
        raise HTTPException(
            status_code=400,
            detail="No readable text was found in the uploaded file.",
        )

    texts = [record["text"] for record in records]

    try:
        embeddings = embedding_model.encode(texts).tolist()
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not create embeddings: {error}",
        )

    # Generate a stable ID prefix for this file's content.
    file_hash = hashlib.sha256(
        filename.encode("utf-8") + file_bytes
    ).hexdigest()[:16]

    ids = [
        f"{file_hash}-page{record['page']}-chunk{record['chunk_number']}"
        for record in records
    ]

    try:
        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=[
                {
                    "source": record["source"],
                    "page": record["page"],
                    "chunk_number": record["chunk_number"],
                    "file_id": file_hash,
                }
                for record in records
            ],
        )
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not store the document: {error}",
        )

    return {
        "filename": filename,
        "characters_extracted": sum(
            len(page["text"]) for page in pages
        ),
        "chunks_stored": len(records),
        "message": "File processed and stored in ChromaDB.",
    }


# --------------------------------------------------
# Ask endpoint
# --------------------------------------------------

class AskRequest(BaseModel):
    question: str


@app.post("/ask")
def ask_question(request: AskRequest):
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please enter a question.",
        )

    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY was not found. Check your .env file.",
        )

    chunk_count = collection.count()

    if chunk_count == 0:
        raise HTTPException(
            status_code=400,
            detail="No documents are stored yet. Upload a file first.",
        )

    # Embed the question and retrieve extra results so duplicates
    # can be removed while retaining useful unique chunks.
    try:
        question_embedding = embedding_model.encode(question).tolist()

        results = collection.query(
            query_embeddings=[question_embedding],
            n_results=min(20, chunk_count),
            include=["documents", "metadatas", "distances"],
        )
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document search failed: {error}",
        )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    # --------------------------------------------------
    # Remove duplicate retrieved chunks
    # --------------------------------------------------

    unique_results = []
    seen_chunks = set()

    for document, metadata, distance in zip(
        documents, metadatas, distances
    ):
        source = metadata.get("source", "Unknown")
        page = metadata.get("page", "Unknown")

        normalized_text = " ".join(document.split()).casefold()
        duplicate_key = (source, str(page), normalized_text)

        if duplicate_key in seen_chunks:
            continue

        seen_chunks.add(duplicate_key)

        unique_results.append({
            "document": document,
            "metadata": metadata,
            "distance": distance,
        })

        if len(unique_results) >= 10:
            break

    if not unique_results:
        raise HTTPException(
            status_code=404,
            detail="No relevant document chunks were found.",
        )

    # --------------------------------------------------
    # Prepare context and source IDs for Gemini
    # --------------------------------------------------

    context_parts = []
    source_map = {}

    for index, result in enumerate(unique_results, start=1):
        document = result["document"]
        metadata = result["metadata"]

        source_id = f"Source {index}"
        source = metadata.get("source", "Unknown")
        page = metadata.get("page", "Unknown")

        source_map[source_id] = {
            "source_id": source_id,
            "source": source,
            "page": page,
        }

        context_parts.append(
            f"[{source_id} | {source}, page {page}]\n{document}"
        )

    context = "\n\n---\n\n".join(context_parts)

    prompt = f"""
You answer questions using only the provided document context.

Instructions:
- Answer using only the provided context.
- Cite supporting source IDs using this exact format: [Source 1].
- Use only source IDs that appear in the provided context.
- Put citations next to the statements they support.
- If the context does not contain the answer, say:
  "I couldn't find that information in the uploaded documents."
- Do not make up facts.

Document context:
{context}

User question:
{question}
"""

    gemini_client = None

    try:
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)

        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )

        answer = response.text or "Gemini did not return a text answer."

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Gemini request failed: {error}",
        )

    finally:
        if gemini_client is not None:
            gemini_client.close()

    # --------------------------------------------------
    # Collect cited source IDs
    # --------------------------------------------------

    # Match citation IDs such as:
    # [Source 1], [Source 9], or [Source 10]
    cited_numbers = re.findall(
        r"\[\s*Source\s+(\d+)\s*\]",
        answer,
        flags=re.IGNORECASE,
    )

    # Preserve citation order while removing repeated IDs.
    cited_numbers = list(dict.fromkeys(cited_numbers))

    cited_sources = []
    seen_sources = set()

    for number in cited_numbers:
        source_id = f"Source {number}"

        # Only return sources that were actually provided to Gemini.
        if source_id not in source_map:
            continue

        source_info = source_map[source_id]
        source_key = (
            source_info["source"],
            str(source_info["page"]),
        )

        # Return each source file/page combination only once.
        if source_key in seen_sources:
            continue

        seen_sources.add(source_key)
        cited_sources.append(source_info)

    return {
        "question": question,
        "answer": answer,
        "sources": cited_sources,
        "cited_source_ids": cited_numbers,
    }