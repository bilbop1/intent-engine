"""Check every distributable path and text body, then the actual archive."""
from functools import lru_cache
import hashlib
import ipaddress
from io import BytesIO
from pathlib import Path
import re
import sys
import stat
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "dist/intent-engine-kit.zip"
EXCLUDE = {".git", "dist", ".pytest_cache", "__pycache__"}
# A private release reviewer can add literal terms through standard input.
TERMS = ()
PATTERNS = [
    r"/(?:users|home|root|volumes)/[^\s/]+|\\\\[a-z0-9._-]+\\[a-z0-9$._-]+",
    r"\b(?:sk-|ghp_|github_pat_|AKIA|xox[bp]-|AIza|glpat-|[sp]k_live_|hf_|npm_)[a-z0-9_-]{8,}",
    r"\b(?:token|bearer|auth|cookie|credential)(?:\s*[:=]\s*|\s+bearer\s+)\S+|\bbearer\s+[a-z0-9._-]{8,}",
    r"\b[a-z]:[\\/]",
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
    r"(?<!\w)(?:\+?\d{1,3}[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}(?!\w)",
    r"\+\d(?:[ .()-]*\d){7,14}\b",
    r"\b\d{1,6}\s+(?:[\w.'-]+\s+){1,6}(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr|court|ct|blvd|boulevard|way|pl|place|circle|cir|highway|hwy|terrace|parkway|pkwy)\b",
    r"\b(?:0x[a-f0-9]{40}|bc1[a-z0-9]{25,90}|[13][a-km-z1-9]{25,34}|[a-km-z1-9]{32,44})\b",
    r"\b(?:ticket|case|issue|request)\s*(?:id)?\s*[:#=-]?\s*(?:[a-z]+-)?\d{3,}\b|\b[a-z]{2,10}-\d{4,}\b",
    r"\b[\w.-]+\.ts\.net\b|\b100\.(?:6[4-9]|[789]\d|1[01]\d|12[0-7])\.\d+\.\d+",
    r"\b(?:19[2]\.16[8]|10\.\d+|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+",
    r"\$\s*\d",
    r"-{5}BEGIN .*PRIVATE KEY|(?:api[_-]?key|password|secret)\s*[:=]\s*\S+",
]
RULES = [re.compile(p, re.I) for p in PATTERNS]


@lru_cache(maxsize=256)
def normalize(text):
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def violation(data):
    value = normalize(data.decode("utf-8"))
    for match in re.findall(r"(?<![\w:])(?:\d{1,3}(?:\.\d{1,3}){3}|[a-f0-9:]*:[a-f0-9:]*:[a-f0-9:]+)(?!\w)", value):
        try:
            if not ipaddress.ip_address(match).is_loopback:
                return True
        except ValueError:
            pass
    if "\x00" in value or any(rule.search(value) for rule in RULES):
        return True
    value = re.sub(r"\s+", " ", value)
    return any(term in value for term in TERMS)


def verify_manifest(files):
    key = "scripts/manifest.txt"
    rows = files[key].decode("utf-8").splitlines()
    expected = [hashlib.sha256(files[name]).hexdigest() + "  " + name
                for name in sorted(files) if name != key]
    if rows != expected or files[key] != ("\n".join(expected) + "\n").encode():
        raise ValueError("Release manifest mismatch")


def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def release_files(folder):
    for path in folder.iterdir():
        name = path.name.casefold()
        if name in EXCLUDE or name.endswith(".pyc"):
            continue
        if name.startswith(".env") or name == ".studio":
            raise ValueError("Private material in release folder")
        if linked(path):
            raise ValueError("Linked entry")
        if path.is_dir():
            yield from release_files(path)
        else:
            yield path


def inventory(root=ROOT):
    files = {}
    for path in release_files(root):
        rel = path.relative_to(root)
        if not path.is_file() or path.stat().st_size > 5_000_000:
            raise ValueError("Unexpected file")
        name = rel.as_posix()
        if violation(name.encode()):
            raise ValueError("Rejected filename")
        data = path.read_bytes()
        if violation(data):
            raise ValueError("Rejected content")
        files[name] = data
    if not files:
        raise ValueError("Empty source")
    return dict(sorted(files.items()))


def archive_bytes(files):
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as bundle:
        for name, body in files.items():
            entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, body)
    return output.getvalue()


def check_zip(files, path=ZIP):
    if linked(path.parent) or linked(path):
        raise ValueError("Linked archive")
    with zipfile.ZipFile(path) as bundle:
        if bundle.comment or bundle.namelist() != list(files):
            raise ValueError("Archive inventory mismatch")
        for entry in bundle.infolist():
            expected = files[entry.filename]
            if entry.extra or entry.comment or entry.file_size != len(expected):
                raise ValueError("Unexpected metadata")
            body = bundle.read(entry)
            if violation(entry.filename.encode()) or violation(body) or body != expected:
                raise ValueError("Archive entry mismatch")
    if path.read_bytes() != archive_bytes(files):
        raise ValueError("Noncanonical archive")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--terms-stdin"]:
            TERMS = tuple(normalize(t) for t in sys.stdin if t.strip())
            if not TERMS:
                raise ValueError("Empty private review list")
        elif sys.argv[1:]:
            raise ValueError("Unknown argument")
        files = inventory()
        verify_manifest(files)
        check_zip(files)
    except Exception as exc:
        print("PRIVACY_HITS: 1 or more, or incomplete scan", type(exc).__name__)
        sys.exit(1)
    print(f"Repository {len(files)} files, archive {len(files)} entries")
    print("PRIVACY_HITS: 0")
