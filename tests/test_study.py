"""Offline tests, no private course content or network access."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/".agents/skills/ari-study-skill"
sys.path.insert(0, str(SKILL/"scripts"))
import catalog
import documents
import notes
import preferences
from slides import pptx_pages


def make_pdf(path):
    book = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    for i in range(1, 5):
        page = book.add_blank_page(450, 600)
        if i == 4:
            continue
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F 12 Tf 12 540 Td 20 TL (University) Tj T* (x + 1 = {i}) Tj T* (Page {i}) Tj ET".encode())
        page[NameObject("/Contents")] = book._add_object(stream)
    title = book.add_outline_item("Unit One", 0)
    book.add_outline_item("Methods", 1, parent=title)
    book.add_outline_item("Unit Two", 2)
    book.set_page_label(0, 3, style="/D", start=4)
    book.write(path)


class StudyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pdf = self.root/"例题 test.pdf"
        self.course = self.root/"notes"
        make_pdf(self.pdf)
        self.output = StringIO()
        cm = redirect_stdout(self.output)
        cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)

    def test_pdf_structure(self):
        p = documents.parse(self.pdf)
        self.assertEqual(p[1]["label"], "5")
        self.assertEqual(p[1]["outline"], ["Unit One", "Methods"])
        self.assertEqual(p[2]["chapter"], "Unit Two")
        self.assertIn("University", p[0]["raw"])
        self.assertEqual(p[0]["text"], "x + 1 = 1")
        self.assertIn("无法提取", "".join(p[3]["flags"]))

    def test_pdf_split(self):
        original = self.pdf.read_bytes()
        dest = self.root/"pieces"
        documents.pack_pdf(self.pdf, dest, 3)
        parts = sorted(dest.glob("*.pdf"))
        self.assertEqual([len(PdfReader(p).pages) for p in parts], [3, 1])
        self.assertEqual(original, self.pdf.read_bytes())
        with self.assertRaises(FileExistsError):
            documents.pack_pdf(self.pdf, dest, 3)

    def test_slide_order_formulas_and_hidden(self):
        path = self.root/"a.pptx"
        ns = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
        ns += ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
        ns += ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        ns += ' xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
        with ZipFile(path, "w") as z:
            z.writestr("ppt/presentation.xml",
                       f'<p:presentation {ns}><p:sldIdLst><p:sldId r:id="b"/><p:sldId r:id="a"/></p:sldIdLst></p:presentation>')
            z.writestr("ppt/_rels/presentation.xml.rels",
                       '<r><x Id="a" Type="r/slide" Target="slides/slide1.xml"/><x Id="b" Type="r/slide" Target="/ppt/slides/slide2.xml"/></r>')
            z.writestr("ppt/slides/slide1.xml", f'<p:sld {ns} show="0"><p:pic/></p:sld>')
            z.writestr("ppt/slides/slide2.xml", f'''<p:sld {ns}><p:sp><p:ph type="title"/>
                <a:p><a:r><a:t>第十二章</a:t></a:r></a:p></p:sp>
                <p:sp><a:p><m:oMath><m:f><m:num><m:r><m:t>1</m:t></m:r></m:num>
                <m:den><m:r><m:t>n</m:t></m:r></m:den></m:f></m:oMath></a:p></p:sp></p:sld>''')
        pages = list(pptx_pages(path))
        self.assertEqual(pages[0][0], "第十二章")
        self.assertIn("(1)/(n)", pages[0][1])
        self.assertIn("隐藏页", pages[1][2])
        result = documents.parse(path)
        self.assertEqual(result[1]["chapter"], "第十二章")
        self.assertIn("无法提取", "".join(result[1]["flags"]))

    def test_cache_and_cursor(self):
        catalog.index(self.course, [self.pdf], "TEXTBOOK", False)
        with patch.object(catalog, "parse", side_effect=AssertionError):
            catalog.index(self.course, [self.pdf], None, False)
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            catalog.read(self.course, "S001", None, "unit one", False, "json", 1, 0)
        first, = json.loads(out.getvalue())
        self.assertEqual(first["role"], "TEXTBOOK")
        self.assertNotIn("raw", first)
        self.assertIn("--skip 1", err.getvalue())
        catalog.read(self.course, "S001", "1-3", "Unit One", True, "md", 1, 1)
        self.assertIn("Page 2", self.output.getvalue())
        self.assertNotIn("Page 3", self.output.getvalue())
        self.pdf.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            catalog.read(self.course, "S001", "1", None, False, "md", 1, 0)

    def test_ranges(self):
        self.assertEqual(catalog.ranges("3,1-2,2", 3), [1,2,3])
        for invalid in ("0", "2-1", "3-7", "a", "1-"):
            with self.assertRaises(ValueError):
                catalog.ranges(invalid, 3)

    def test_manual_chapter_preserves_original(self):
        catalog.index(self.course, [self.pdf], None, False)
        catalog.assign(self.course, "S001", "2-3", "专题甲")
        catalog.index(self.course, [self.pdf], None, True)
        with redirect_stdout(StringIO()) as out:
            catalog.read(self.course, "S001", None, "专题甲", False, "json", 4, 0)
        rows = json.loads(out.getvalue())
        self.assertEqual([p["page"] for p in rows], [2,3])
        self.assertEqual([p["original_chapter"] for p in rows], ["Unit One","Unit Two"])

    def test_keep_marginal_fractions(self):
        rows = [dict(page=n, text="1/2\nx = y\n-1", headings=[]) for n in range(1, 5)]
        documents.trim_margins(rows)
        self.assertTrue(all(p["text"] == "1/2\nx = y\n-1" for p in rows))

    def test_isbn(self):
        self.assertEqual(notes.isbn("0-306-40615-2"), "9780306406157")
        self.assertEqual(notes.isbn("978-1-961584-32-7"), "9781961584327")
        for bad in ("123", "9781961584328", "0306406151"):
            with self.assertRaises(ValueError):
                notes.isbn(bad)

    def test_protect_user_notes_and_fail_drafts(self):
        notes.init(self.course, 2)
        self.assertEqual(len(list(self.course.rglob("*.md"))), 3)
        index = self.course/"Lesson.md"
        index.write_text("# My notes\n\nS001 p.999", encoding="utf-8")
        notes.init(self.course, 2)
        self.assertIn("My notes", index.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "越界"):
            notes.check(self.course, 2)

    def test_plan_is_hidden_and_headings_are_free(self):
        notes.init(self.course, 1)
        draft = (self.course/"Lesson.md").read_text(encoding="utf-8")
        self.assertIn("教材式", draft)
        self.assertNotIn("## 概念与定义", draft)
        self.assertTrue(list(notes.chapter_errors(draft)))
        custom = "# 一条直线\n\n## 为什么要平方？\n\n[COURSE] S001 p.2 正负误差会抵消。\n\n"
        self.assertTrue(list(notes.chapter_errors(custom)))
        self.assertFalse(list(notes.chapter_errors(
            custom + "[再试一次](Exercises.md)")))

    def test_practice_progression(self):
        notes.init(self.course, 1)
        q = (self.course/"Exercises.md").read_text(encoding="utf-8")
        a = (self.course/"Answers.md").read_text(encoding="utf-8")
        self.assertTrue(list(notes.pair_errors(q, a)))
        q = q.replace("待填写题面", "给定观测值，求均值。")
        for field in notes.FIELDS:
            a = a.replace(f"**{field}**", f"**{field}** 示例")
        self.assertFalse(list(notes.pair_errors(q, a)))
        for broken in (q.replace("基础题", "挑战题"), q.replace("## A02", "## A01"),
                       q.replace("## A02", "## A07"),
                       q.replace("#A02)", "#A04)"), q.split("## A05")[0],
                       "**思路** 泄露\n" + q, q + "\n答案：7"):
            self.assertTrue(list(notes.pair_errors(broken, a)))
        for broken in (a.replace("**思路** 示例", "**思路**"), a.replace("## A05", "## A06"),
                       a.replace("#A01)", "#A02)"), a.replace("**变式** 示例", "**变式**")):
            self.assertTrue(list(notes.pair_errors(q, broken)))

    def test_book_candidate_is_not_proof(self):
        response = {"ISBN:9780306406157": {"title": "Sample",
                    "identifiers": {"isbn_10": ["0306406152"]}}}
        with patch.object(notes, "urlopen") as request:
            request.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
            result = notes.lookup("0-306-40615-2")
            self.assertTrue(result["isbn_match"])
            self.assertIsNone(result["edition"])
            self.assertIn("待核", result["status"])
            with self.assertRaises(ValueError):
                notes.lookup("9781961584327")
            with self.assertRaises(ValueError):
                notes.lookup("bad ISBN")
            self.assertEqual(request.call_count, 2)

    def test_preferences_are_local_and_optional(self):
        p = preferences.update(self.course)
        self.assertIsNone(p["book"])
        self.assertEqual(p["style"], "教材式")
        self.assertFalse((self.course/".ari/preferences.json").exists())
        preferences.update(self.course, style="学术式", math="L3", no_book=True)
        changed = preferences.update(self.course, detail="精简")
        self.assertEqual(changed["book"]["mode"], "none")
        self.assertEqual(changed["math"], "L3")
        self.assertEqual(preferences.read(self.root/"another")["math"], "L4")
        with self.assertRaises(ValueError):
            preferences.update(self.course, verified_with="版权页")
        with self.assertRaises(ValueError):
            preferences.update(self.course, math="L5")

    def test_textbook_evidence_and_pairs(self):
        preferences.update(self.course, book="甲第二版")
        with self.assertRaises(ValueError):
            preferences.update(self.course, exercise_source="p.5")
        preferences.update(self.course, verified_with="版权页第二版")
        self.assertEqual(set(notes.active_files(self.course)), {"Lesson", "Exercises", "Answers"})
        preferences.update(self.course, exercise_source="p.5 题 2")
        notes.init(self.course, 1)
        q = (self.course/"Exercises.md").read_text(encoding="utf-8")
        a = (self.course/"Answers.md").read_text(encoding="utf-8")
        for field in notes.FIELDS:
            a = a.replace(f"**{field}**", f"**{field}** 示例")
        q = q.replace("待填写题面", "求和。")
        self.assertTrue(list(notes.pair_errors(q, a, True)))
        q = q.replace("原书章、题号", "第 1 章第 2 题")
        self.assertFalse(list(notes.pair_errors(q, a, True)))
        changed = preferences.update(self.course, verified_with="修订版版权页")
        self.assertIsNone(changed["exercise_source"])
        changed = preferences.update(self.course, book="乙")
        self.assertIsNone(changed["verification"])
        self.assertIsNone(preferences.read(self.course)["exercise_source"])

    def test_old_textbook_reference_is_flagged(self):
        preferences.update(self.course, book="乙", verified_with="乙第 2 版", exercise_source="第 8 页")
        notes.init(self.course, 1)
        refs = self.course/"Lesson.md"
        refs.write_text("# 讲解\n\n## 来源与页码\n\n[TEXTBOOK] 甲第 1 版 第 2 页\n\n[INSIGHT] 解析", encoding="utf-8")
        with self.assertRaises(ValueError) as errors:
            notes.check(self.course, 1)
        self.assertIn("当前教材依据 verification", str(errors.exception))
        self.assertIn("当前教材依据 exercise_source", str(errors.exception))

    def test_reindexed_textbook_loses_proof(self):
        catalog.index(self.course, [self.pdf], "COURSE", False)
        with self.assertRaises(ValueError):
            preferences.update(self.course, upload="S001")
        catalog.index(self.course, [self.pdf], "TEXTBOOK", False)
        preferences.update(self.course, upload="S001", verified_with="p.2", exercise_source="p.3")
        self.assertIsNotNone(preferences.read(self.course)["exercise_source"])
        self.pdf.write_bytes(self.pdf.read_bytes() + b"\n")
        catalog.index(self.course, [self.pdf], "TEXTBOOK", False)
        self.assertIsNone(preferences.read(self.course)["verification"])
        self.assertIsNone(preferences.read(self.course)["exercise_source"])

    def test_failed_inputs_still_index_successes(self):
        broken = self.root/"bad.ppt"
        broken.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            catalog.index(self.course, [self.pdf, broken], "COURSE", False)
        self.assertEqual(len(catalog.load(self.course)), 1)


if __name__ == "__main__":
    unittest.main()
