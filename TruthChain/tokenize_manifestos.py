import argparse
from pathlib import Path


DEFAULT_FILES = [
    Path(__file__).resolve().parent / "data" / "LDF" / "2021" / "LDF_2021_EN.txt",
    Path(__file__).resolve().parent / "data" / "UDF" / "2026" / "UDF_2026_EN.txt",
]


def main():
    parser = argparse.ArgumentParser(
        description="Tokenize English manifesto text with the BERT WordPiece tokenizer."
    )
    parser.add_argument(
        "files",
        nargs="*",
        type=Path,
        help="Text files to tokenize (defaults to the LDF 2021 and UDF 2026 files).",
    )
    parser.add_argument(
        "--model",
        default="bert-base-uncased",
        help="Hugging Face BERT tokenizer name or local tokenizer path.",
    )
    parser.add_argument(
        "--local-files-only",
        action="store_true",
        help="Load the tokenizer from the local Hugging Face cache without network access.",
    )
    args = parser.parse_args()
    files = args.files or DEFAULT_FILES

    try:
        from transformers import BertTokenizer
    except ImportError as exc:
        raise SystemExit(
            "The transformers package is required. Install it with: "
            "py -m pip install transformers==4.30.2"
        ) from exc

    tokenizer = BertTokenizer.from_pretrained(
        args.model,
        local_files_only=args.local_files_only,
    )

    for file_path in files:
        if not file_path.is_file():
            parser.error("Input file does not exist: {}".format(file_path))

        text = file_path.read_text(encoding="utf-8")
        tokens = tokenizer.tokenize(text)
        token_ids = tokenizer.convert_tokens_to_ids(tokens)

        tokens_path = file_path.with_name(file_path.stem + "_bert_tokens.txt")
        ids_path = file_path.with_name(file_path.stem + "_bert_token_ids.txt")
        tokens_path.write_text("\n".join(tokens) + "\n", encoding="utf-8")
        ids_path.write_text("\n".join(str(token_id) for token_id in token_ids) + "\n", encoding="utf-8")

        print("{}: {} tokens".format(file_path.name, len(tokens)))
        print("  Tokens: {}".format(tokens_path))
        print("  IDs:    {}".format(ids_path))


if __name__ == "__main__":
    main()