"""Copy one or more BeforeSend skills. Never merge with an existing installation."""

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "skills"
FILES = ("SKILL.md", "agents/openai.yaml", "scripts/check.py")
NAMES = ("delivery", "document", "event", "feedback", "poster", "video")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--codex", action="store_true", help="Install in ~/.agents/skills"
    )
    target.add_argument(
        "--claude", action="store_true", help="Install in ~/.claude/skills"
    )
    target.add_argument("--dest", type=Path, help="Custom skills directory")
    p.add_argument("--only", nargs="+", choices=NAMES)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    dest = (
        a.dest.expanduser()
        if a.dest
        else Path.home() / (".agents" if a.codex else ".claude") / "skills"
    )
    pairs = []
    for name in sorted(set(a.only or NAMES)):
        src = ROOT / ("beforesend-" + name)
        out = dest / src.name
        if any(not (src / part).is_file() for part in FILES):
            p.error(f"Incomplete source: {src}")
        if src.is_symlink() or any(i.is_symlink() for i in src.rglob("*")):
            p.error(f"Symlink in source: {src}")
        if out.exists() or out.is_symlink():
            p.error(f"Already exists, no changes made: {out}")
        if dest.resolve().is_relative_to(ROOT.resolve()):
            p.error("Destination must be outside the source skills directory")
        pairs.append((src, out))
    for src, out in pairs:
        if not a.dry_run:
            out.mkdir(parents=True, exist_ok=False)
            for part in FILES:
                (out / part).parent.mkdir(exist_ok=True)
                shutil.copy2(src / part, out / part)
        print(("Would install " if a.dry_run else "Installed ") + str(out))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except OSError as exc:
        raise SystemExit(
            f"Install stopped. Check paths printed above for partial installs. {exc}"
        )
