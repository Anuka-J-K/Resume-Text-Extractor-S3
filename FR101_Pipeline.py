"""
FR-101 — Resume Upload and Parsing Pipeline (P0)
SRS Reference : FR-101
Author        : Anuka

Wires together all three steps from the SRS:
    Step 1 → Validate file type (PDF or DOCX) and size
    Step 2 → Upload file to S3-compatible storage with unique key
    Step 3 → Extract raw text using the correct parser

Usage:
    from FR101_Pipeline import process_resume

    result = process_resume(
        file_path    = "resumes/Person1-CV.pdf",
        candidate_id = "cand_001",
        bucket_name  = "aegis-resumes",
        endpoint_url = "http://localhost:9000",   # or None for AWS S3
        aws_access_key = "minioadmin",
        aws_secret_key = "minioadmin",
    )
"""

import glob   # For finding all files in a directory matching a pattern.
import os
from AI_101_PDF_Extractor  import extract_text_from_pdf    # For PDF text extraction (Step 3)
from AI_102_DOCX_Extractor import extract_text_from_docx   # For DOCX text extraction (Step 3)
from AI_103_S3_Uploader    import upload_resume            # For uploading to S3-compatible storage (Step 2)


# ── Constants ────────────────────────────────────────────────────────────────
ALLOWED_EXTENSIONS  = {".pdf", ".docx"}
MAX_FILE_SIZE_MB    = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


# ── Main Pipeline ─────────────────────────────────────────────────────────────
def process_resume(
    file_path     : str,
    candidate_id  : str,
    bucket_name   : str,
    endpoint_url  : str = None,
    aws_access_key: str = None,
    aws_secret_key: str = None,
    region        : str = "us-east-1",
) -> dict:
    """
    Full FR-101 pipeline — validate → upload → extract.

    Returns
    -------
    dict:
        success      (bool)
        step_failed  (str)   — 'validation' | 'upload' | 'extraction' | ''
        file_name    (str)
        candidate_id (str)
        storage_key  (str)   — S3 object key
        file_url     (str)   — full URL to stored file
        word_count   (int)
        extracted_text (str)
        error        (str)
    """
    result = {
        "success"        : False,
        "step_failed"    : "",
        "file_name"      : os.path.basename(file_path),
        "candidate_id"   : candidate_id,
        "storage_key"    : "",
        "file_url"       : "",
        "word_count"     : 0,
        "extracted_text" : "",
        "error"          : "",
    }

    _, ext = os.path.splitext(file_path)
    ext    = ext.lower()

    # ════════════════════════════════════════════════════════════════════════
    # STEP 1 — Validate file type and size  (FR-101 §1)
    # ════════════════════════════════════════════════════════════════════════
    print(f"  [Step 1] Validating file...")

    if not os.path.exists(file_path):
        result["step_failed"] = "validation"
        result["error"]       = f"File not found: '{file_path}'"
        return result

    if ext not in ALLOWED_EXTENSIONS:
        result["step_failed"] = "validation"
        result["error"]       = f"Invalid file type '{ext}'. Only PDF and DOCX are accepted."
        return result

    file_size = os.path.getsize(file_path)
    if file_size > MAX_FILE_SIZE_BYTES:
        result["step_failed"] = "validation"
        result["error"]       = (
            f"File size {file_size / (1024*1024):.2f} MB exceeds "
            f"the {MAX_FILE_SIZE_MB} MB limit."
        )
        return result

    print(f"  [Step 1]  Valid — {ext.upper()} | {file_size / 1024:.1f} KB")

    # ════════════════════════════════════════════════════════════════════════
    # STEP 2 — Upload to S3-compatible storage  (FR-101 §2)
    # ════════════════════════════════════════════════════════════════════════
    print(f"  [Step 2] Uploading to storage...")

    # The upload_resume function handles the actual upload process and returns a structured result indicating success or failure, along with any relevant information such as the storage key and file URL.
    upload_result = upload_resume(
        file_path     = file_path,
        candidate_id  = candidate_id,
        bucket_name   = bucket_name,
        endpoint_url  = endpoint_url,
        aws_access_key= aws_access_key,
        aws_secret_key= aws_secret_key,
        region        = region,
    )

    if not upload_result["success"]:
        result["step_failed"] = "upload"
        result["error"]       = upload_result["error"]
        return result

    result["storage_key"] = upload_result["storage_key"]
    result["file_url"]    = upload_result["file_url"]
    print(f"  [Step 2]  Uploaded → {result['storage_key']}")

    # ════════════════════════════════════════════════════════════════════════
    # STEP 3 — Extract raw text  (FR-101 §3)
    # ════════════════════════════════════════════════════════════════════════
    print(f"  [Step 3] Extracting text ({ext.upper()})...")

    # Depending on the file extension, we call the appropriate extraction function. 
    # Each function is designed to handle the specific format and structure of its respective file type, ensuring that we can accurately extract text from both PDFs and DOCX files.
    if ext == ".pdf":
        extraction = extract_text_from_pdf(file_path)
    else:
        extraction = extract_text_from_docx(file_path)

    if not extraction["success"]:
        result["step_failed"]  = "extraction"
        result["error"]        = extraction["error"]
        return result

    result["success"]         = True
    result["word_count"]      = extraction["word_count"]
    result["extracted_text"]  = extraction["text"]
    print(f"  [Step 3]  Extracted {result['word_count']} words")

    return result


# ── Pretty printer ────────────────────────────────────────────────────────────
def print_result(result: dict):
    print(f"\n{'═'*65}")
    print(f"  FR-101 Pipeline Result")
    print(f"{'═'*65}")
    print(f"  File         : {result['file_name']}")
    print(f"  Candidate    : {result['candidate_id']}")

    if result["success"]:
        print(f"  Status       :  All steps passed")
        print(f"  Storage Key  : {result['storage_key']}")
        print(f"  File URL     : {result['file_url']}")
        print(f"  Words        : {result['word_count']}")
        print(f"{'─'*65}")
        print(f"\nEXTRACTED TEXT (first 500 chars):\n")
        print(result["extracted_text"][:500])
        print("\n[... full text in result['extracted_text'] ...]")
    else:
        print(f"  Status       :  Failed at step: {result['step_failed'].upper()}")
        print(f"  Error        : {result['error']}")

    print(f"\n{'═'*65}\n")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # ── Configure storage connection ──────────────────────────────────────────
    BUCKET_NAME   = "resume-text-extractor"          # ← your bucket
    ENDPOINT_URL  = "http://localhost:9000"   # ← MinIO / R2 / Supabase, or None for AWS
    ACCESS_KEY    = "minioadmin"              # ← your key
    SECRET_KEY    = "minioadmin"             # ← your secret

    # ── Test cases ────────────────────────────────────────────────────────────

    pdf_folder = "PDF"   # PDF 
    docx_folder = "Docx" # Word 

    test_files = [] # We'll populate this list with all PDF and DOCX files found in the specified folders.

    # We use os.path.exists to check if the specified folders exist before attempting to list their contents.
    # This prevents errors if the folders are missing and allows us to provide a clear message about the number of files found for processing.
    if os.path.exists(pdf_folder):
        for filename in os.listdir(pdf_folder):
            if filename.lower().endswith(".pdf"):
                full_path = os.path.join(pdf_folder, filename)
                
                cand_id = f"cand_{filename.split('.')[0]}"
                test_files.append((full_path, cand_id))

    # We repeat the same process for the DOCX folder, ensuring that we gather all relevant files for testing the pipeline. 
    # By sorting the files alphabetically, we can maintain a consistent order in our test runs and reports.
    if os.path.exists(docx_folder):
        for filename in os.listdir(docx_folder):
            if filename.lower().endswith(".docx"):
                full_path = os.path.join(docx_folder, filename)
                cand_id = f"cand_{filename.split('.')[0]}"
                test_files.append((full_path, cand_id))

    
    print(f"Total files found: {len(test_files)}")

    # We then iterate over each file and its corresponding candidate ID, processing them through the pipeline and printing the results.
    for file_path, candidate_id in test_files:
        print(f"\n{'─'*65}")
        print(f"  Processing: {os.path.basename(file_path)}")
        print(f"{'─'*65}")

        result = process_resume(
            file_path     = file_path,
            candidate_id  = candidate_id,
            bucket_name   = BUCKET_NAME,
            endpoint_url  = ENDPOINT_URL,
            aws_access_key= ACCESS_KEY,
            aws_secret_key= SECRET_KEY,
        )

        print_result(result)
