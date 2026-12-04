"""
Week 1 demo - run this to show every Week 1 task working.

    python demo_week1.py

Put it in the same folder as file_processing.py. It makes its own test files
in a temporary folder, so you don't need any sample files.
"""
import tempfile
import zipfile
from pathlib import Path

from file_processing import (
    ValidationError, validate_file, safe_extract_zip,
    check_python_structure, build_manifest, parse_github_url,
)


def show(title, fn):
    try:
        result = fn()
        print(f"  PASS     {title}\n           -> {result}")
    except ValidationError as e:
        print(f"  REJECTED {title}\n           -> {e}")


tmp = Path(tempfile.mkdtemp())

# ---- sample files ----
good_zip = tmp / "project.zip"
with zipfile.ZipFile(good_zip, "w") as z:
    z.writestr("project/main.py", "print('hello hackjudge')")
    z.writestr("project/requirements.txt", "")

evil_zip = tmp / "evil.zip"
with zipfile.ZipFile(evil_zip, "w") as z:
    z.writestr("../../hack.py", "x")

bomb_zip = tmp / "bomb.zip"
with zipfile.ZipFile(bomb_zip, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("big.txt", "0" * 20_000_000)

broken_zip = tmp / "broken.zip"
broken_zip.write_bytes(good_zip.read_bytes()[:60])

empty = tmp / "empty.pdf"
empty.write_bytes(b"")

fake_pdf = tmp / "fake.pdf"
fake_pdf.write_bytes(b"this is just text")

real_pdf = tmp / "slides.pdf"
real_pdf.write_bytes(b"%PDF-1.4\n%fake but valid header\n")

renamed = tmp / "photo.zip"
renamed.write_bytes(b"%PDF-1.4 actually a pdf")

exe = tmp / "virus.exe"
exe.write_bytes(b"MZ....")

print("\n=== 1 & 2. FILE FORMAT AND SIZE VALIDATION ===")
show("valid ZIP upload", lambda: validate_file(good_zip, "source"))
show("valid PDF presentation", lambda: validate_file(real_pdf, "presentation").kind)
show(".exe file", lambda: validate_file(exe, "source"))
show("PDF renamed to .zip", lambda: validate_file(renamed, "source"))
show("text file named .pdf", lambda: validate_file(fake_pdf, "presentation"))
show("PDF uploaded as source code", lambda: validate_file(real_pdf, "source"))

print("\n=== 3. SAFE ZIP EXTRACTION ===")
out = safe_extract_zip(good_zip, tmp / "extracted")
show("extract good ZIP", lambda: sorted(p.name for p in out.rglob("*") if p.is_file()))
show("ZIP with ../ path (zip-slip attack)", lambda: safe_extract_zip(evil_zip, tmp / "x1"))
show("ZIP bomb (20 MB of zeros)", lambda: safe_extract_zip(bomb_zip, tmp / "x2"))
show("project structure", lambda: check_python_structure(out))
show("file manifest", lambda: build_manifest(out))

print("\n=== 4. INVALID AND CORRUPTED FILES ===")
show("empty file", lambda: validate_file(empty, "presentation"))
show("half-downloaded ZIP", lambda: validate_file(broken_zip, "source"))

print("\n=== 5. GITHUB URL VALIDATION ===")
for url in [
    "https://github.com/psf/requests",
    "https://github.com/psf/requests.git",
    "http://github.com/psf/requests",
    "https://github.com/psf/requests/tree/main",
    "https://gitlab.com/someone/repo",
    "not a link",
]:
    show(url, lambda u=url: parse_github_url(u))

print("\nAll Week 1 checks ran.\n")
