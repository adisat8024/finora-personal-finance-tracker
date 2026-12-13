"""Create a Claude-friendly ZIP archive of this project."""
from __future__ import annotations

import os
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "wealthpulse-upload.zip"
EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", ".idea", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".venv", "venv", "env", "node_modules", "__pycache__",
    "coverage", "dist", "build", ".gradle", "backups",
}
EXCLUDED_SUFFIXES = {
    ".pyc", ".pyo", ".log", ".sqlite", ".sqlite3", ".db", ".dump",
    ".pem", ".key", ".p12", ".pfx", ".jks", ".keystore",
}


def exclude(path: Path) -> bool:
    if path.is_symlink() or path.resolve() == OUTPUT.resolve():
        return True
    relative = path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return True
    name = path.name.lower()
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    return path.suffix.lower() in EXCLUDED_SUFFIXES or name in {
        "id_rsa", "id_ed25519", "credentials.json"
    }


def create_zip() -> tuple[Path, int]:
    count = 0
    with tempfile.NamedTemporaryFile(
        prefix="wealthpulse-", suffix=".zip", dir=ROOT.parent, delete=False
    ) as temp:
        temp_path = Path(temp.name)
    try:
        with zipfile.ZipFile(
            temp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as archive:
            for current, directories, files in os.walk(ROOT, topdown=True, followlinks=False):
                current_path = Path(current)
                directories[:] = [
                    name for name in directories
                    if name not in EXCLUDED_DIRS and not (current_path / name).is_symlink()
                ]
                for name in files:
                    source = current_path / name
                    if exclude(source):
                        continue
                    relative = source.relative_to(ROOT)
                    # Store project files directly at the ZIP root; do not add
                    # an enclosing directory named after the project.
                    archive.write(source, relative.as_posix())
                    count += 1
        os.replace(temp_path, OUTPUT)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return OUTPUT, count


if __name__ == "__main__":
    archive_path, file_count = create_zip()
    print(f"Created: {archive_path}")
    print(f"Included files: {file_count}")
    print("Excluded local .env files, backups, Git history, dependencies, and build outputs.")
