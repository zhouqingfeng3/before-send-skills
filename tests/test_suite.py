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
                '<r xmlns:s="urn:ss"><sheets><sheet name="A" s:id="rId1"/></sheets></r>',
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

    def test_combined_partial(self):
        r = self.probe(
            "video",
            "--srt",
            EX / "video/launch.srt",
            "--media",
            self.work / "absent.mp4",
            code=2,
        )
        self.assertEqual(
            {x["kind"] for x in r["issues"]}, {"media_unchecked", "overlap"}
        )

    def test_ambiguous_number(self):
        r = self.write("r", '[{"id":"n","require":["299"]}]')
        self.assertEqual(
            self.probe("feedback", r, self.write("v", "299.99 / 1,299"))["issues"][0][
                "reason"
            ],
            "missing",
        )

    def test_duplicate_json_field(self):
        r = self.write("r", '[{"id":"n","require":["x"],"require":["y"]}]')
        self.probe("feedback", r, self.write("v", "y"), code=2)

    def test_chinese_placeholder(self):
        self.assertEqual(
            self.kinds("document", self.write("v.txt", "客户XXX公司")), {"placeholder"}
        )

    def test_word_boundaries(self):
        path = self.work / "x.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "word/document.xml",
                "<r><p><t>3</t><tab/><t>99</t><br/><t>9</t></p></r>",
            )
        self.assertEqual(
            self.probe("document", path, code=0)["records"][0]["text"], "3\t99\n9"
        )

    def test_installed_standalone(self):
        dest = self.work / "installed"
        self.assertEqual(
            invoke(ROOT / "install.py", "--dest", dest, "--only", "event").returncode, 0
        )
        result = invoke(
            dest / "beforesend-event/scripts/check.py", EX / "event/matrix.csv"
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(json.loads(result.stdout)["issues"]), 4)

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_no_audio(self):
        path = self.work / "no-audio.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=red:s=160x120:d=2",
                "-c:v",
                "mpeg4",
                str(path),
            ],
            check=True,
        )
        self.assertEqual(self.kinds("video", "--media", path), {"check_audio_track"})

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_av_clean(self):
        path = self.work / "clean.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=red:s=160x120:d=2",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=500:duration=2",
                "-shortest",
                "-c:v",
                "mpeg4",
                "-c:a",
                "aac",
                str(path),
            ],
            check=True,
        )
        self.probe("video", "--media", path, code=0)

    def test_powerpoint_sections_and_notes(self):
        path = self.work / "sections.pptx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "ppt/presentation.xml",
                '<p xmlns:r="urn:r" xmlns:p14="urn:p14"><sldIdLst><sldId r:id="r2"/><sldId r:id="r1"/></sldIdLst><ext><p14:sldIdLst><p14:sldId id="250"/></p14:sldIdLst></ext></p>',
            )
            z.writestr(
                "ppt/_rels/presentation.xml.rels",
                '<r><i Id="r1" Target="slides/slide1.xml"/><i Id="r2" Target="slides/slide2.xml"/></r>',
            )
            z.writestr("ppt/slides/slide1.xml", "<s><p><t>second</t></p></s>")
            z.writestr("ppt/slides/slide2.xml", "<s><p><t>first</t></p></s>")
            z.writestr(
                "ppt/notesSlides/notesSlide1.xml", "<r><sp><p><t>Note</t></p></sp></r>"
            )
        r = self.probe("document", path)
        self.assertEqual([i["text"] for i in r["records"]], ["first", "second", "Note"])
        self.assertEqual([i["kind"] for i in r["issues"]], ["speaker_notes"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_final_black_frame_boundary(self):
        for frames in [14, 15]:
            path = self.work / f"black-{frames}.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=red:s=160x120:r=30:d=2,drawbox=enable='gte(n,60-{frames})':color=black:t=fill",
                    "-c:v",
                    "mpeg4",
                    str(path),
                ],
                check=True,
            )
            r = self.probe("video", "--media", path)
            times = [
                i["seconds"] for i in r["issues"] if i["kind"] == "inspect_interval"
            ]
            self.assertEqual(
                [t["black_duration"] for t in times], [0.5] if frames == 15 else []
            )

    def test_superscripts(self):
        data = self.write(
            "matrix", "source,area,fee\na,10² 平方米,２９９\nb,102 平方米,299"
        )
        r = self.probe("event", data)
        self.assertEqual([i["field"] for i in r["issues"]], ["area"])
        self.assertEqual(r["raw"]["a"]["fee"], "２９９")
        self.probe(
            "feedback",
            self.write("r", '[{"id":"x","forbid":["102"]}]'),
            self.write("v", "10²"),
            code=0,
        )

    def test_teaching_arrow(self):
        f = self.write("a.srt", "1\n00:00:00,000 --> 00:00:01,000\nA --> B")
        self.probe("video", "--srt", f, code=0)
        f.write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nA\n2\n00:00:01,000 --> 00:00:02,000\nB"
        )
        self.assertEqual(self.kinds("video", "--srt", f), {"malformed"})

    def test_feedback_chinese_prices(self):
        rules = self.write("r", '[{"id":"F1","forbid":["380","480","980"]}]')
        r = self.probe(
            "feedback", rules, self.write("v", "门票三档 380，480，980 元。")
        )
        self.assertEqual([i["hits"] for i in r["issues"]], [[1], [1], [1]])

    def test_note_watch(self):
        r = self.probe("document", EX / "documents/pitch.pptx", "--watch", "Draft only")
        loc = [i["at"] for i in r["issues"] if i["kind"] == "watch_term"]
        self.assertEqual(len(loc), 1)
        self.assertTrue(loc[0].startswith("slide 1 notes"))
        self.assertIn("notesSlide1.xml", loc[0])

    def test_blank_separator_and_repeated_index(self):
        f = self.write(
            "a.srt",
            "1\n00:00:00,000 --> 00:00:01,000\nA\n   \n \t\n01\n00:00:01,000 --> 00:00:02,000\nB",
        )
        self.assertEqual(self.kinds("video", "--srt", f), {"duplicate_index"})

    def test_nested_word_amount(self):
        path = self.work / "box.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "word/document.xml",
                "<r><p><r><t>实际金额 2</t></r><r><pict><textbox><txbxContent><p><r><t>99</t></r></p></txbxContent></textbox></pict></r><r><t>元</t></r></p></r>",
            )
        r = self.probe("document", path, "--watch", "299", code=0)
        self.assertEqual([x["text"] for x in r["records"]], ["实际金额 2元", "99"])

    def test_phonetic_guide(self):
        path = self.work / "guide.xlsx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "xl/workbook.xml",
                '<r xmlns:s="urn:ss"><sheets><sheet name="A" s:id="rId1"/></sheets></r>',
            )
            z.writestr(
                "xl/_rels/workbook.xml.rels", '<r><i Id="rId1" Target="sheet.xml"/></r>'
            )
            z.writestr(
                "xl/sheet.xml",
                '<r><c r="B1" t="inlineStr"><is><t>青森</t><rPh sb="0" eb="2"><t>アオモリ</t></rPh></is></c></r>',
            )
        r = self.probe("document", path, code=0)
        self.assertEqual(r["records"][0]["text"], "青森")

    def test_variant(self):
        package = self.work / "p"
        package.mkdir()
        self.write("p/Report.txt", "yes")
        r = self.probe(
            "delivery", package, "--manifest", self.write("list", "report.txt")
        )
        self.assertEqual(r["issues"][0]["case_or_unicode_variants"], ["Report.txt"])

    def test_invisible_text_and_index_order(self):
        f = self.write(
            "empty.srt",
            "2\n00:00:00,000 --> 00:00:01,000\n<i>\u200b</i>\n\n1\n00:00:01,000 --> 00:00:02,000\nB",
        )
        self.assertEqual(
            self.kinds("video", "--srt", f), {"empty_caption", "reversed_index"}
        )

    def test_manifest_in_package(self):
        self.write("file", "OK")
        self.probe(
            "delivery",
            self.work,
            "--manifest",
            self.write("manifest", "manifest\nfile"),
            code=2,
        )

    def test_equivalent_cue_numbers(self):
        f = self.write(
            "numbers.srt",
            "６\n00:00:00,000 --> 00:00:01,000\nA\n\n06\n00:00:01,000 --> 00:00:02,000\nB",
        )
        self.assertEqual(self.kinds("video", "--srt", f), {"duplicate_index"})
