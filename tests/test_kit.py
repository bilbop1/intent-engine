import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import privacy_scan as scan

DOCS = "README START-HERE-FOR-YOUR-AGENT SKILL MANUAL STACK-AND-TOOLS SKILLS-CATALOG AGENT-INSTALL DM-HANDOFF-SCRIPTS".split()
SKILLS = """intent-capture-bootstrap blind-rival-gate iterative-forge anti-slop-voice
beauty-intent-ux video-editing-taste overnight-autonomy read-only-status-audit
blast-radius-full-stop compaction-proof-memory""".split()
TEMPLATES = """NOW.md MISSION-INTENT.md HUMAN-BLOCKERS.json KILLED-CONCEPTS.json
OWNED-TOOLING.md AGENTS.md COMPETITOR-DISSECTION.md voice-profile.example.json""".split()


def run(root, script, *args, ok=True):
    result = subprocess.run([sys.executable, "-B", "scripts/" + script + ".py", *args],
                            cwd=root, capture_output=True, text=True)
    assert (result.returncode == 0) == ok, result.stdout + result.stderr
    return result.stdout


@pytest.fixture(scope="session")
def bundle():
    run(ROOT, "build_bundle")
    data = scan.ZIP.read_bytes()
    run(ROOT, "build_bundle")
    assert scan.ZIP.read_bytes() == data
    with ZipFile(scan.ZIP) as archive:
        assert archive.testzip() is None
    return scan.ZIP


def test_contents():
    for name in DOCS:
        assert (ROOT / (name + ".md")).stat().st_size > 500
    assert {p.name for p in (ROOT / "templates").iterdir()} == set(TEMPLATES)
    for name in TEMPLATES:
        file = ROOT / "templates" / name
        assert file.stat().st_size > 120
        if name.endswith(".json"):
            assert json.loads(file.read_text(encoding="utf-8"))["version"] == 1
    assert {p.name for p in (ROOT / "skills").iterdir()} == set(SKILLS)
    for name in SKILLS + ["intent-engine"]:
        folder = ROOT if name == "intent-engine" else ROOT / "skills" / name
        start, header, body = (folder / "SKILL.md").read_text(encoding="utf8").split("---", 2)
        fields = yaml.safe_load(header)
        assert not start and fields["name"] == name
        assert len(fields["description"]) > 15 and len(body.split()) > 65


def test_catalog_triggers():
    catalog = (ROOT / "SKILLS-CATALOG.md").read_text(encoding="utf-8")
    triggers = re.findall(r'"([^"]+)"', "\n".join(
        row.split("|")[2] for row in catalog.splitlines() if row.startswith("|")))
    descriptions = [yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])["description"]
                    for path in [ROOT / "SKILL.md", *ROOT.glob("skills/*/SKILL.md")]]
    assert len(triggers) >= 15
    assert not [t for t in triggers if not any(t in d for d in descriptions)]


def test_prose_and_links():
    for path in ROOT.rglob("*.md"):
        if set(path.relative_to(ROOT).parts) & scan.EXCLUDE:
            continue
        body = path.read_text(encoding="utf8")
        assert not re.search(r"[\u2013\u2014]", body), path
        for link in re.findall(r"\]\(([^)]+)\)", body):
            if "://" not in link:
                target = (path.parent / link.split("#")[0]).resolve()
                assert target.is_relative_to(ROOT) and target.exists(), link


def test_scan(bundle):
    assert "PRIVACY_HITS: 0" in run(ROOT, "privacy_scan")
    files = scan.inventory()
    files["README.md"] += b"changed"
    with pytest.raises(ValueError):
        scan.verify_manifest(files)
    assert scan.violation(b"19" + b"2.16" + b"8.1.1")
    for sample in ("person" + "@example.org", "D" + ":/home", "123" + " Main Street",
                   "555" + "-010-1234", "0x" + "a" * 40, "ticket " + "123456"):
        assert scan.violation(sample.encode())
    with pytest.raises(UnicodeError):
        scan.violation(bytes([255]))


def test_private_entries(tmp_path):
    (tmp_path / "safe").write_bytes(b"ok")
    for name in (".env.test", ".studio"):
        entry = tmp_path / name
        entry.mkdir()
        with pytest.raises(ValueError, match="Private material"):
            scan.inventory(tmp_path)
        entry.rmdir()
    assert scan.normalize("a\u200bb\ufeffC") == "abc"
    assert scan.violation(b"glp" + b"at-" + b"z" * 15)


def test_reparse_point():
    from types import SimpleNamespace
    entry = SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=0, st_file_attributes=1024))
    assert scan.linked(entry)


def test_mismatch(tmp_path):
    archive = tmp_path / "other.zip"
    with ZipFile(archive, "w") as output:
        output.writestr("note", "extra")
    with pytest.raises(ValueError):
        scan.check_zip({"note": b"clean"}, archive)
    files = {"note": b"clean"}
    archive.write_bytes(scan.archive_bytes(files) + b"unreviewed")
    with pytest.raises(ValueError):
        scan.check_zip(files, archive)


def test_private_review(bundle):
    for terms in ("", "rEeLs\n", "private    workspace\n"):
        result = subprocess.run(
            [sys.executable, "-B", "scripts/privacy_scan.py", "--terms-stdin"],
            cwd=ROOT, input=terms, capture_output=True, text=True)
        assert result.returncode == 1
        assert "PRIVACY_HITS: 0" not in result.stdout
        assert "rEeLs" not in result.stdout


def test_install_from_zip(bundle, tmp_path):
    kit = tmp_path / "kit with spaces"
    studio = tmp_path / "private studio"
    with ZipFile(bundle) as archive:
        archive.extractall(kit)
    run(kit, "bootstrap", studio)
    for name in TEMPLATES:
        dest = studio / name.replace("voice-profile.example", "voice_profile")
        assert dest.read_bytes() == (kit / "templates" / name).read_bytes()
    for name in SKILLS:
        rel = Path("skills") / name / "SKILL.md"
        assert (studio / ".agents" / rel).read_bytes() == (kit / rel).read_bytes()
    assert "OPEN" in (studio / "competitors/REFERENCE-PACK.md").read_text(encoding="utf-8")
    for folder in ("sources", "sessions", "review"):
        assert (studio / folder).is_dir()
    for name in ("brief", "cuts", "evidence"):
        assert (studio / "sessions/001" / (name + ".md")).stat().st_size > 24
    for guide in ("MANUAL.md", "STACK-AND-TOOLS.md"):
        assert (studio / guide).read_bytes() == (kit / guide).read_bytes().replace(
            b"(templates/COMPETITOR-DISSECTION.md)", b"(COMPETITOR-DISSECTION.md)")
    run(kit, "bootstrap", tmp_path / "Dropbox" / "copy", ok=False)
    note = studio / "NOW.md"
    note.write_text("keep this", encoding="utf-8")
    run(kit, "bootstrap", studio, ok=False)
    assert note.read_text(encoding="utf-8") == "keep this"
    run(kit, "bootstrap", kit / "nested", ok=False)
