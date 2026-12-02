from extract_pdf import extract_text_from_pdf, PDF_PATH


def split_text(text, chunk_size=500, overlap=100):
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


def create_chunk_records(pages, source_name):
    """Create chunks that retain their source PDF and page number."""
    records = []

    for page in pages:
        page_chunks = split_text(page["text"])

        for chunk_number, chunk_text in enumerate(page_chunks, start=1):
            records.append({
                "text": chunk_text,
                "source": source_name,
                "page": page["page"],
                "chunk_number": chunk_number,
            })

    return records


if __name__ == "__main__":
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
    else:
        pages = extract_text_from_pdf(PDF_PATH)
        records = create_chunk_records(pages, PDF_PATH.name)

        for record in records:
            print(
                f"\nSource: {record['source']} | "
                f"Page: {record['page']} | "
                f"Chunk: {record['chunk_number']}"
            )
            print(record["text"])