import argparse
import sys
from pathlib import Path

from manifesto_manager import ManifestoManager

try:
    from tabulate import tabulate
except ImportError:  # pragma: no cover - fallback for minimal environments
    def tabulate(rows, headers=None, tablefmt="github"):
        if not rows:
            return ""
        display_rows = []
        if headers is not None:
            display_rows.append(headers)
        display_rows.extend(rows)
        widths = []
        for index in range(len(display_rows[0])):
            widths.append(max(len(str(row[index])) for row in display_rows))

        def format_row(row):
            return " | ".join(str(value).ljust(widths[index]) for index, value in enumerate(row))

        separator = "-+-".join("-" * width for width in widths)
        lines = [format_row(display_rows[0])]
        if headers is not None:
            lines.append(separator)
        for row in display_rows[1:]:
            lines.append(format_row(row))
        return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(description="TruthChain manifesto management")
    subparsers = parser.add_subparsers(dest="command", required=True)

    upload_parser = subparsers.add_parser("upload", help="Upload a manifesto PDF")
    upload_parser.add_argument("file_path", help="Path to the PDF file to upload")
    upload_parser.add_argument("--filename", help="Optional filename to use for validation")

    list_parser = subparsers.add_parser("list", help="List collected manifestos")

    search_parser = subparsers.add_parser("search", help="Search manifestos")
    search_parser.add_argument("--party", help="Search by party, e.g. LDF or UDF")
    search_parser.add_argument("--year", type=int, help="Search by election year")

    delete_parser = subparsers.add_parser("delete", help="Delete a manifesto")
    delete_parser.add_argument("filename", help="Manifesto filename to delete")

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    base_dir = Path(__file__).resolve().parent
    manager = ManifestoManager(base_dir)

    try:
        if args.command == "upload":
            metadata = manager.upload_manifesto(args.file_path, args.filename)
            print("Manifesto uploaded successfully.")
            print(metadata)
        elif args.command == "list":
            rows = manager.list_manifestos()
            if rows:
                print(tabulate(rows, headers=["Party", "Year", "File Name", "Status"], tablefmt="github"))
            else:
                print("No manifestos collected yet.")
        elif args.command == "search":
            results = manager.search_manifesto(query=args.party, year=args.year)
            if results:
                rows = [[item.get("party"), item.get("year"), item.get("filename"), item.get("status")] for item in results]
                print(tabulate(rows, headers=["Party", "Year", "File Name", "Status"], tablefmt="github"))
            else:
                print("No matching manifestos found.")
        elif args.command == "delete":
            manager.delete_manifesto(args.filename)
            print(f"Deleted {args.filename} and its metadata.")
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
