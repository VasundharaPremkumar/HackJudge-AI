"""
HackJudge AI - Module 1: File Processing, Validation and GitHub Intake
Owner: Vinamrata Chethankumar

Pure-stdlib starter: validation, safe ZIP extraction, GitHub URL validation,
and a file manifest. Wire these into the FastAPI upload endpoint in Week 2.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- limits
# Agree these numbers with the team at the 21 Nov review.
MAX_SIZE = {
    "zip": 50 * 1024 * 1024,    # 50 MB upload
    "pdf": 20 * 1024 * 1024,    # 20 MB
    "pptx": 30 * 1024 * 1024,   # 30 MB
    "ppt": 30 * 1024 * 1024,
}
MAX_UNCOMPRESSED_TOTAL = 200 * 1024 * 1024  # zip-bomb guard
MAX_FILES_IN_ZIP = 2000
MAX_COMPRESSION_RATIO = 100                 # per-entry, zip-bomb guard

ALLOWED_EXT = {".zip": "zip", ".pdf": "pdf", ".pptx": "pptx", ".ppt": "ppt"}
SKIP_DIRS = {"__MACOSX", ".git", "__pycache__", "node_modules", ".venv", "venv"}


class ValidationError(Exception):
    """Raised with a user-friendly message the frontend can show directly."""


@dataclass
class ValidationResult:
    kind: str
    size: int
    sha256: str


# ---------------------------------------------------------------- helpers
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sniff(path: Path) -> str | None:
    """Detect the real type from magic bytes - never trust the extension alone."""
    with open(path, "rb") as f:
        head = f.read(8)
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"):  # old OLE .ppt
        return "ppt"
    if head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06"):
        # .pptx is a ZIP too; tell them apart by contents
        try:
            with zipfile.ZipFile(path) as z:
                names = set(z.namelist())
            if "[Content_Types].xml" in names and any(n.startswith("ppt/") for n in names):
                return "pptx"
        except zipfile.BadZipFile:
            return None
        return "zip"
    return None


# ---------------------------------------------------------------- validation
def validate_file(path: str | Path, expected: str) -> ValidationResult:
    """
    expected: "source" (must be a ZIP) or "presentation" (PDF/PPT/PPTX).
    Checks extension, real type, size, emptiness and corruption.
    """
    path = Path(path)
    if not path.is_file():
        raise ValidationError("File not found.")

    ext = path.suffix.lower()
    if ext not in ALLOWED_EXT:
        raise ValidationError(f"Unsupported file type '{ext}'. Allowed: ZIP, PDF, PPT, PPTX.")

    size = path.stat().st_size
    if size == 0:
        raise ValidationError("File is empty.")

    real = _sniff(path)
    if real is None:
        raise ValidationError("File is corrupted or not a valid ZIP/PDF/PPT/PPTX.")
    if real != ALLOWED_EXT[ext]:
        raise ValidationError(f"File extension is '{ext}' but contents look like {real.upper()}.")

    if expected == "source" and real != "zip":
        raise ValidationError("Source code must be uploaded as a .zip file.")
    if expected == "presentation" and real not in {"pdf", "ppt", "pptx"}:
        raise ValidationError("Presentation must be a PDF, PPT or PPTX file.")

    if size > MAX_SIZE[real]:
        raise ValidationError(f"File too large ({size // (1024*1024)} MB). Limit is {MAX_SIZE[real] // (1024*1024)} MB.")

    if real in {"zip", "pptx"}:
        try:
            with zipfile.ZipFile(path) as z:
                bad = z.testzip()  # CRC check on every member
            if bad:
                raise ValidationError(f"ZIP is corrupted (bad entry: {bad}).")
        except zipfile.BadZipFile:
            raise ValidationError("ZIP is corrupted or incomplete.")

    return ValidationResult(kind=real, size=size, sha256=_sha256(path))


# ---------------------------------------------------------------- safe extraction
def safe_extract_zip(zip_path: str | Path, dest: str | Path) -> Path:
    """
    Extract defensively:
      - blocks zip-slip (../ or absolute paths)
      - skips symlinks
      - enforces file-count, total-size and compression-ratio limits (zip bombs)
      - rejects encrypted archives
    """
    zip_path, dest = Path(zip_path), Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as z:
        infos = z.infolist()
        if len(infos) > MAX_FILES_IN_ZIP:
            raise ValidationError(f"ZIP has too many files ({len(infos)}). Limit is {MAX_FILES_IN_ZIP}.")

        total = 0
        for info in infos:
            if info.flag_bits & 0x1:
                raise ValidationError("Password-protected ZIPs are not supported.")
            total += info.file_size
            if total > MAX_UNCOMPRESSED_TOTAL:
                raise ValidationError("ZIP expands to more than the allowed size.")
            if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
                raise ValidationError("ZIP looks like a compression bomb.")

        for info in infos:
            name = info.filename
            # skip junk folders
            if any(part in SKIP_DIRS for part in Path(name).parts):
                continue
            # skip symlinks (unix mode stored in high 16 bits)
            if stat.S_ISLNK(info.external_attr >> 16):
                continue
            target = (dest / name).resolve()
            if not str(target).startswith(str(dest) + os.sep) and target != dest:
                raise ValidationError(f"Unsafe path in ZIP: {name}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                out.write(src.read())

    return dest


# ---------------------------------------------------------------- source structure
@dataclass
class SourceCheck:
    is_python_project: bool
    entry_point: str | None
    has_requirements: bool
    warnings: list[str] = field(default_factory=list)


def check_python_structure(root: str | Path) -> SourceCheck:
    """Week 2 item: decide whether the sandbox can run this project."""
    root = Path(root)
    # if everything is inside one top-level folder, step into it
    entries = [p for p in root.iterdir() if p.name not in SKIP_DIRS]
    if len(entries) == 1 and entries[0].is_dir():
        root = entries[0]

    py_files = [p for p in root.rglob("*.py") if not any(s in p.parts for s in SKIP_DIRS)]
    warnings = []
    entry = None
    for candidate in ("main.py", "app.py", "run.py", "__main__.py"):
        if (root / candidate).exists():
            entry = candidate
            break
    if py_files and entry is None:
        warnings.append("No main.py/app.py found at project root; entry point must be specified.")
    if not py_files:
        warnings.append("No Python files found.")
    return SourceCheck(
        is_python_project=bool(py_files),
        entry_point=entry,
        has_requirements=(root / "requirements.txt").exists(),
        warnings=warnings,
    )


# ---------------------------------------------------------------- manifest
def build_manifest(root: str | Path) -> list[dict]:
    """List of {path, size, sha256} for every extracted file - store as JSON in Postgres."""
    root = Path(root)
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out.append({
                "path": str(p.relative_to(root)),
                "size": p.stat().st_size,
                "sha256": _sha256(p),
            })
    return out


# ---------------------------------------------------------------- GitHub
GITHUB_RE = re.compile(
    r"^https://(?:www\.)?github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/"
    r"(?P<repo>[A-Za-z0-9._-]{1,100}?)"
    r"(?:\.git)?/?$"
)


def parse_github_url(url: str) -> tuple[str, str]:
    """
    Accepts: https://github.com/owner/repo, .../repo/, .../repo.git
    Rejects: http://, other hosts, /tree/branch paths, gists, extra segments.
    Returns (owner, repo).
    """
    url = url.strip()
    m = GITHUB_RE.match(url)
    if not m:
        raise ValidationError(
            "Enter a GitHub repository link like https://github.com/owner/repo"
        )
    owner, repo = m.group("owner"), m.group("repo")
    if repo in {".", ".."}:
        raise ValidationError("Invalid repository name.")
    return owner, repo


import json
import urllib.error
import urllib.request

GITHUB_API = "https://api.github.com"
GITHUB_TIMEOUT = 30  # seconds


def _github_get(url: str, raw: bool = False):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "HackJudge-AI"}
    token = os.environ.get("GITHUB_TOKEN")  # optional, raises rate limit 60 -> 5000/hour
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=GITHUB_TIMEOUT) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValidationError("Repository not found or it is private. Only public repositories are allowed.")
        if e.code in (403, 429):
            raise ValidationError("GitHub rate limit reached. Please try again in a few minutes.")
        raise ValidationError(f"GitHub returned an error ({e.code}).")
    except (urllib.error.URLError, TimeoutError):
        raise ValidationError("Could not reach GitHub. Please try again.")
    return data if raw else json.loads(data)


def fetch_github_repo(url: str, dest_dir: str | Path) -> dict:
    """
    Downloads a public GitHub repo as source.zip into dest_dir.
    Returns {"owner", "repo", "branch", "commit_sha", "zip_path"}.
    The caller then runs validate_file(zip_path, "source") and safe_extract_zip().
    """
    owner, repo = parse_github_url(url)
    info = _github_get(f"{GITHUB_API}/repos/{owner}/{repo}")
    if info.get("private"):
        raise ValidationError("Repository is private. Only public repositories are allowed.")
    if info.get("size", 0) * 1024 > MAX_SIZE["zip"]:
        raise ValidationError("Repository is too large.")
    branch = info.get("default_branch", "main")

    try:
        commit = _github_get(f"{GITHUB_API}/repos/{owner}/{repo}/commits/{branch}")
        sha = commit["sha"]
    except ValidationError:
        raise ValidationError("Repository is empty (no commits).")

    data = _github_get(f"{GITHUB_API}/repos/{owner}/{repo}/zipball/{sha}", raw=True)
    if len(data) > MAX_SIZE["zip"]:
        raise ValidationError("Repository is too large.")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dest_dir / "source.zip"
    zip_path.write_bytes(data)
    return {"owner": owner, "repo": repo, "branch": branch, "commit_sha": sha, "zip_path": str(zip_path)}


# ---------------------------------------------------------------- ONE function for the backend
def process_submission(submission_dir: str | Path,
                       source_zip: str | Path | None = None,
                       github_url: str | None = None,
                       presentation: str | Path | None = None) -> dict:
    """
    The backend calls only this. Give it either source_zip OR github_url, plus an optional presentation.
    Raises ValidationError (send it back as HTTP 400) or returns a dict to save in PostgreSQL.
    """
    if bool(source_zip) == bool(github_url):
        raise ValidationError("Provide either a ZIP file or a GitHub link (exactly one).")

    submission_dir = Path(submission_dir)
    result: dict = {"source_type": "zip" if source_zip else "github", "github": None}

    if github_url:
        gh = fetch_github_repo(github_url, submission_dir)
        source_zip = gh["zip_path"]
        result["github"] = gh

    v = validate_file(source_zip, "source")
    result["source"] = {"size": v.size, "sha256": v.sha256}

    extracted = safe_extract_zip(source_zip, submission_dir / "extracted")
    check = check_python_structure(extracted)
    result["extracted_path"] = str(extracted)
    result["is_python_project"] = check.is_python_project
    result["entry_point"] = check.entry_point
    result["has_requirements"] = check.has_requirements
    result["warnings"] = check.warnings
    result["manifest"] = build_manifest(extracted)

    if presentation:
        p = validate_file(presentation, "presentation")
        result["presentation"] = {"kind": p.kind, "size": p.size, "sha256": p.sha256}
    else:
        result["presentation"] = None

    result["status"] = "validated"
    return result


# Retrieval plan used above:
#   1. GET https://api.github.com/repos/{owner}/{repo}
#        404 -> "Repo not found or private"; check  "private": false
#        check "size" (KB) against MAX_SIZE["zip"] before downloading
#        read "default_branch"
#   2. Download https://api.github.com/repos/{owner}/{repo}/zipball/{default_branch}
#        save to the submission folder as source.zip, with a timeout
#   3. Run the SAME path as uploads: validate_file(..., "source") -> safe_extract_zip
#   Store the commit SHA (GET /repos/{o}/{r}/commits/{branch}) so the evaluated code is pinned.
#   Unauthenticated API limit is 60 requests/hour - use a token in .env for the demo.
