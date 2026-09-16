import json
import os
import shutil
from datetime import datetime
from pathlib import Path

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


class ManifestoManager:
    """Manage manifesto PDFs and their metadata for TruthChain."""

    VALID_NAMES = {
        "LDF_2016.pdf",
        "LDF_2021.pdf",
        "LDF_2026.pdf",
        "LDF_2011.pdf",
        "UDF_2016.pdf",
        "UDF_2021.pdf",
        "UDF_2026.pdf",
        "UDF_2011.pdf",
        "BJP_2016.pdf",
        "BJP_2021.pdf",
        "BJP_2026.pdf",
        "BJP_2011.pdf",
    }

    def __init__(self, base_dir=None):
        self.base_dir = Path(base_dir or Path(__file__).resolve().parent)
        self.data_dir = self.base_dir / "data"
        self.metadata_dir = self.data_dir / "metadata"
        self.metadata_file = self.metadata_dir / "metadata.json"
        self.create_directory_structure()

    def create_directory_structure(self):
        """Create the required directories if they are missing."""
        directories = [
            self.data_dir / "LDF" / "2016",
            self.data_dir / "LDF" / "2021",
            self.data_dir / "LDF" / "2026",
            self.data_dir / "UDF" / "2016",
            self.data_dir / "UDF" / "2021",
            self.data_dir / "UDF" / "2026",
            self.metadata_dir,
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    def validate_pdf(self, file_path, filename=None):
        """Validate the uploaded file before moving it."""
        if filename is None:
            filename = Path(file_path).name

        if not filename.lower().endswith(".pdf"):
            raise ValueError("Invalid PDF: file must have a .pdf extension.")

        if not Path(file_path).exists():
            raise FileNotFoundError("File does not exist.")

        if Path(file_path).stat().st_size > 50 * 1024 * 1024:
            raise ValueError("File size must be less than 50 MB.")

        expected_name = filename
        if expected_name not in self.VALID_NAMES:
            raise ValueError(
                "Wrong filename: expected one of LDF_2016.pdf, LDF_2021.pdf, LDF_2026.pdf, UDF_2016.pdf, UDF_2021.pdf, UDF_2026.pdf"
            )

        destination = self._destination_path(filename)
        if destination.exists():
            raise FileExistsError("Duplicate file: manifesto already exists.")

        return destination

    def _destination_path(self, filename):
        """Return the destination path for a valid manifesto file."""
        party, year_string = filename[:-4].split("_")
        year = int(year_string)
        return self.data_dir / party / str(year) / filename

    def upload_manifesto(self, source_path, filename=None):
        """Upload a manifesto PDF and move it to the correct data folder."""
        source = Path(source_path)
        if filename is None:
            filename = source.name

        destination = self.validate_pdf(source, filename)

        shutil.move(str(source), str(destination))
        metadata = self.generate_metadata(destination)
        return metadata

    def generate_metadata(self, file_path):
        """Create metadata for a collected manifesto file."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError("Missing folder or file: manifesto not found.")

        party, year_string = file_path.stem.split("_")
        year = int(year_string)
        file_size_bytes = file_path.stat().st_size
        file_size_mb = round(file_size_bytes / (1024 * 1024), 2)
        upload_time = datetime.now().strftime("%Y-%m-%d %H:%M")

        metadata = {
            "party": party,
            "year": year,
            "filename": file_path.name,
            "upload_time": upload_time,
            "file_size": f"{file_size_mb} MB",
            "status": "Collected",
        }

        metadata_records = self._load_metadata()
        metadata_records[file_path.name] = metadata
        self._save_metadata(metadata_records)
        return metadata

    def _load_metadata(self):
        """Load all metadata from metadata.json."""
        if self.metadata_file.exists():
            with self.metadata_file.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        return {}

    def _save_metadata(self, metadata_records):
        """Save metadata records to metadata.json."""
        with self.metadata_file.open("w", encoding="utf-8") as handle:
            json.dump(metadata_records, handle, indent=2)

    def list_manifestos(self):
        """List all collected manifestos as a table-ready list."""
        metadata_records = self._load_metadata()
        rows = []
        for filename, metadata in sorted(metadata_records.items()):
            rows.append([metadata.get("party", "-"), metadata.get("year", "-"), metadata.get("filename", filename), metadata.get("status", "Collected")])
        return rows

    def display_manifestos(self):
        """Display all collected manifestos in a table."""
        rows = self.list_manifestos()
        if not rows:
            return []
        headers = ["Party", "Year", "File Name", "Status"]
        print(tabulate(rows, headers=headers, tablefmt="github"))
        return rows

    def search_manifesto(self, query=None, year=None):
        """Search manifestos by party or election year."""
        metadata_records = self._load_metadata()
        results = []
        for filename, metadata in metadata_records.items():
            party_match = False
            year_match = False
            if query is not None:
                party_match = str(metadata.get("party", "")).lower() == str(query).lower()
            if year is not None:
                year_match = str(metadata.get("year", "")) == str(year)
            if query is None and year is None:
                results.append(metadata)
            elif query is not None and year is None and party_match:
                results.append(metadata)
            elif year is not None and query is None and year_match:
                results.append(metadata)
            elif query is not None and year is not None and party_match and year_match:
                results.append(metadata)
        return results

    def delete_manifesto(self, filename):
        """Delete a manifesto and remove its metadata entry."""
        metadata_records = self._load_metadata()
        if filename not in metadata_records:
            raise KeyError(f"Manifesto metadata for {filename} not found.")

        target_path = self._find_manifesto_path(filename)
        if target_path is None:
            raise FileNotFoundError("Missing folder or file: manifesto file not found on disk.")

        if target_path.exists():
            target_path.unlink()

        metadata_records.pop(filename, None)
        self._save_metadata(metadata_records)
        return True

    def _find_manifesto_path(self, filename):
        """Locate a manifesto file in the known party/year folders."""
        for party in ["LDF", "UDF","BJP"]:
            for year in ["2016", "2021", "2026","2011"]:
                candidate = self.data_dir / party / year / filename
                if candidate.exists():
                    return candidate
        return None


if __name__ == "__main__":
    manager = ManifestoManager()
    print("TruthChain Manifesto Manager initialized.")
    print("Use the class methods to upload, list, search, and delete manifesto PDFs.")
