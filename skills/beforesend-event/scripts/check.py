"""Compare one session per UTF-8 CSV. Headers: source,date,weekday,time,venue,fee,..."""

import argparse
import csv
import datetime
import json
import re
import unicodedata
from pathlib import Path

# Limit width folding to ASCII equivalents. Compatibility folding can turn 10² into 102.
WIDTH = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}
WIDTH[0x3000] = 32

DAYS = "一二三四五六日"
EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def canonical(k, s):
    v = " ".join(unicodedata.normalize("NFC", s.translate(WIDTH)).split())
    if k == "date":
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", v):
            raise ValueError()
        return datetime.date.fromisoformat(v).isoformat()
    if k == "time":
        if not re.fullmatch(r"[0-9]{1,2}:[0-9]{2}", v):
            raise ValueError()
        return datetime.datetime.strptime(v, "%H:%M").strftime("%H:%M")
    if k == "weekday":
        for i, d in enumerate(DAYS):
            if v.lower() in {EN[i], EN[i][:3], "周" + d, "星期" + d, str(i + 1)} or (
                i == 6 and v in {"周天", "星期天"}
            ):
                return i + 1
        raise ValueError()
    return v


def check():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("matrix", type=Path)
    with p.parse_args().matrix.open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.reader(f, strict=True))
    if len(data) < 2:
        raise ValueError("Need header and data")
    cols = data[0]
    if (
        len(cols) < 2
        or cols[0] != "source"
        or len(cols) != len(set(cols))
        or any(not c or c.strip() != c for c in cols)
    ):
        raise ValueError("Use source first and distinct field names")
    issues = []
    matrix = {}
    raw = {}
    for row in data[1:]:
        if len(row) != len(cols) or not row[0].strip() or row[0].strip() in matrix:
            raise ValueError("Check row lengths and unique source names")
        source = row[0].strip()
        raw[source] = dict(zip(cols[1:], row[1:]))
        values = matrix[source] = {}
        for k, v in zip(cols[1:], row[1:]):
            if v.strip() == "-":
                continue
            try:
                if not v.strip():
                    raise ValueError()
                values[k] = canonical(k, v)
            except ValueError:
                issues.append(
                    {
                        "source": source,
                        "field": k,
                        "kind": "missing" if not v.strip() else "invalid",
                        "raw": v,
                    }
                )
        if "weekday" in values and "date" in values:
            actual = datetime.date.fromisoformat(values["date"]).isoweekday()
            if actual != values["weekday"]:
                issues.append(
                    {"source": source, "kind": "weekday_mismatch", "actual": actual}
                )
        if not values:
            issues.append({"source": source, "kind": "no_data"})
    if len(matrix) < 2:
        issues.append({"kind": "single_source"})
    for k in cols[1:]:
        group = {s: v[k] for s, v in matrix.items() if k in v}
        if len(set(group.values())) > 1:
            issues.append({"kind": "conflict", "field": k, "values": group})
        elif len(group) < 2:
            issues.append({"kind": "not_compared", "field": k})
    return {"raw": raw, "normalized": matrix, "issues": issues}


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    try:
        report = check()
    except (ValueError, OSError, RuntimeError, csv.Error) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(1 if report["issues"] else 0)
