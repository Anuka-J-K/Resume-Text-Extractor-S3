"""
AI-102 — Resume Text Extraction: DOCX Parsing using python-docx
SRS Reference : FR-101
Task          : SE-47
Author        : Anuka
"""

import os
import sys
import docx
import docx.text.paragraph
import docx.table

# Force UTF-8 output — fixes UnicodeEncodeError on Windows (cp1252 terminal)
sys.stdout.reconfigure(encoding="utf-8")


# ── Constants ────────────────────────────────────────────────────────────────
MAX_FILE_SIZE_MB    = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSION   = ".docx"


# ── Core extraction function ─────────────────────────────────────────────────
def extract_text_from_docx(file_path: str) -> dict:
    """
    Extracts text from a .docx resume in preserved document order.

    Handles:
    - Standard paragraphs
    - Tables (cell-by-cell, row order)           → section ordering
    - Floating textboxes (DrawingML / OOXML wsp)
    - VML textboxes (legacy Word shapes)
    - SDT-wrapped content inside table cells

    Returns a result dict:
    {
        "success"   : bool,
        "file_name" : str,
        "word_count": int,
        "text"      : str,   # populated on success
        "error"     : str    # populated on failure
    }

    SRS Requirements covered:
    - FR-101 §1 : file type and size validation
    - AI-102    : extract from 10 DOCX files, preserve section ordering
    """
    result = {
        "success"   : False,
        "file_name" : os.path.basename(file_path),
        "word_count": 0,
        "text"      : "",
        "error"     : "",
    }

    # ── 1. Validate file exists ──────────────────────────────────────────────
    if not os.path.exists(file_path):
        result["error"] = f"File not found: '{file_path}'"
        return result

    # ── 2. Validate file extension (FR-101 §1) ───────────────────────────────
    _, ext = os.path.splitext(file_path)
    if ext.lower() != ALLOWED_EXTENSION:
        result["error"] = (
            f"Invalid file type '{ext}'. Only '{ALLOWED_EXTENSION}' is accepted."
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

    # ── 4. Parse document ────────────────────────────────────────────────────
    try:
        word_count, full_text = Text_Extract(file_path)
    except Exception as exc:
        result["error"] = f"Failed to parse DOCX: {exc}"
        return result

    if not full_text.strip():
        result["error"] = "No text content found in the document."
        return result

    result["success"]    = True
    result["text"]       = full_text
    result["word_count"] = word_count
    return result


# ── Internal extraction engine ───────────────────────────────────────────────
def Text_Extract(file_path: str) -> tuple[int, str]: # Returns (word_count, full_text)
    """
    Iterates the document body in strict document order to preserve
    section ordering (AI-102 acceptance criterion).

    Returns (word_count, full_text).
    """
    doc  = docx.Document(file_path)
    body = doc.element.body     # Get the root body element for direct XML traversal. 
                                # This allows us to capture all content in the exact order it appears in the document, including paragraphs, tables, and textboxes, without relying solely on the higher-level API which may not expose all content (e.g. SDT-wrapped text in tables).

    # Initialize tracking structures to preserve order and avoid duplicates. 
    # set() is used for O(1) lookups to efficiently track processed elements and seen text nodes, which is crucial for handling complex documents with nested structures and repeated references (e.g. the same textbox content appearing in multiple sections).
    
    lines         = []          # Collect text lines in order to preserve document flow and section ordering.
    processed_para = set()      # Track processed paragraphs to avoid duplicates from tables and textboxes.
    processed_box  = set()      # Track processed textboxes to avoid reprocessing the same content, which can occur if the same textbox is referenced in multiple places (e.g. floating shapes that appear in multiple sections).
    processed_tbl  = set()      # Track processed tables to ensure we only process each table once, which prevents duplicate extraction of table content that can occur if the same table is referenced multiple times in the document (e.g. via SDT or nested structures).
    seen_t         = set()      # Track seen <t> elements to prevent duplicate extraction of text nodes that can appear in multiple contexts (e.g. within paragraphs, textboxes, and tables). This ensures we only count each unique text node once, even if it is referenced in multiple places.

    # Define a helper function to process paragraphs, which may contain text and textboxes. 
    # This allows us to capture all content in the order it appears in the document, including nested structures.
    def process_paragraph(para_elem):

        # Avoid processing the same paragraph multiple times, which can happen with nested structures (e.g. paragraphs inside tables or textboxes). 
        # This ensures we only extract text from each unique paragraph once, preserving the integrity of the extracted content and preventing inflation of word counts due to duplicate processing.
        if para_elem in processed_para:
            return
        processed_para.add(para_elem)

        p = docx.text.paragraph.Paragraph(para_elem, doc) 

        if p.text.strip():
            # Phase A: normal paragraph — captures all runs including wsp-embedded
            lines.append(p.text.strip())
            for t in para_elem.xpath('.//*[local-name()="t"]'):
                seen_t.add(t)
        else:
            # Phase B: empty para.text — standalone textbox CV (raw XPath fallback)
            parts = []
            for t in para_elem.xpath(
                './/*[local-name()="t" and not(ancestor::*[local-name()="wsp"])]'
            ):
                if t not in seen_t and t.text:
                    seen_t.add(t)
                    parts.append(t.text)
            if parts:
                lines.append(" ".join(parts))

        # VML textbox scan (old-format floating shapes)
        for box in para_elem.xpath('.//*[local-name()="textbox"]'):
            if box not in processed_box:
                processed_box.add(box)
                parts = []
                for t in box.xpath('.//*[local-name()="t"]'):
                    if t not in seen_t and t.text:
                        seen_t.add(t)
                        parts.append(t.text)
                if parts:
                    lines.append(" ".join(parts))

    # ── Iterate body in document order (preserves section ordering) ──────────


    # We first process paragraphs to capture the main document flow and any textboxes contained within them, 
    # which ensures we maintain the correct ordering of sections as they appear in the document.
    # After processing paragraphs, we then process tables, which may contain additional paragraphs and textboxes. 
    # This two-pass approach allows us to capture all content while preserving the natural flow of the document,
    for child in body:
        tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag

        if tag == 'p':
            process_paragraph(child)

        elif tag == 'tbl':
            if child not in processed_tbl:
                processed_tbl.add(child)
                tbl     = docx.table.Table(child, doc)
                seen_tc = set()

                for row in tbl.rows:
                    for cell in row.cells:
                        if cell._tc not in seen_tc:
                            seen_tc.add(cell._tc)
                            # Cell paragraphs in order
                            for para_elem in cell._tc.xpath('.//*[local-name()="p"]'):
                                process_paragraph(para_elem)
                            # SDT-wrapped content not exposed via paragraphs
                            parts = []
                            for t in cell._tc.xpath('.//*[local-name()="t"]'):
                                if t not in seen_t and t.text:
                                    seen_t.add(t)
                                    parts.append(t.text)
                            if parts:
                                lines.append(" ".join(parts))

    full_text  = "\n".join(lines)
    word_count = len(full_text.split())
    return word_count, full_text


# ── Batch runner (tests against 10 sample files) ─────────────────────────────
def run_batch(docx_dir: str):
    """
    Runs extraction on all DOCX files found in `docx_dir`.
    Prints a summary with word counts and pass/fail status.
    """
    if not os.path.isdir(docx_dir):
        print(f"[ERROR] Directory not found: '{docx_dir}'")
        return

    docx_files = sorted(
        f for f in os.listdir(docx_dir) if f.lower().endswith(".docx")
    )

    if not docx_files:
        print(f"[ERROR] No DOCX files found in '{docx_dir}'")
        return

    print(f"\n{'═'*65}")
    print(f"  AI-102 — DOCX Text Extraction  |  Files found: {len(docx_files)}")
    print(f"{'═'*65}\n")

    passed = 0
    failed = 0

    for filename in docx_files:
        full_path = os.path.join(docx_dir, filename)
        result    = extract_text_from_docx(full_path)

        # ── Parse expected word count from filename (e.g. "Person1-CV-245.docx") ──
        expected_words = _parse_expected_word_count(filename)

        print(f"{'─'*65}")
        print(f"  File      : {result['file_name']}")

        if result["success"]:
            print(f"  Words     : {result['word_count']}")

            if expected_words > 0:
                accuracy = max(0.0, (1 - abs(expected_words - result["word_count"]) / expected_words) * 100)
                print(f"  Expected  : {expected_words}")
                print(f"  Accuracy  : {accuracy:.2f}%")

            print(f"  Status    :  Success")
            print(f"{'─'*65}")
            print("\n--- EXTRACTED TEXT (first 500 chars) ---\n")
            print(result["text"][:500])
            print("\n[... truncated — full text available via extract_text_from_docx() ...]")
            passed += 1
        else:
            print(f"  Status    :  Failed")
            print(f"  Reason    : {result['error']}")
            failed += 1

        print()

    # ── Summary ──────────────────────────────────────────────────────────────
    total        = passed + failed
    success_rate = (passed / total * 100) if total > 0 else 0

    print(f"{'═'*65}")
    print(f"  SUMMARY — Total: {total} | Passed: {passed} | Failed: {failed}")
    print(f"  Success Rate : {success_rate:.1f}%")
    print(f"{'═'*65}\n")


# ── Single-file runner ────────────────────────────────────────────────────────
def run_single(file_path: str):
    """Extracts and prints text from a single DOCX file."""
    result         = extract_text_from_docx(file_path)
    expected_words = _parse_expected_word_count(result["file_name"])

    print(f"\n{'═'*65}")
    print(f"  AI-102 — DOCX Text Extraction")
    print(f"{'═'*65}")
    print(f"  File      : {result['file_name']}")

    if result["success"]:
        print(f"  Words     : {result['word_count']}")

        if expected_words > 0:
            accuracy = max(0.0, (1 - abs(expected_words - result["word_count"]) / expected_words) * 100)
            print(f"  Expected  : {expected_words}")
            print(f"  Accuracy  : {accuracy:.2f}%")

        print(f"  Status    :  Success")
        print(f"{'─'*65}")
        print("\nEXTRACTED TEXT (preserved order):\n")
        print(result["text"])
    else:
        print(f"  Status    :  Failed")
        print(f"  Reason    : {result['error']}")

    print(f"\n{'═'*65}\n")


# ── Helper ────────────────────────────────────────────────────────────────────
def _parse_expected_word_count(filename: str) -> int:
    """
    Parses expected word count from filename convention.
    e.g. 'Person1-CV-245 (Table).docx' → 245
    Returns 0 if not found.
    """
    try:
        clean = (filename.replace(".docx", "")
                         .replace("(", " ").replace(")", " ").replace("-", " "))
        for part in clean.split():
            if part.isdigit():
                return int(part)
    except Exception:
        pass
    return 0


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # ── Option A: test a single file ─────────────────────────────────────────
    # run_single("Docx/Person9-CV-245 (Table).docx")

    # ── Option B: batch test against 10 sample DOCX files ────────────────────
    run_batch("Docx")   # ← point this at your sample folder
