"""Extract located text from DOCX, PPTX, XLSX or UTF-8 text. No rendering or formula evaluation."""

import argparse
import json
import posixpath
import re
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET


def local(tag):
    return tag.rsplit("}", 1)[-1]


def children(el, tag):
    return [item for item in el.iter() if local(item.tag) == tag]


def text(el):
    parts = []
    stack = [el]
    while stack:
        node = stack.pop()
        tag = local(node.tag)
        # A nested text box has its own paragraph index. Phonetic guides are
        # annotations on the cell or run, never part of the base value.
        if node is not el and tag in {
            "p",
            "txbxContent",
            "rPh",
            "rt",
            "del",
            "moveFrom",
        }:
            continue
        stack.extend(reversed(node))
        if tag == "t":
            parts.append(node.text or "")
        elif tag in ("br", "cr"):
            parts.append("\n")
        elif tag == "tab":
            parts.append("\t")
    return "".join(parts)


class Office:
    def __init__(self, archive, add, flag):
        self.archive = archive
        self.add = add
        self.flag = flag
        members = archive.infolist()
        self.names = {info.filename for info in members}
        if (
            len(self.names) != len(members)
            or len(members) > 10000
            or sum(i.file_size for i in members) > 128 * 1024**2
        ):
            raise ValueError(
                "Duplicate entries or file exceeds 10000 parts / 128 MiB uncompressed"
            )
        for pattern, label in [
            (r"(?:comments?|comment_|threadedComment)\d*\.xml$", "comments"),
            (r"vbaProject\.bin$", "macro"),
            (r"/embeddings/", "embedded"),
            (r"/externalLinks/", "external_reference"),
            (r"/media/", "media_unread"),
            (r"/charts/", "chart_unread"),
        ]:
            parts = sorted(
                n for n in self.names if re.search(pattern, n, re.IGNORECASE)
            )
            if parts:
                flag(label, parts[0])

    def xml(self, name):
        if name not in self.names:
            raise ValueError(f"Missing part: {name}")
        raw = self.archive.read(name)
        if b"<!DOCTYPE" in raw or b"\x00" in raw:
            raise ValueError("Only DTD-free UTF-8 XML supported")
        return ET.fromstring(raw.decode("utf-8-sig"))

    def ordered(self, base, main, tag):
        rels = self.xml(f"{base}/_rels/{main}.xml.rels")
        targets = {
            r.get("Id"): r.get("Target")
            for r in rels
            if r.get("TargetMode") != "External"
        }
        root = self.xml(f"{base}/{main}.xml")
        # Section lists in PowerPoint extensions also contain sldId elements.
        container = "sldIdLst" if base == "ppt" else "sheets"
        lists = [node for node in root if local(node.tag) == container]
        if len(lists) != 1:
            raise ValueError(f"Expected one {container} list")
        for item in lists[0]:
            if local(item.tag) != tag:
                continue
            key = next((v for k, v in item.attrib.items() if k.endswith("}id")), None)
            if not key or not targets.get(key):
                raise ValueError("Missing internal relationship")
            yield (
                item,
                posixpath.normpath(posixpath.join(base, targets[key])).lstrip("/"),
            )

    def pptx(self):
        note_locations = {}
        for i, (_, part) in enumerate(self.ordered("ppt", "presentation", "sldId"), 1):
            root = self.xml(part)
            where = f"slide {i}"
            if root.get("show") in ("0", "false"):
                self.flag("hidden_slide", where)
            for j, p in enumerate(children(root, "p"), 1):
                self.add(f"{where} ¶{j}", text(p))
            folder, filename = posixpath.split(part)
            rels = posixpath.join(folder, "_rels", filename + ".rels")
            if rels not in self.names:
                continue
            for rel in self.xml(rels):
                if not rel.get("Type", "").endswith("/notesSlide"):
                    continue
                if rel.get("TargetMode") == "External":
                    self.flag("external_reference", where)
                    continue
                target = posixpath.normpath(
                    posixpath.join(folder, rel.get("Target", ""))
                ).lstrip("/")
                if target not in self.names:
                    self.flag("missing_notes", where)
                    continue
                note_locations.setdefault(target, []).append(where)
        parts = {
            n
            for n in self.names
            if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", n)
        }
        for name in sorted(parts | note_locations.keys()):
            locations = ", ".join(note_locations.get(name, ["unmapped"]))
            at = f"{locations} notes ({name})"
            paragraphs = []
            for shape in children(self.xml(name), "sp"):
                if any(
                    ph.get("type") in ("sldImg", "sldNum", "dt", "ftr", "hdr")
                    for ph in children(shape, "ph")
                ):
                    continue
                paragraphs.extend(text(p) for p in children(shape, "p"))
            if any(v.strip() for v in paragraphs):
                self.flag("speaker_notes", at)
                for j, value in enumerate(paragraphs, 1):
                    self.add(f"{at} ¶{j}", value)

    def docx(self):
        for name in ["word/document.xml"] + sorted(
            n
            for n in self.names
            if re.fullmatch(r"word/(?:(?:header|footer)\d+|footnotes|endnotes)\.xml", n)
        ):
            root = self.xml(name)
            for j, p in enumerate(children(root, "p"), 1):
                where = f"{name} ¶{j}"
                if any(
                    local(x.tag) in ("del", "ins", "moveFrom", "moveTo")
                    for x in p.iter()
                ):
                    self.flag("tracked_change", where)
                if children(p, "vanish"):
                    self.flag("check_hidden", where)
                self.add(where, text(p))

    def xlsx(self):
        strings = (
            [text(s) for s in children(self.xml("xl/sharedStrings.xml"), "si")]
            if "xl/sharedStrings.xml" in self.names
            else []
        )
        for sheet, part in self.ordered("xl", "workbook", "sheet"):
            name = sheet.get("name", part)
            if sheet.get("state", "visible") != "visible":
                self.flag("hidden_sheet", name)
            root = self.xml(part)
            if any(
                n.get("hidden") in ("true", "1")
                for n in children(root, "row") + children(root, "col")
            ):
                self.flag("hidden_range", name)
            for cell in children(root, "c"):
                where = f"{name}!{cell.get('r', '?')}"
                v = next((x.text or "" for x in cell if local(x.tag) == "v"), "")
                if cell.get("t") == "s":
                    if not v.isdecimal() or int(v) >= len(strings):
                        raise ValueError("Bad shared-string index")
                    v = strings[int(v)]
                elif cell.get("t") == "inlineStr":
                    v = text(cell)
                elif cell.get("t") == "e":
                    self.flag("cell_error", where)
                if children(cell, "f"):
                    self.flag("formula_cache_unverified", where)
                    v = "[cached] " + (v or "(none)")
                self.add(where, v)


def inspect(path, issues, records, terms):
    def flag(kind, where):
        issues.append({"file": str(path), "kind": kind, "at": where})

    def add(where, value):
        if not value.strip():
            return
        records.append({"file": str(path), "at": where, "text": value})
        if re.search(
            r"(?<![a-z0-9])(?:TBD|TODO|X{3,})(?![a-z0-9])|待填写|待补充|\{\{[^{}]+\}\}",
            value,
            re.IGNORECASE,
        ):
            flag("placeholder", where)
        if any(t.casefold() in value.casefold() for t in terms):
            flag("watch_term", where)

    ext = path.suffix.lower()
    count = len(records)
    if ext in {".txt", ".md", ".csv"}:
        for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            add(f"L{i}", line)
    elif ext in {".docx", ".pptx", ".xlsx"}:
        with zipfile.ZipFile(path) as archive:
            reader = Office(archive, add, flag)
            getattr(reader, ext[1:])()
    else:
        raise ValueError(f"Unsupported type: {ext}")
    if len(records) == count:
        flag("no_text", "file")


def check():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument(
        "--watch", action="append", default=[], help="Literal to flag, repeatable"
    )
    a = p.parse_args()
    issues = []
    records = []
    for path in a.files:
        try:
            inspect(path, issues, records, a.watch)
        except (
            zlib.error,
            zipfile.BadZipFile,
            ET.ParseError,
            OSError,
            ValueError,
            RuntimeError,
            LookupError,
            EOFError,
        ) as exc:
            issues.append({"file": str(path), "kind": "incomplete", "reason": str(exc)})
    return {"records": records, "issues": issues}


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
