"""Run the bundled synthetic examples without installing skills or touching user files."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = {
    "feedback": ["feedback/rules.json", "feedback/revision.txt"],
    "document": [
        "documents/brief.docx",
        "documents/pitch.pptx",
        "documents/prices.xlsx",
    ],
    "event": ["event/matrix.csv"],
    "delivery": ["delivery/package", "--manifest", "delivery/manifest.txt"],
    "video": ["--srt", "video/launch.srt", "--duration", "3"],
    "poster": [
        "poster/launch.png",
        "--size",
        "1080x1440",
        "--qr",
        "poster/expected.txt",
    ],
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--poster",
        action="store_true",
        help="Include optional Pillow and zxing-cpp probe",
    )
    a = p.parse_args()
    for name, args in CASES.items():
        if name == "poster" and not a.poster:
            print("poster      skipped (optional, run with --poster)")
            continue
        tool = ROOT / "skills" / ("beforesend-" + name) / "scripts" / "check.py"
        result = subprocess.run(
            [sys.executable, str(tool), *args],
            cwd=ROOT / "examples",
            stdout=subprocess.PIPE,
            encoding="utf-8",
            check=False,
        )
        if result.returncode != 1:
            raise SystemExit(
                f"{name}: expected the fixture to trigger review. Got {result.returncode} {result.stdout}"
            )
        issues = json.loads(result.stdout)["issues"]
        print(f"{name:12}{len(issues)} flags")
        for issue in issues:
            print("  ", json.dumps(issue, ensure_ascii=False))
    print("Expected flags found. See examples/REPORT.md for the agent review.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
