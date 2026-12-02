from pathlib import Path
import pymupdf

# Locate the project folder and the PDF
PROJECT_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = PROJECT_DIR / "data" / "raw" / "sample.pdf"

def extract_text_from_pdf(pdf_path):
    """Extract text from each page of a PDF."""
    pages = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text().strip()

            pages.append({
                "page": page_number,
                "text": text
            })

    return pages


if __name__ == "__main__":
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
    else:
        pages = extract_text_from_pdf(PDF_PATH)

        for page in pages:
            print(f"\n--- Page {page['page']} ---")
            print(page["text"])