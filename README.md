
# 📄 Resume Ingest Pipeline

> **FR-101 compliant resume validation, upload, and text extraction system**  
> Built for scalable resume processing using **PDF + DOCX parsing** and **S3-compatible storage**

---

## 🚀 Overview

The **Resume Ingest Pipeline** is a modular Python system that:

- Validates resume files (type + size)
- Uploads them to S3-compatible storage
- Extracts structured text while preserving order

Designed for **HR systems, ATS platforms, and AI pipelines**.

---

## ✨ Features

- 📁 **File Validation**
  - Supports `.pdf` and `.docx`
  - Max size: **10 MB**

- ☁️ **Cloud Upload**
  - Works with:
    - AWS S3
    - MinIO
    - Supabase Storage
    - Cloudflare R2

- 🧠 **Smart Text Extraction**
  - PDF → PyMuPDF
  - DOCX → python-docx
  - Preserves:
    - Section order
    - Tables
    - Textboxes

- 🔄 **End-to-End Pipeline**
  - One function: `validate → upload → extract`

- 📊 **Batch Processing**
  - Auto-process folders
  - Accuracy testing ready

---

## 📂 Project Structure

```

resume-ingest-pipeline/
│
├── AI_101_PDF_Extractor.py
├── AI_102_DOCX_Extractor.py
├── AI_103_S3_Uploader.py
├── FR101_Pipeline.py
│
├── PDF/              # Sample PDFs
├── Docx/             # Sample DOCX files
│
├── requirements.txt
└── README.md

````

---

## ⚙️ Installation

```bash
git clone https://github.com/yourusername/resume-ingest-pipeline.git
cd resume-ingest-pipeline

pip install -r requirements.txt
````

---

## 🔧 Configuration

### 🟡 Option 1 — MinIO (Local Dev)

```bash
docker run -p 9000:9000 -p 9001:9001 \
minio/minio server /data --console-address ":9001"
```

```python
ENDPOINT_URL = "http://localhost:9000"
ACCESS_KEY = "minioadmin"
SECRET_KEY = "minioadmin"
```

---

### 🔵 Option 2 — AWS S3

```bash
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export AWS_REGION=us-east-1
```

---

### 🟢 Option 3 — Supabase / R2

Use S3-compatible credentials from your dashboard.

---

## ▶️ Usage

### 🔹 Process One Resume

```python
from FR101_Pipeline import process_resume, print_result

result = process_resume(
    file_path="PDF/sample.pdf",
    candidate_id="cand_001",
    bucket_name="resume-text-extractor",
    endpoint_url="http://localhost:9000",
    aws_access_key="minioadmin",
    aws_secret_key="minioadmin"
)

print_result(result)
```

---

### 🔹 Batch Processing

```bash
python FR101_Pipeline.py
```

✔ Automatically scans:

* `PDF/`
* `Docx/`

---

### 🔹 Use Individual Modules

**PDF Extraction**

```python
from AI_101_PDF_Extractor import extract_text_from_pdf
```

**DOCX Extraction**

```python
from AI_102_DOCX_Extractor import extract_text_from_docx
```

**Upload Only**

```python
from AI_103_S3_Uploader import upload_resume
```

---

## 📤 Output Format

```json
{
  "success": true,
  "step_failed": "",
  "file_name": "resume.pdf",
  "candidate_id": "cand_001",
  "storage_key": "resumes/cand_001/uuid.pdf",
  "file_url": "...",
  "word_count": 320,
  "extracted_text": "...",
  "error": ""
}
```

---

## 📏 Compliance (FR-101)

| Requirement          | Status |
| -------------------- | ------ |
| File validation      | ✅      |
| S3 storage format    | ✅      |
| Text extraction      | ✅      |
| Section preservation | ✅      |

---

## 🧪 Testing

```bash
python FR101_Pipeline.py
```

✔ Expected accuracy: **90%+ (text-based resumes)**

---

## ⚠️ Troubleshooting

| Problem                | Fix                    |
| ---------------------- | ---------------------- |
| `No module named fitz` | `pip install PyMuPDF`  |
| Upload fails           | Create bucket first    |
| Encoding issues        | UTF-8 already enforced |
| Image-only PDFs        | Use OCR (Tesseract)    |

---

## 📌 Future Improvements

* OCR support for scanned PDFs
* Resume section tagging (AI)
* JSON structured output
* API wrapper (FastAPI)

---

## 📜 License

MIT License — free for personal & commercial use

---

## 👨‍💻 Author

**Anuka**
Built for **FR-101 Resume Processing System**
