"""Build from an explicit allowlist, checking content before publication to disk."""
import hashlib
from pathlib import Path
import tempfile
import sys

from privacy_scan import ZIP, inventory, check_zip, verify_manifest, archive_bytes, linked


def build():
    files = inventory()
    verify_manifest(files)
    if linked(ZIP.parent) or linked(ZIP):
        raise ValueError("Linked output")
    ZIP.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ZIP.parent) as folder:
        candidate = Path(folder) / "kit.zip"
        candidate.write_bytes(archive_bytes(files))
        check_zip(files, candidate)
        data = candidate.read_bytes()
        candidate.replace(ZIP)
    print(f"files={len(files)} bytes={len(data)} SHA-256={hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:
        sys.exit(f"Bundle failed ({type(exc).__name__}). Check the release manifest and output directory.")
