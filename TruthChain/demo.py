from pathlib import Path
from manifesto_manager import ManifestoManager

base_dir = Path(__file__).resolve().parent
manager = ManifestoManager(base_dir)

sample_pdf = base_dir / "sample_manifesto.pdf"
if not sample_pdf.exists():
    sample_pdf.write_bytes(b"%PDF-1.4\n%demo pdf\n")

metadata = manager.upload_manifesto(sample_pdf, "LDF_2021.pdf")
print("Uploaded:", metadata)
print("All manifestos:")
manager.display_manifestos()
print("Search result:")
print(manager.search_manifesto(query="LDF"))
print("Delete result:")
print(manager.delete_manifesto("LDF_2021.pdf"))
