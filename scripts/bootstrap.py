"""Install only into a new private directory. Never merge into a live studio."""
from pathlib import Path
import argparse
import json
import shutil
import tempfile
from privacy_scan import inventory, verify_manifest

ROOT = Path(__file__).resolve().parents[1]


def install(target):
    verify_manifest(inventory())
    target = target.resolve()
    if any(part.casefold().startswith(("onedrive", "dropbox", "icloud", "google drive",
                                       "googledrive", "mobile documents", "cloudstorage",
                                       "nextcloud", "syncthing", "proton drive", "pcloud",
                                       "mega", "box drive", "box sync")) or part.casefold() == "box"
           for part in target.parts):
        raise ValueError("Use a private unsynced destination")
    if target.is_relative_to(ROOT) or any((p / ".git").exists() for p in target.parents):
        raise ValueError("Choose a private folder outside the kit and version control")
    templates = sorted((ROOT / "templates").iterdir())
    skills = sorted(ROOT.glob("skills/*/SKILL.md"))
    if len(templates) != 8 or len(skills) != 10:
        raise ValueError("Incomplete kit")
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if target.exists():
        raise FileExistsError
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / "studio"
        populate(staged, templates, skills)
        # Reserve the destination exclusively. Never replace another user's directory.
        target.mkdir(mode=0o700)
        moved = []
        try:
            for item in list(staged.iterdir()):
                item.rename(target / item.name)
                moved.append(item.name)
        except OSError:
            for name in reversed(moved):
                (target / name).rename(staged / name)
            target.rmdir()
            raise
    print("Installed 8 templates and 10 skills")


def populate(target, templates, skills):
    target.mkdir(mode=0o700)
    for name in ("sources", "sessions", "review", "competitors"):
        (target / name).mkdir()
    (target / "competitors/REFERENCE-PACK.md").write_text(
        "# OPEN\n\nAdd three to five complete records and name the strongest rival.\n",
        encoding="utf-8")
    for src in templates + skills:
        if src in skills:
            dest = target / ".agents" / src.relative_to(ROOT)
        else:
            dest = target / src.name.replace("voice-profile.example", "voice_profile")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        if dest.read_bytes() != src.read_bytes():
            raise OSError("Copy mismatch")
        if dest.suffix == ".json":
            json.loads(dest.read_text(encoding="utf-8"))
    for guide in ("MANUAL.md", "STACK-AND-TOOLS.md"):
        text = (ROOT / guide).read_text(encoding="utf-8")
        text = text.replace("(templates/COMPETITOR-DISSECTION.md)", "(COMPETITOR-DISSECTION.md)")
        (target / guide).write_bytes(text.encode())
        if (target / guide).read_bytes() != text.encode():
            raise OSError("Guide copy mismatch")
    session = target / "sessions/001"
    session.mkdir()
    for name, text in {
        "brief": "Audience, promise, rival, objection, cheapest test and limits",
        "cuts": "Source digest, in and out, change, reason and verdict",
        "evidence": "Inputs, rights, commands, coverage, hashes, ballots, gaps and next move",
    }.items():
        (session / (name + ".md")).write_text("# " + text + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    try:
        install(parser.parse_args().target)
    except FileExistsError:
        parser.exit(1, "Destination exists. Inspect it before resuming.\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Installation incomplete ({type(exc).__name__}). Check the kit and destination.\n")
