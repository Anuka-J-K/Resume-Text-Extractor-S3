"""
AI-101 — Resume Text Extraction: PDF Parsing using PyMuPDF
SRS Reference : FR-101
Task          : SE-46
Author        : Anuka
"""

import os    # For file handling and path operations.
import fitz  # PyMuPDF library for PDF processing


# -- Constants -----------------------------------------------------------------
MAX_FILE_SIZE_MB = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSION = ".pdf"


# -- Core extraction function -------------------------------------------------
def extract_text_from_pdf(pdf_path: str) -> dict:
    """
    Extracts raw text from a PDF resume.

    Handles:
    - File-not-found
    - Wrong extension              (FR-101 §1 – validate file type)
    - File too large               (FR-101 §1 – validate size ≤ 10 MB)
    - Image-only (scanned) PDFs    (AI-101 acceptance criterion)
    - Multi-page PDFs              (AI-101 acceptance criterion)
    """

    # Initialize result structure with defaults.
    result = {
        "success"   : False,
        "file_name" : os.path.basename(pdf_path),
        "page_count": 0,
        "word_count": 0,
        "text"      : "",
        "error"     : "",
    }

    # -- 1. Validate file exists -----------------------------------------------
    if not os.path.exists(pdf_path):
        result["error"] = f"File not found: '{pdf_path}'"
        return result

    # -- 2. Validate file extension (FR-101 §1) --------------------------------
    _, ext = os.path.splitext(pdf_path)  # Get only the file extension for validation and ignore the name (name = _ , extention = ext).
    if ext.lower() != ALLOWED_EXTENSION:
        result["error"] = (
            f"Invalid file type '{ext}'. Only '{ALLOWED_EXTENSION}' is accepted."
        )
        return result

    # -- 3. Validate file size ≤ 10 MB (FR-101 §1) ----------------------------
    file_size = os.path.getsize(pdf_path)
    if file_size > MAX_FILE_SIZE_BYTES:
        result["error"] = (
            f"File size {file_size / (1024*1024):.2f} MB exceeds "
            f"the {MAX_FILE_SIZE_MB} MB limit."
        )
        return result

    # -- 4. Open and extract text (FR-101 §3 – PyMuPDF) -----------------------
    document = fitz.open(pdf_path)
    result["page_count"] = len(document)

    pages_text = []                                         # Collect text from all pages to handle multi-page PDFs (AI-101 acceptance criterion).
    for page_num, page in enumerate(document, start=1):     # Extract text from each page and append to the list.
        page_text = page.get_text()
        pages_text.append(page_text)

    document.close()

    full_text = "\n".join(pages_text)

    # -- 5. Detect image-only PDF (AI-101 acceptance criterion) ---------------
    if not full_text.strip():
        result["error"] = (
            "Image-only PDF detected. Text extraction is not possible. "
            "OCR processing would be required."
        )
        return result

    # -- 6. Return structured result -------------------------------------------
    result["success"]    = True
    result["text"]       = full_text.strip()
    result["word_count"] = len(full_text.split())
    return result


# -- Batch runner (tests against all sample files) -----------------------------
def run_batch(pdf_dir: str):
    """
    Runs extraction on all PDFs found in `pdf_dir`.
    Prints a summary table and per-file extracted text.
    Designed to validate the >90% accuracy requirement across 10 sample files.
    """
    if not os.path.isdir(pdf_dir):
        print(f"[ERROR] Directory not found: '{pdf_dir}'")
        return

    pdf_files = sorted(
        f for f in os.listdir(pdf_dir) if f.lower().endswith(".pdf")
    )

    if not pdf_files:
        print(f"[ERROR] No PDF files found in '{pdf_dir}'")
        return

    print(f"\n{'='*65}")
    print(f"  AI-101 — PDF Text Extraction  |  Files found: {len(pdf_files)}")
    print(f"{'='*65}\n")

    passed = 0
    failed = 0

    for filename in pdf_files:
        full_path = os.path.join(pdf_dir, filename)
        result    = extract_text_from_pdf(full_path)

        print(f"{'-'*65}")
        print(f"  File      : {result['file_name']}")

        if result["success"]:
            print(f"  Pages     : {result['page_count']}")
            print(f"  Words     : {result['word_count']}")
            print(f"  Status    :  Success")
            print(f"{'-'*65}")
            print("\n--- EXTRACTED TEXT (first 500 chars) ---\n")
            print(result["text"][:500])
            print("\n[... truncated - full text available via extract_text_from_pdf() ...]")
            passed += 1
        else:
            print(f"  Status    :  Failed")
            print(f"  Reason    : {result['error']}")
            failed += 1

        print()

    # -- Summary ---------------------------------------------------------------
    total = passed + failed
    success_rate = (passed / total * 100) if total > 0 else 0

    print(f"{'='*65}")
    print(f"  SUMMARY — Total: {total} | Passed: {passed} | Failed: {failed}")
    print(f"  Success Rate : {success_rate:.1f}%  (Target: >90%)")
    print(
        f"  Result       : {' MEETS target' if success_rate >= 90 else ' BELOW target'}"
    )
    print(f"{'='*65}\n")


# -- Single-file runner --------------------------------------------------------
def run_single(pdf_path: str):
    """Extracts and prints text from a single PDF file."""
    result = extract_text_from_pdf(pdf_path)

    print(f"\n{'='*65}")
    print(f"  AI-101 - PDF Text Extraction")
    print(f"{'='*65}")
    print(f"  File      : {result['file_name']}")

    if result["success"]:
        print(f"  Pages     : {result['page_count']}")
        print(f"  Words     : {result['word_count']}")
        print(f"  Status    :  Success")
        print(f"{'-'*65}")
        print("\nEXTRACTED TEXT:\n")
        print(result["text"])
    else:
        print(f"  Status    :  Failed")
        print(f"  Reason    : {result['error']}")

    print(f"\n{'='*65}\n")


# -- Entry point ---------------------------------------------------------------
if __name__ == "__main__":
    # -- Option A: test a single file ------------------------------------------
    run_single("PDF/Person1-CV-251.pdf")

    # -- Option B: batch test against all sample PDFs ---------------------------
    #run_batch("PDF")   # ← point this at your sample folder
