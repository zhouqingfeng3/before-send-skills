import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
SK = ROOT / "skills"
POSTER = EX / "poster" / "launch.png"


def invoke(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


class Suite(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def write(self, name, value):
        path = self.work / name
        path.write_text(value, encoding="utf-8")
        return path

    def probe(self, name, *args, code=1):
        run = invoke(SK / ("beforesend-" + name) / "scripts" / "check.py", *args)
        self.assertEqual(run.returncode, code, run.stderr + run.stdout[:600])
        self.assertNotIn("Traceback", run.stderr)
        return json.loads(run.stdout)

    def kinds(self, *args, **kwargs):
        return {issue["kind"] for issue in self.probe(*args, **kwargs)["issues"]}

    def test_install_with_spaces(self):
        dest = self.work / "skills 目录"
        self.assertEqual(
            invoke(ROOT / "install.py", "--dest", dest, "--dry-run").returncode, 0
        )
        self.assertFalse(dest.exists())
        self.assertEqual(invoke(ROOT / "install.py", "--dest", dest).returncode, 0)
        self.assertEqual(len(list(dest.glob("*/SKILL.md"))), 6)
        for folder in dest.iterdir():
            meta = (folder / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: " + folder.name + "\n", meta)
            self.assertIn(
                "$" + folder.name,
                (folder / "agents/openai.yaml").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                invoke(folder / "scripts/check.py", "--help").returncode, 0
            )

    def test_no_merge_or_partial_install(self):
        args = [ROOT / "install.py", "--dest", self.work]
        self.assertEqual(invoke(*args, "--only", "video").returncode, 0)
        original = self.write("beforesend-video/SKILL.md", "custom")
        self.assertEqual(invoke(*args).returncode, 2)
        self.assertEqual(original.read_text(), "custom")
        self.assertFalse((self.work / "beforesend-feedback").exists())

    def test_demo(self):
        result = invoke(ROOT / "demo.py")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_residual(self):
        f = EX / "feedback"
        result = self.probe("feedback", f / "rules.json", f / "revision.txt")
        self.assertEqual(
            [(v["id"], v["hits"]) for v in result["issues"]], [("F1", [3])]
        )

    def test_feedback_normalization_and_scope(self):
        rules = self.write(
            "rules", '[{"id":"A","require":["299"],"forbid":["199"],"lines":[2,2]}]'
        )
        revision = self.write("v", "199\n２９９ 1199")
        self.probe("feedback", rules, revision, code=0)
        self.assertEqual(
            self.probe("feedback", rules, self.write("v", "299\n1299"))["issues"][0][
                "reason"
            ],
            "missing",
        )

    def test_invalid_rules(self):
        for rule in [
            "[]",
            '[{"id":"a","requires":["x"]}]',
            '[{"id":"b","lines":[0,1],"forbid":["x"]}]',
            '[{"id":"c","require":"x"}]',
        ]:
            self.probe("feedback", self.write("r", rule), self.write("v", "a"), code=2)

    def test_office(self):
        r = self.probe("document", *sorted((EX / "documents").glob("*.*x")))
        self.assertEqual(
            {i["kind"] for i in r["issues"]},
            {"placeholder", "hidden_sheet", "speaker_notes"},
        )
        loc = {i["at"]: i["text"] for i in r["records"]}
        self.assertEqual(loc["Approved!B2"], "299")
        self.assertIn("199", loc["slide 1 ¶2"])

    def test_partial(self):
        self.assertEqual(
            self.kinds(
                "document",
                self.write("bad.xlsx", "wrong"),
                self.write("ok.md", "OldCo"),
                "--watch",
                "oldco",
            ),
            {"incomplete", "watch_term"},
        )

    def test_xml_rejected(self):
        path = self.work / "x.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", "<!DOCTYPE r><r/>")
        self.assertEqual(self.kinds("document", path), {"incomplete"})

    def test_docx_change(self):
        path = self.work / "x.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "word/document.xml",
                "<r><p><del><delText>old</delText></del><ins><t>new</t></ins></p></r>",
            )
            z.writestr("word/comments.xml", "<r/>")
        r = self.probe("document", path)
        self.assertEqual(
            {i["kind"] for i in r["issues"]}, {"comments", "tracked_change"}
        )
        self.assertEqual(r["records"][0]["text"], "new")

    def test_formula(self):
        path = self.work / "x.xlsx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "xl/workbook.xml",
                '<r xmlns:s="urn:ss"><sheet name="A" s:id="rId1"/></r>',
            )
            z.writestr(
                "xl/_rels/workbook.xml.rels", '<r><i Id="rId1" Target="sheet.xml"/></r>'
            )
            z.writestr(
                "xl/sheet.xml",
                '<r><c r="A1"><f>2+2</f></c><c r="B1" t="s"><v>0</v></c></r>',
            )
            z.writestr("xl/sharedStrings.xml", "<r><si><t>value</t></si></r>")
        r = self.probe("document", path)
        self.assertEqual(r["issues"][0]["kind"], "formula_cache_unverified")
        self.assertEqual(r["records"][1]["text"], "value")

    def test_event(self):
        r = self.probe("event", EX / "event/matrix.csv")
        self.assertEqual(
            {v.get("field") for v in r["issues"]}, {"time", "weekday", "fee", None}
        )
        self.assertEqual(r["issues"][0]["actual"], 6)

    def test_leap_day(self):
        matrix = self.write(
            "csv",
            "source,date,weekday,time\na,2024-02-29,周四,9:00\nb,2024-02-29,Thursday,09:00",
        )
        self.probe("event", matrix, code=0)

    def test_invalid_calendar(self):
        matrix = self.write("csv", "source,date,time\na,2025-02-29,24:00\nb,,09:00")
        self.assertEqual(
            self.kinds("event", matrix),
            {"missing", "invalid", "not_compared", "no_data"},
        )

    def test_ambiguous_csv(self):
        for data in ["source,x,x\na,b,c", "source,x\na,b\na,c", "source,x\na,b,c"]:
            self.probe("event", self.write("csv", data), code=2)

    def test_inventory(self):
        d = EX / "delivery"
        self.assertEqual(
            self.kinds("delivery", d / "package", "--manifest", d / "manifest.txt"),
            {"extra", "missing", "review_name", "duplicate"},
        )

    def test_manifest(self):
        package = self.work / "package"
        package.mkdir()
        self.write("package/a", "A")
        self.probe("delivery", package, "--manifest", self.write("m", "a"), code=0)
        self.probe("delivery", package, "--manifest", self.write("m", "../a"), code=2)
        self.write("package/a", "")
        self.assertEqual(self.kinds("delivery", package), {"empty", "no_manifest"})

    def test_links(self):
        package = self.work / "p"
        package.mkdir()
        try:
            (package / "link").symlink_to(self.work, target_is_directory=True)
        except OSError:
            self.skipTest("No symlink permission")
        self.assertIn("skipped_link_or_special", self.kinds("delivery", package))

    def test_captions(self):
        self.assertEqual(
            self.kinds("video", "--srt", EX / "video/launch.srt", "--duration", "3"),
            {"overlap", "past_end"},
        )

    def test_srt_invalid(self):
        captions = self.write("srt", "00:00:01,100 --> 00:00:01,100\n\n2\ninvalid")
        self.assertEqual(
            self.kinds("video", "--srt", captions),
            {"nonpositive_duration", "empty_caption", "malformed"},
        )

    def test_exact_end(self):
        self.probe(
            "video",
            "--srt",
            self.write("srt", "1\n00:00:00,000 --> 00:00:01,000\n字幕"),
            "--duration",
            "1",
            code=0,
        )

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_av(self):
        path = self.work / "silence.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=black:s=160x120:d=2",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=44100:cl=stereo",
                "-shortest",
                "-c:v",
                "mpeg4",
                "-c:a",
                "aac",
                str(path),
            ],
            check=True,
        )
        r = self.probe("video", "--media", path)
        fields = {k for i in r["issues"] for k in i["seconds"]}
        self.assertTrue({"black_duration", "silence_duration"} <= fields)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "requires Pillow")
    def test_dimensions(self):
        self.assertEqual(
            self.probe("poster", POSTER, "--size", "960x1280", code=0)["qr"],
            "unchecked",
        )

    @unittest.skipUnless(
        importlib.util.find_spec("PIL") and importlib.util.find_spec("zxingcpp"),
        "requires Pillow and zxing-cpp",
    )
    def test_qr(self):
        self.assertEqual(
            self.kinds(
                "poster",
                POSTER,
                "--size",
                "1080x1440",
                "--qr",
                POSTER.parent / "expected.txt",
            ),
            {"wrong_size", "qr_mismatch"},
        )
        self.probe(
            "poster",
            POSTER,
            "--qr",
            self.write("qr", "https://example.org/old"),
            code=0,
        )
