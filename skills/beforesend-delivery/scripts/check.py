"""Inventory a directory without following links. Manifest: one relative POSIX path per line."""

import argparse
import hashlib
import json
import re
import stat
import unicodedata
from collections import defaultdict
from pathlib import Path


def is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(
        getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def check():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--manifest", type=Path)
    a = p.parse_args()
    root = a.folder
    if is_link(root.lstat()) or not root.is_dir():
        raise ValueError("Choose a real folder")
    expected = set()
    if a.manifest:
        if a.manifest.resolve().is_relative_to(root.resolve()):
            raise ValueError("Keep the manifest outside the package")
        for path in a.manifest.read_text(encoding="utf-8-sig").splitlines():
            if not path.strip():
                continue
            if (
                path in expected
                or "\\" in path
                or re.match("^[A-Za-z]:", path)
                or any(part in {"", ".", ".."} for part in path.split("/"))
            ):
                raise ValueError(f"Invalid or repeated manifest path: {path}")
            expected.add(path)
        if not expected:
            raise ValueError("Empty manifest")
    files = {}
    issues = []
    hashes = defaultdict(list)
    folded = defaultdict(list)
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            entries = sorted(folder.iterdir())
        except OSError:
            issues.append(
                {"kind": "unreadable", "path": folder.relative_to(root).as_posix()}
            )
            continue
        for f in entries:
            name = f.relative_to(root).as_posix()
            folded[unicodedata.normalize("NFC", name).casefold()].append(name)
            if any(
                part.startswith((".", "~$")) for part in f.relative_to(root).parts
            ) or re.search(
                r"内部|草稿|勿发|(?:^|[\W_])(draft|internal|confidential|backup|thumbs\.db)(?:$|[\W_])|\.(bak|tmp|key|pem|env)$",
                name,
                re.IGNORECASE,
            ):
                issues.append({"kind": "review_name", "path": name})
            try:
                st = f.lstat()
                if is_link(st) or not (
                    stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)
                ):
                    issues.append({"kind": "skipped_link_or_special", "path": name})
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if f.name == ".git":
                        issues.append({"kind": "skipped_git", "path": name})
                    else:
                        stack.append(f)
                    continue
                h = hashlib.sha256()
                with f.open("rb") as stream:
                    while block := stream.read(1024 * 1024):
                        h.update(block)
                if st.st_size == 0:
                    issues.append({"kind": "empty", "path": name})
                else:
                    hashes[h.hexdigest()].append(name)
                files[name] = {"bytes": st.st_size, "sha256": h.hexdigest()}
            except OSError:
                issues.append({"kind": "unreadable", "path": name})
    if not files:
        issues.append({"kind": "no_files"})
    if expected:
        for name in sorted(expected - files.keys()):
            item = {"kind": "missing", "path": name}
            similar = folded.get(unicodedata.normalize("NFC", name).casefold(), [])
            candidates = [n for n in similar if n in files]
            if candidates:
                item["case_or_unicode_variants"] = candidates
            issues.append(item)
        for name in sorted(files.keys() - expected):
            issues.append({"kind": "extra", "path": name})
    else:
        issues.append({"kind": "no_manifest"})
    for kind, groups in (("duplicate", hashes), ("name_collision", folded)):
        for names in groups.values():
            if len(names) > 1:
                issues.append({"kind": kind, "paths": names})
    return {"files": files, "issues": issues}


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    try:
        report = check()
    except (ValueError, OSError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(1 if report["issues"] else 0)
