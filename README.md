# IntentEngine

Give your coding agent a rough voice note and a few Reels you love. It will help you pick one idea, find the strongest moment in your footage and cut a private draft if it has the tools. You keep the footage and decide what goes out.

## The first minute

1. With a GitHub invite, accept it and use Code > Download ZIP, or open your private clone. With a zip from a friend, extract it first. Find the folder containing this page and SKILL.md.
2. Open that folder in Codex, Antigravity, Claude Code, Cursor, T3 Code or another agent that can read and write local files. Use a private local folder outside shared or synced storage. Check who can see your chat and attachments before adding anything personal.
3. Say "Read SKILL.md and start with me." If your app needs more direction, paste [the kickoff card](START-HERE-FOR-YOUR-AGENT.md). You can talk or type. Start with the thing you keep explaining to friends.

You should get one useful idea back before you fill in anything. The agent does the setup in a separate private workspace. It can work by hand from the files if Python is missing. A chat with no file tools can teach the method and draft a shot list. It can't install files or cut video on your computer.

## Where things live

- [The agent instructions](SKILL.md) run the first session. [The field manual](MANUAL.md) explains how to run the next hundred.
- [Tool notes](STACK-AND-TOOLS.md) cover capture through playback. [The catalog](SKILLS-CATALOG.md) maps the commands to [ten skills](skills/) and [starter files](templates/).
- [Messages for friends](DM-HANDOFF-SCRIPTS.md) go with the folder. Send the clean kit only.
- [Scripts](scripts/) handle setup and packaging. [Tests](tests/test_kit.py) check the handoff.
- [Installation checks](AGENT-INSTALL.md) tell your agent how to prove setup works.

The manual shows how optional proof-loop coordination, a 60 FPS practice camera, a solo teleprompter, phone sync, hardware or voice controls, a visual /edit desk and a 3D project office can share one take and its review notes. Those companion apps are separate. You can start with a phone and a folder.

## Rebuild a clean copy

For the maintainer, use Python 3.10+ from the kit root. Run `python -B scripts/build_bundle.py`, then `python -B scripts/privacy_scan.py`. The archive lives at `dist/intent-engine-kit.zip`. Run `python -B -m pytest -q -p no:cacheprovider` with pytest and PyYAML available. The scanner refuses .env files and .studio directories before reading them, even when Git ignores them. Keep private work outside this folder. The scanner checks common privacy patterns, the reviewed file manifest and exact archive parity. For a private release review, pass one restricted term per line to `python -B scripts/privacy_scan.py --terms-stdin` through local standard input. Keep that list outside the kit and logs. The portable copy contains no personal checklist. Changes require a fresh review and new SHA-256 entries in `scripts/manifest.txt` for every other file. Read the final files yourself for identifying stories and anything you lack permission to share.
