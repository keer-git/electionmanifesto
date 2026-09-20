import argparse
import sys
import time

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


def extract_text_ocr(pdf_path, lang="mal+eng"):
    try:
        from pdf2image import convert_from_path
        import pytesseract
    except ImportError as exc:
        raise RuntimeError(
            "OCR fallback requires pdf2image and pytesseract. "
            "Install with: py -m pip install pdf2image pytesseract"
        ) from exc

    pages = convert_from_path(str(pdf_path))

    text_chunks = []

    for page_image in pages:
        page_text = pytesseract.image_to_string(
            page_image,
            lang=lang
        )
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

    looks_like_repeated_boilerplate = _is_mostly_repeated_lines(
        direct_text
    )
    looks_like_garbled_font = not _has_enough_malayalam(direct_text)

    if (
        len(direct_text) >= expected_min
        and not looks_like_repeated_boilerplate
        and not looks_like_garbled_font
    ):
        print(
            f"Extracted text directly "
            f"({len(direct_text)} characters, {page_count} pages)."
        )

        return direct_text, "direct"

    reason = "incomplete"
    if looks_like_repeated_boilerplate:
        reason = "looks like repeated header/footer boilerplate"
    elif looks_like_garbled_font:
        reason = "doesn't look like real Malayalam text (likely a font-encoding issue)"

    print(
        f"Direct extraction {reason} "
        f"({len(direct_text)} characters across {page_count} pages) - "
        "trying OCR instead..."
    )

    ocr_text = extract_text_ocr(pdf_path)

    print(
        f"Extracted text via OCR ({len(ocr_text)} characters)."
    )

    return ocr_text, "ocr"


def _is_mostly_repeated_lines(text, repeat_threshold=0.5):

    lines = [
        line.strip()
        for line in text.split("\n")
        if line.strip()
    ]

    if not lines:
        return True

    unique_lines = set(lines)

    repetition_ratio = 1 - (
        len(unique_lines) / len(lines)
    )

    return repetition_ratio >= repeat_threshold


def _has_enough_malayalam(text, min_ratio=0.3):
    """Check that a meaningful share of extracted letters are actually
    Malayalam Unicode (U+0D00-U+0D7F), catching broken font-to-Unicode
    mappings that otherwise look like plausible amounts of text."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    malayalam_letters = [ch for ch in letters if "\u0D00" <= ch <= "\u0D7F"]
    return (len(malayalam_letters) / len(letters)) >= min_ratio


# Diacritic characters commonly used in IAST-style transliteration of
# Malayalam (Manglish) - e.g. "pariśīlanaṁ", "abhyastavidyarkku".
_MANGLISH_DIACRITICS = set("āīūṛṝḷḹṃṅñṭḍṇśṣḥĀĪŪṚṜḶḸṂṄÑṬḌṆŚṢḤ")


def _looks_like_manglish(text, min_hits=3):
    """Detect Malayalam written phonetically in Latin script with
    diacritic marks (Manglish/IAST transliteration), which is not real
    English and not real Malayalam Unicode either, so it slips past
    _has_enough_malayalam undetected."""
    hits = sum(1 for ch in text if ch in _MANGLISH_DIACRITICS)
    return hits >= min_hits


# --- Translation using Gemini ----------------------------------------


GEMINI_MODEL = "gemini-flash-lite-latest"  # 500 requests/day free tier,
                                            # vs only ~20/day for plain
                                            # Flash - needed for documents
                                            # this large (100+ pages)


def translate_text(
    text,
    target_language="en",
    source_language="ml"
):

    if not text.strip():
        raise ValueError("No text to translate.")

    try:
        from google import genai
    except ImportError as exc:
        raise RuntimeError(
            "Gemini SDK is not installed. "
            "Run: py -m pip install -U google-genai"
        ) from exc

    client = genai.Client()

    max_chunk = 8000

    chunks = _chunk_text(
        text,
        max_chunk
    )

    translated_chunks = []

    for index, chunk in enumerate(
        chunks,
        start=1
    ):

        print(
            f"Translating chunk "
            f"{index}/{len(chunks)} using Gemini..."
        )

        prompt = f"""
Translate the following Malayalam political manifesto text into English.

Instructions:
- Translate faithfully.
- Preserve the original meaning.
- Do not summarize.
- Do not add explanations.
- Do not add information that is not present.
- Preserve party names.
- Preserve person names.
- Preserve numbers.
- Preserve dates.
- Preserve headings.
- Preserve bullet points.
- Preserve the original order.
- CRITICAL: Output must be entirely in standard English words. Never
  write Malayalam words phonetically using Latin letters (e.g. do not
  write "gdaṅṅal", "abhyastavidyarāya", "tojil" etc.) - that is
  transliteration, not translation, and is not acceptable. Every
  Malayalam word or phrase must be converted into its actual English
  meaning, not spelled out in Roman letters.
- Output only the English translation.

Malayalam text:

{chunk}
"""

        translated_text = _translate_with_retry(
            client,
            prompt
        )

        needs_retry = (
            _has_enough_malayalam(translated_text, min_ratio=0.15)
            or _looks_like_manglish(translated_text)
        )

        if needs_retry:
            print(
                f"  Chunk {index} still looks untranslated or transliterated - retrying once more..."
            )
            firmer_prompt = prompt + (
                "\n\nIMPORTANT: Your previous output either still contained "
                "untranslated Malayalam script, or contained Malayalam words "
                "spelled out phonetically in Latin letters (transliteration/"
                "Manglish) instead of being properly translated. Redo this "
                "translation completely into plain, standard English. Do "
                "not transliterate. Do not leave any Malayalam script or "
                "romanized Malayalam in your output, except for proper "
                "nouns (names of people, places, or parties) that have no "
                "English equivalent."
            )
            retried_text = _translate_with_retry(client, firmer_prompt)
            if not (
                _has_enough_malayalam(retried_text, min_ratio=0.15)
                or _looks_like_manglish(retried_text)
            ):
                translated_text = retried_text

        translated_chunks.append(
            translated_text
        )

        if index < len(chunks):
            time.sleep(3)  # brief pacing between calls to respect per-minute limits

    return "\n".join(
        translated_chunks
    )


def _translate_with_retry(
    client,
    prompt,
    max_attempts=5,
    base_delay=5
):

    last_error = None

    for attempt in range(
        1,
        max_attempts + 1
    ):

        try:

            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt
            )

            if not response.text:
                raise RuntimeError(
                    "Gemini returned an empty response."
                )

            return response.text.strip()

        except Exception as exc:

            last_error = exc

            if attempt < max_attempts:

                delay = base_delay * attempt

                print(
                    f"Gemini API error on attempt "
                    f"{attempt}/{max_attempts}: "
                    f"{exc.__class__.__name__}: {exc}"
                )

                print(
                    f"Retrying in {delay} seconds..."
                )

                time.sleep(delay)

    raise RuntimeError(
        f"Gemini translation failed after "
        f"{max_attempts} attempts. "
        f"Last error: {last_error}"
    )


# --- Text chunking ----------------------------------------------------


def _chunk_text(text, max_chunk):

    if len(text) <= max_chunk:
        return [text]

    chunks = []

    current = []
    current_len = 0

    for line in text.split("\n"):

        line_len = len(line) + 1

        if (
            current_len + line_len > max_chunk
            and current
        ):

            chunks.append(
                "\n".join(current)
            )

            current = []
            current_len = 0

        current.append(line)
        current_len += line_len

    if current:
        chunks.append(
            "\n".join(current)
        )

    return chunks


# --- Orchestration ----------------------------------------------------


def translate_manifesto(
    filename,
    base_dir=None
):

    manager = ManifestoManager(base_dir)

    pdf_path = manager._find_manifesto_path(
        filename
    )

    if pdf_path is None:

        raise FileNotFoundError(
            f"Could not find {filename} under data/. "
            f"Upload it first with "
            f"'python main.py upload <path>'."
        )

    print(
        f"Found manifesto at: {pdf_path}"
    )

    malayalam_text, method = extract_manifesto_text(
        pdf_path
    )

    if not malayalam_text:

        raise RuntimeError(
            "Could not extract any text from this PDF, "
            "even with OCR."
        )

    english_text = translate_text(
        malayalam_text
    )

    output_path = pdf_path.with_name(
        pdf_path.stem + "_EN.txt"
    )

    output_path.write_text(
        english_text,
        encoding="utf-8"
    )

    print(
        f"Saved English translation to: "
        f"{output_path}"
    )

    metadata_records = manager._load_metadata()

    if filename in metadata_records:

        metadata_records[filename]["translated"] = True

        metadata_records[filename][
            "translation_path"
        ] = str(output_path)

        metadata_records[filename][
            "extraction_method"
        ] = method

        manager._save_metadata(
            metadata_records
        )

        print(
            "metadata.json updated."
        )

    else:

        print(
            "Note: no metadata entry found for this file. "
            "Translation file was still saved."
        )

    return output_path


# --- Command-line interface ------------------------------------------


def build_parser():

    parser = argparse.ArgumentParser(
        description=(
            "Translate a TruthChain manifesto PDF "
            "from Malayalam to English using Gemini."
        )
    )

    parser.add_argument(
        "filename",
        help="Manifesto filename, e.g. LDF_2021.pdf"
    )

    return parser


def main():

    parser = build_parser()

    args = parser.parse_args()

    try:

        translate_manifesto(
            args.filename
        )

    except Exception as exc:

        print(
            f"Error: {exc}",
            file=sys.stderr
        )

        sys.exit(1)


if __name__ == "__main__":
    main()