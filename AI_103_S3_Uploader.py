"""
AI-103 — Resume File Upload to S3-Compatible Storage
SRS Reference : FR-101  (Processing Step 2)
Task          : SE-45
Author        : Anuka

Storage key format:
    resumes/{candidate_id}/{uuid}.{ext}

Compatible with:
    - AWS S3
    - MinIO
    - Supabase Storage
    - Cloudflare R2
    - Any boto3-compatible endpoint
"""

import os       # For file handling and path operations.    
import uuid     # For generating unique identifiers for storage keys.
import boto3    # AWS SDK for Python, used for interacting with S3-compatible storage.
from botocore.exceptions import BotoCoreError, ClientError # For handling exceptions from boto3 operations.
import sys      # For configuring stdout encoding to UTF-8, ensuring proper handling of text output in various environments.


sys.stdout.reconfigure(encoding="utf-8") 


# ── Constants ────────────────────────────────────────────────────────────────
ALLOWED_EXTENSIONS   = {".pdf", ".docx"}
MAX_FILE_SIZE_MB     = 10
MAX_FILE_SIZE_BYTES  = MAX_FILE_SIZE_MB * 1024 * 1024


# ── S3 Client Factory ────────────────────────────────────────────────────────
def create_s3_client(
    endpoint_url: str  = None,      # None → real AWS S3 (leave blank), otherwise provide endpoint for MinIO/R2/Supabase
    aws_access_key: str = None,     # AWS / MinIO access key
    aws_secret_key: str = None,     # AWS / MinIO secret key
    region: str     = "us-east-1",  # AWS region (ignored by MinIO but required by boto3)
):
    """
    Creates and returns a boto3 S3 client.

    For AWS S3      : leave endpoint_url=None, pass real credentials or use IAM role.
    For MinIO/R2    : pass endpoint_url (e.g. 'http://localhost:9000').
    For Supabase    : pass endpoint_url from your project storage settings.

    Credentials are read from arguments first, then from environment variables:
        AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, S3_ENDPOINT_URL
    """
    endpoint_url    = endpoint_url    or os.getenv("S3_ENDPOINT_URL")       
    aws_access_key  = aws_access_key  or os.getenv("AWS_ACCESS_KEY_ID") 
    aws_secret_key  = aws_secret_key  or os.getenv("AWS_SECRET_ACCESS_KEY")
    region          = region          or os.getenv("AWS_REGION", "us-east-1")

    # Note: boto3 will automatically use credentials from environment variables or IAM roles if not explicitly passed, 
    # so we allow all of these to be optional and fallback to boto3's default credential resolution.
    
    session = boto3.session.Session() # Create a session to allow for more flexible credential handling (e.g. profiles, env vars, IAM roles).
    
    # Create the S3 client with the provided or default credentials and endpoint.
    client  = session.client(
        "s3",
        region_name          = region,
        endpoint_url         = endpoint_url,
        aws_access_key_id    = aws_access_key,
        aws_secret_access_key= aws_secret_key,
    )
    return client


# ── Core Upload Function ─────────────────────────────────────────────────────
def upload_resume(
    file_path    : str,
    candidate_id : str,
    bucket_name  : str,
    s3_client    = None,
    endpoint_url : str = None,
    aws_access_key: str = None,
    aws_secret_key: str = None,
    region       : str = "us-east-1",
) -> dict:
    """
    Validates and uploads a resume file to S3-compatible storage.

    Storage key: resumes/{candidate_id}/{uuid}.{ext}   (FR-101 §2)

    Parameters
    ----------
    file_path     : Local path to the PDF or DOCX file.
    candidate_id  : Unique identifier for the candidate (e.g. 'cand_001').
    bucket_name   : Target S3 bucket name.
    s3_client     : Optional pre-built boto3 S3 client. Created automatically if not passed.
    endpoint_url  : S3-compatible endpoint (MinIO, R2, Supabase). None = real AWS S3.
    aws_access_key: AWS / MinIO access key.
    aws_secret_key: AWS / MinIO secret key.
    region        : AWS region string.

    Returns
    -------
    dict with keys:
        success      (bool)
        storage_key  (str)  — the S3 object key
        file_url     (str)  — full S3 URL to the uploaded object
        file_name    (str)
        candidate_id (str)
        error        (str)  — populated on failure
    """
    result = {
        "success"      : False,
        "storage_key"  : "",
        "file_url"     : "",
        "file_name"    : os.path.basename(file_path),
        "candidate_id" : candidate_id,
        "error"        : "",
    }

    # ── 1. Validate file exists ──────────────────────────────────────────────
    if not os.path.exists(file_path):
        result["error"] = f"File not found: '{file_path}'"
        return result

    # ── 2. Validate extension (FR-101 §1) ────────────────────────────────────
    _, ext = os.path.splitext(file_path)
    if ext.lower() not in ALLOWED_EXTENSIONS:
        result["error"] = (
            f"Invalid file type '{ext}'. "
            f"Only {ALLOWED_EXTENSIONS} are accepted."
        )
        return result

    # ── 3. Validate file size ≤ 10 MB (FR-101 §1) ───────────────────────────
    file_size = os.path.getsize(file_path)
    if file_size > MAX_FILE_SIZE_BYTES:
        result["error"] = (
            f"File size {file_size / (1024*1024):.2f} MB exceeds "
            f"the {MAX_FILE_SIZE_MB} MB limit."
        )
        return result

    # ── 4. Validate candidate_id ─────────────────────────────────────────────
    if not candidate_id or not str(candidate_id).strip():
        result["error"] = "candidate_id must not be empty."
        return result

    # ── 5. Build unique storage key (FR-101 §2) ──────────────────────────────
    #       Format: resumes/{candidate_id}/{uuid}.{ext}
    file_uuid   = uuid.uuid4()
    storage_key = f"resumes/{candidate_id}/{file_uuid}{ext.lower()}"
    result["storage_key"] = storage_key

    # ── 6. Determine Content-Type ────────────────────────────────────────────
    content_type_map = {
        ".pdf" : "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    content_type = content_type_map[ext.lower()]

    # ── 7. Create S3 client if not provided ──────────────────────────────────
    if s3_client is None:
        try:
            s3_client = create_s3_client(
                endpoint_url   = endpoint_url,
                aws_access_key = aws_access_key,
                aws_secret_key = aws_secret_key,
                region         = region,
            )
        except Exception as exc:
            result["error"] = f"Failed to create S3 client: {exc}"
            return result

    # ── 8. Upload to S3 ──────────────────────────────────────────────────────
    try:
        with open(file_path, "rb") as file_data:
            s3_client.put_object(
                Bucket      = bucket_name,
                Key         = storage_key,
                Body        = file_data,
                ContentType = content_type,
            )
    except FileNotFoundError:
        result["error"] = f"Could not open file: '{file_path}'"
        return result
    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]
        result["error"] = f"S3 upload failed [{error_code}]: {exc}"
        return result
    except BotoCoreError as exc:
        result["error"] = f"S3 connection error: {exc}"
        return result
    except Exception as exc:
        result["error"] = f"Unexpected error during upload: {exc}"
        return result

    # ── 9. Build file URL ────────────────────────────────────────────────────
    if endpoint_url:
        # MinIO / R2 / Supabase style
        file_url = f"{endpoint_url.rstrip('/')}/{bucket_name}/{storage_key}"
    else:
        # AWS S3 style
        file_url = f"https://{bucket_name}.s3.amazonaws.com/{storage_key}"

    result["success"]  = True
    result["file_url"] = file_url
    return result


# ── Convenience: upload + return key for pipeline use ────────────────────────
def upload_and_get_key(
    file_path    : str,
    candidate_id : str,
    bucket_name  : str,
    **kwargs,
) -> str | None:
    """
    Thin wrapper — uploads the file and returns only the storage_key.
    Returns None on failure (and prints the error).

    Designed to be called inline from the extraction pipeline:

        key = upload_and_get_key(file_path, candidate_id, bucket_name)
        if key:
            # proceed to store parsed content
    """
    result = upload_resume(file_path, candidate_id, bucket_name, **kwargs)
    if result["success"]:
        return result["storage_key"]
    else:
        print(f"[UPLOAD ERROR] {result['error']}")
        return None


# ── Entry point (manual test) ────────────────────────────────────────────────
if __name__ == "__main__":
    # ── Configure your storage here ──────────────────────────────────────────
    #
    # For MinIO (local dev):
    #   endpoint_url   = "http://localhost:9000"
    #   aws_access_key = "minioadmin"
    #   aws_secret_key = "minioadmin"
    #
    # For AWS S3:
    #   endpoint_url   = None   (leave blank)
    #   credentials loaded from env vars or IAM role
    #
    # For Supabase Storage:
    #   endpoint_url   = "https://<project>.supabase.co/storage/v1/s3"
    #   aws_access_key = "<supabase-access-key>"
    #   aws_secret_key = "<supabase-secret-key>"
    # ─────────────────────────────────────────────────────────────────────────

    TEST_FILE      = "PDF/Person1-CV-251.pdf"   # ← your test file
    CANDIDATE_ID   = "cand_001"
    BUCKET_NAME    = "resume-text-extractor"              # ← your bucket name
    ENDPOINT_URL   = "http://localhost:9000"              # ← change or set to None for AWS
    ACCESS_KEY     = "minioadmin"                         # ← your access key
    SECRET_KEY     = "minioadmin"                         # ← your secret key

    print(f"\n{'═'*65}")
    print(f"  FR-101 — Resume Upload to S3-Compatible Storage")
    print(f"{'═'*65}")

    result = upload_resume(
        file_path     = TEST_FILE,
        candidate_id  = CANDIDATE_ID,
        bucket_name   = BUCKET_NAME,
        endpoint_url  = ENDPOINT_URL,
        aws_access_key= ACCESS_KEY,
        aws_secret_key= SECRET_KEY,
    )

    if result["success"]:
        print(f"  Status      :  Upload successful")
        print(f"  File        : {result['file_name']}")
        print(f"  Candidate   : {result['candidate_id']}")
        print(f"  Storage Key : {result['storage_key']}")
        print(f"  File URL    : {result['file_url']}")
    else:
        print(f"  Status      :  Upload failed")
        print(f"  Reason      : {result['error']}")

    print(f"{'═'*65}\n")
