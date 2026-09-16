"""
translator.py
--------------
Adds Malayalam -> English translation support to the TruthChain
manifesto pipeline.

SETUP (run these once):
    pip install deep-translator pdfplumber pypdf pdf2image pytesseract

AUTHENTICATION:
    None needed - uses deep-translator's free Google Translate backend.

USAGE (from the TruthChain folder, alongside main.py):
    python translator.py LDF_2021.pdf
"""

import argparse
import sys
import time
from pathlib import Path

from manifesto_manager import ManifestoManager

# --- Text extraction -------------------------------------------------

def extract_text_direct(pdf_path):
    try:
        import pdfplumber
    except ImportError:
        return ""
    text_chunks = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            text_chunks.append(page_text)
    return "\n".join(text_chunks).strip()


def extract_text_ocr(pdf_path, lang="mal"):
    try:
        from pdf2image import convert_from_path
        import pytesseract
    except ImportError as exc:
        raise RuntimeError(
            "OCR fallback requires pdf2image and pytesseract. "
            "Install with: pip install pdf2image pytesseract"
        ) from exc
    pages = convert_from_path(str(pdf_path))
    text_chunks = []
    for page_image in pages:
        page_text = pytesseract.image_to_string(page_image, lang=lang)
        text_chunks.append(page_text)
    return "\n".join(text_chunks).strip()


def extract_manifesto_text(pdf_path, min_chars_per_page=300):
    try:
        import pdfplumber
        with pdfplumber.open(str(pdf_path)) as pdf:
            page_count = len(pdf.pages)
    except Exception:
        page_count = 1

    direct_text = extract_text_direct(pdf_path)
    expected_min = min_chars_per_page * max(page_count, 1)
    looks_like_repeated_boilerplate = _is_mostly_repeated_lines(direct_text)

    if len(direct_text) >= expected_min and not looks_like_repeated_boilerplate:
        print(f"Extracted text directly ({len(direct_text)} characters, {page_count} pages).")
        return direct_text, "direct"

    print(
        f"Direct extraction looks incomplete ({len(direct_text)} characters "
        f"across {page_count} pages, expected at least {expected_min}) - "
        "trying OCR instead..."
    )
    ocr_text = extract_text_ocr(pdf_path)
    print(f"Extracted text via OCR ({len(ocr_text)} characters).")
    return ocr_text, "ocr"


def _is_mostly_repeated_lines(text, repeat_threshold=0.5):
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if not lines:
        return True
    unique_lines = set(lines)
    repetition_ratio = 1 - (len(unique_lines) / len(lines))
    return repetition_ratio >= repeat_threshold


# --- Translation -------------------------------------------------------

def translate_text(text, target_language="en", source_language="ml"):
    if not text.strip():
        raise ValueError("No text to translate.")

    try:
        from deep_translator import GoogleTranslator
    except ImportError as exc:
        raise RuntimeError(
            "Translation requires deep-translator. "
            "Install with: pip install deep-translator"
        ) from exc

    translator = GoogleTranslator(source=source_language, target=target_language)

    max_chunk = 1200
    chunks = _chunk_text(text, max_chunk)

    translated_chunks = []
    for index, chunk in enumerate(chunks, start=1):
        print(f"Translating chunk {index}/{len(chunks)}...")
        translated_chunks.append(_translate_with_retry(translator, chunk))

    return "\n".join(translated_chunks)


def _translate_with_retry(translator, chunk, max_attempts=5, base_delay=3):
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            return translator.translate(chunk)
        except Exception as exc:
            last_error = exc
            if attempt < max_attempts:
                delay = base_delay * attempt
                print(
                    f"  Network hiccup on attempt {attempt}/{max_attempts} "
                    f"({exc.__class__.__name__}). Retrying in {delay}s..."
                )
                time.sleep(delay)
    raise RuntimeError(
        f"Translation failed after {max_attempts} attempts due to repeated "
        f"network errors. Last error: {last_error}"
    )


def _chunk_text(text, max_chunk):
    if len(text) <= max_chunk:
        return [text]
    chunks = []
    current = []
    current_len = 0
    for line in text.split("\n"):
        line_len = len(line) + 1
        if current_len + line_len > max_chunk and current:
            chunks.append("\n".join(current))
            current = []
            current_len = 0
        current.append(line)
        current_len += line_len
    if current:
        chunks.append("\n".join(current))
    return chunks


# --- Orchestration -------------------------------------------------------

def translate_manifesto(filename, base_dir=None):
    manager = ManifestoManager(base_dir)
    pdf_path = manager._find_manifesto_path(filename)
    if pdf_path is None:
        raise FileNotFoundError(
            f"Could not find {filename} under data/. Upload it first with "
            f"'python main.py upload <path>'."
        )

    print(f"Found manifesto at: {pdf_path}")
    malayalam_text, method = extract_manifesto_text(pdf_path)
    if not malayalam_text:
        raise RuntimeError(
            "Could not extract any text from this PDF, even with OCR. "
            "The file may be low quality or empty."
        )

    english_text = translate_text(malayalam_text)

    output_path = pdf_path.with_name(pdf_path.stem + "_EN.txt")
    output_path.write_text(english_text, encoding="utf-8")
    print(f"Saved English translation to: {output_path}")

    metadata_records = manager._load_metadata()
    if filename in metadata_records:
        metadata_records[filename]["translated"] = True
        metadata_records[filename]["translation_path"] = str(output_path)
        metadata_records[filename]["extraction_method"] = method
        manager._save_metadata(metadata_records)
        print("metadata.json updated.")
    else:
        print(
            "Note: no metadata entry found for this file, so metadata.json "
            "was not updated. (Translation file was still saved.)"
        )

    return output_path


def build_parser():
    parser = argparse.ArgumentParser(
        description="Translate a TruthChain manifesto PDF from Malayalam to English."
    )
    parser.add_argument("filename", help="Manifesto filename, e.g. LDF_2021.pdf")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        translate_manifesto(args.filename)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()