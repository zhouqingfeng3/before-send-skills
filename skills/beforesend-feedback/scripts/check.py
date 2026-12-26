"""Check literal acceptance criteria against UTF-8 text, optionally per line range."""

import argparse
import json
import re
import unicodedata
from pathlib import Path

# Limit width folding to ASCII equivalents. Compatibility folding can turn 10² into 102.
WIDTH = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}
WIDTH[0x3000] = 32
# A Chinese list separator between prices is not a thousands separator.
del WIDTH[ord("，")]


def normalize(value):
    return unicodedata.normalize("NFC", value.translate(WIDTH)).casefold()


def check():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rules", type=Path)
    p.add_argument("revision", type=Path)
    a = p.parse_args()

    def unique_fields(pairs):
        fields = {}
        for key, value in pairs:
            if key in fields:
                raise ValueError(f"Duplicate rule field: {key}")
            fields[key] = value
        return fields

    rules = json.loads(
        a.rules.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields
    )
    lines = [
        normalize(s) for s in a.revision.read_text(encoding="utf-8-sig").splitlines()
    ]
    if not isinstance(rules, list) or not rules or not any(s.strip() for s in lines):
        raise ValueError("Need a nonempty rule list and revision text")
    results = {}
    issues = []
    for r in rules:
        if not isinstance(r, dict) or set(r) - {"id", "require", "forbid", "lines"}:
            raise ValueError("Expected id, require/forbid and optional lines")
        key = r.get("id")
        if not isinstance(key, str) or not key.strip() or key in results:
            raise ValueError("Each id must be unique and nonempty")
        bounds = r.get("lines", [1, len(lines)])
        if not (
            isinstance(bounds, list)
            and len(bounds) == 2
            and all(type(n) == int for n in bounds)
            and 1 <= bounds[0] <= bounds[1] <= len(lines)
        ):
            raise ValueError(f"Invalid line range for {key}")
        first, last = bounds
        found = {}
        for mode in ("require", "forbid"):
            terms = r.get(mode, [])
            if not isinstance(terms, list) or any(
                not isinstance(s, str) or not s.strip() for s in terms
            ):
                raise ValueError("Use lists of nonempty strings")
            for term in terms:
                s = normalize(term)
                pattern = (
                    (r"(?<!\d)(?<!\d[.,])" if s[0].isdigit() else "")
                    + re.escape(s)
                    + (r"(?!\d|[.,]\d)" if s[-1].isdigit() else "")
                )
                hits = [
                    i
                    for i in range(first, last + 1)
                    if re.search(pattern, lines[i - 1])
                ]
                found.setdefault(mode, {})[term] = hits
                if bool(hits) == (mode == "forbid"):
                    issues.append(
                        {
                            "id": key,
                            "reason": "residual" if hits else "missing",
                            "term": term,
                            "hits": hits,
                            "range": bounds,
                        }
                    )
        if not found:
            raise ValueError(f"No criteria for {key}")
        results[key] = found
    return {"file": a.revision.name, "literal_hits": results, "issues": issues}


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
