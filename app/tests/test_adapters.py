import json
import os
import tempfile
import unittest

from dmi.adapters.ai_claude import ClaudeCliAi, build_prompt, parse_cli_output
from dmi.adapters.blob_store import FileBlobStore
from dmi.adapters.extractors import DefaultExtractor
from dmi.adapters.sqlite_repo import SqliteRepository
from dmi.domain import AiError, ExtractionError, Item, Job, Note
from tests.helpers import make_docx, make_pdf, make_xlsx


def _item(i="a", sha="s1"):
    return Item(id=i, kind="text", title="제목", original_name="a.txt", blob_path="x", sha256=sha, size=1, created_at="2026-11-25T09:00:00")


class SqliteRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.r = SqliteRepository(":memory:")

    def test_item_roundtrip_with_json_fields(self):
        it = _item()
        it.summary, it.tags, it.edited = ["요약"], ["태그"], ["title"]
        it.entities = {"사람": ["민호"]}
        self.r.add_item(it)
        got = self.r.get_item("a")
        self.assertEqual(got, it)
        self.assertEqual(self.r.find_by_sha("s1").id, "a")
        self.assertIsNone(self.r.get_item("zz"))

    def test_soft_delete_hides_item_and_search(self):
        self.r.add_item(_item())
        self.r.reindex("a", [("block", "p.1", "정규화 연습")])
        self.assertEqual(len(self.r.search("정규화")), 1)
        self.r.soft_delete("a", "2026-11-25T10:00:00")
        self.assertEqual(self.r.list_items(), [])
        self.assertIsNone(self.r.find_by_sha("s1"))
        self.assertEqual(self.r.search("정규화"), [])

    def test_search_two_char_korean_and_special_chars(self):
        self.r.add_item(_item())
        self.r.reindex("a", [("block", "1줄", "보안 점검 100% 완료_진짜"), ("title", "", "제목")])
        self.assertEqual([x[1] for x in self.r.search("보안")], ["block"])
        self.assertEqual(len(self.r.search("100%")), 1)
        self.assertEqual(self.r.search("0%완"), [])
        self.assertEqual(len(self.r.search("완료_")), 1)
        self.assertEqual(self.r.search('"'), [])

    def test_reindex_replaces(self):
        self.r.add_item(_item())
        self.r.reindex("a", [("block", "", "사과")])
        self.r.reindex("a", [("block", "", "배")])
        self.assertEqual(self.r.search("사과"), [])
        self.assertEqual(len(self.r.search("배")), 1)

    def test_blocks_notes_jobs(self):
        self.r.add_item(_item())
        self.r.replace_blocks("a", [("p.1", "하나"), ("p.2", "둘")])
        self.assertEqual(self.r.get_blocks("a"), [("p.1", "하나"), ("p.2", "둘")])
        self.r.add_note(Note(id="n1", item_id="a", text="메모", created_at="t"))
        self.assertTrue(self.r.update_note("n1", "고친 메모", "t2"))
        self.assertEqual(self.r.list_notes("a")[0].text, "고친 메모")
        self.assertTrue(self.r.delete_note("n1"))
        self.assertFalse(self.r.delete_note("n1"))
        j = Job(id="j1", item_id="a", name="a.txt", kind="text", created_at="t", updated_at="t")
        self.r.add_job(j)
        j.stage, j.state = 2, "fail"
        self.r.save_job(j)
        self.assertEqual(self.r.get_job("j1"), j)
        self.assertEqual(self.r.jobs_to_resume(), [])

    def test_file_db_persists(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.sqlite3")
            r = SqliteRepository(p)
            r.add_item(_item())
            r.close()
            r2 = SqliteRepository(p)
            self.assertEqual(r2.get_item("a").title, "제목")
            r2.close()


class BlobStoreTest(unittest.TestCase):
    def test_put_is_content_addressed_and_safe(self):
        with tempfile.TemporaryDirectory() as d:
            b = FileBlobStore(d)
            rel, sha = b.put(b"hello", "../../evil.txt")
            self.assertNotIn("..", rel)
            self.assertTrue(rel.endswith(".txt"))
            self.assertEqual(b.read(rel), b"hello")
            self.assertEqual(b.put(b"hello", "txt")[0], rel)
            with self.assertRaises(ValueError):
                b.abs_path("../outside")


class ExtractorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.x = DefaultExtractor()

    def tearDown(self):
        self.tmp.cleanup()

    def _file(self, name, data):
        p = os.path.join(self.tmp.name, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_text_utf8_cp949_and_blank_lines(self):
        p = self._file("a.txt", "첫 줄\n\n둘째 줄\r\n".encode("utf-8"))
        self.assertEqual(self.x.extract(p, "text"), [("1줄", "첫 줄"), ("3줄", "둘째 줄")])
        p = self._file("b.txt", "한글 메모장".encode("cp949"))
        self.assertEqual(self.x.extract(p, "text"), [("1줄", "한글 메모장")])

    def test_markdown_bom(self):
        p = self._file("a.md", "﻿# 제목\n- 항목".encode("utf-8"))
        self.assertEqual(self.x.extract(p, "text")[0], ("1줄", "# 제목"))

    def test_csv(self):
        p = self._file("a.csv", "이름,역할\n민호,발표\n".encode("utf-8"))
        self.assertEqual(self.x.extract(p, "csv"), [("1행", "이름 | 역할"), ("2행", "민호 | 발표")])

    def test_docx(self):
        p = self._file("a.docx", make_docx(["자기소개서", "", "지원 동기"]))
        self.assertEqual(self.x.extract(p, "docx"), [("1문단", "자기소개서"), ("3문단", "지원 동기")])

    def test_xlsx(self):
        p = self._file("a.xlsx", make_xlsx([["이름", "역할"], ["민호", 3]]))
        self.assertEqual(self.x.extract(p, "xlsx"), [("역할분담!1행", "이름 | 역할"), ("역할분담!2행", "민호 | 3")])

    def test_pdf_pages(self):
        p = self._file("a.pdf", make_pdf(["ERP integrates data", "SCM lead time"]))
        blocks = self.x.extract(p, "pdf")
        self.assertEqual([b[0] for b in blocks], ["p.1", "p.2"])
        self.assertIn("ERP integrates data", blocks[0][1])

    def test_broken_files_raise_korean_error(self):
        for name, kind in [("x.docx", "docx"), ("x.xlsx", "xlsx"), ("x.pdf", "pdf")]:
            p = self._file(name, b"not a real file")
            with self.assertRaises(ExtractionError, msg=kind):
                self.x.extract(p, kind)

    def test_image_has_no_local_text(self):
        p = self._file("a.png", b"\x89PNG")
        self.assertEqual(self.x.extract(p, "shot"), [])


class ClaudeAdapterTest(unittest.TestCase):
    def test_prompt_contains_masked_text_only_and_categories(self):
        pr = build_prompt(name="a.txt", text="전화 [전화번호]", today="2026-11-25", image_path=None)
        self.assertIn("[전화번호]", pr)
        self.assertIn("study", pr)
        self.assertIn("2026-11-25", pr)

    def test_parse_cli_output(self):
        out = json.dumps({"type": "result", "is_error": False, "result": '```json\n{"title": "t"}\n```'})
        self.assertEqual(parse_cli_output(out), {"title": "t"})
        with self.assertRaises(AiError):
            parse_cli_output(json.dumps({"is_error": True, "result": "limit"}))
        with self.assertRaises(AiError):
            parse_cli_output("not json")

    def test_cli_adapter_uses_injected_runner(self):
        calls = []

        def runner(args, stdin, timeout, cwd):
            calls.append((args, stdin))
            return 0, json.dumps({"is_error": False, "result": '{"title": "좋아요"}'}), ""
        ai = ClaudeCliAi(claude_bin="claude", exists=lambda p: True, runner=runner, today=lambda: "2026-11-25")
        self.assertEqual(ai.analyze(name="a.txt", text="본문", image=None, image_ext=None), {"title": "좋아요"})
        args, stdin = calls[0]
        self.assertEqual(args[:4], ["claude", "-p", "--output-format", "json"])
        self.assertNotIn("--allowedTools", args)
        self.assertIn("본문", stdin)
        ai.analyze(name="a.png", text="", image=b"\x89PNG", image_ext="png")
        self.assertIn("--allowedTools", calls[1][0])

    def test_not_logged_in_message(self):
        out = json.dumps({"is_error": True, "result": "Not logged in · Please run /login"})
        ai = ClaudeCliAi(claude_bin="claude", exists=lambda p: True, runner=lambda *a: (1, out, ""), today=lambda: "x")
        with self.assertRaisesRegex(AiError, "로그인"):
            ai.analyze(name="a", text="b", image=None, image_ext=None)

    def test_missing_bin_is_rediscovered_on_call(self):
        calls = []

        def runner(args, stdin, timeout, cwd):
            calls.append(args[0])
            return 0, json.dumps({"is_error": False, "result": '{"title": "t"}'}), ""
        ai = ClaudeCliAi(claude_bin="/old/2.1.325/claude.exe", runner=runner, today=lambda: "x",
                         exists=lambda p: "2.1.330" in p, finder=lambda: "/new/2.1.330/claude.exe")
        ai.analyze(name="a", text="b", image=None, image_ext=None)
        self.assertEqual(calls, ["/new/2.1.330/claude.exe"])

    def test_missing_bin_and_nothing_found_is_ai_error(self):
        ai = ClaudeCliAi(claude_bin="gone.exe", runner=lambda *a: (0, "", ""), today=lambda: "x",
                         exists=lambda p: False, finder=lambda: None)
        with self.assertRaisesRegex(AiError, "찾지 못"):
            ai.analyze(name="a", text="b", image=None, image_ext=None)

    def test_env_bin_pointing_to_missing_file_falls_back(self):
        import dmi.adapters.ai_claude as m
        old = os.environ.get("DMI_CLAUDE_BIN")
        os.environ["DMI_CLAUDE_BIN"] = "/no/such/claude.exe"
        try:
            self.assertNotEqual(m.find_claude_bin(), "/no/such/claude.exe")
        finally:
            if old is None:
                os.environ.pop("DMI_CLAUDE_BIN")
            else:
                os.environ["DMI_CLAUDE_BIN"] = old

    def test_cli_failure_becomes_ai_error(self):
        ai = ClaudeCliAi(claude_bin="claude", exists=lambda p: True, runner=lambda *a: (1, "", "not logged in"), today=lambda: "x")
        with self.assertRaises(AiError):
            ai.analyze(name="a", text="b", image=None, image_ext=None)

        def boom(*a):
            raise FileNotFoundError("claude")
        with self.assertRaises(AiError):
            ClaudeCliAi(claude_bin="claude", exists=lambda p: True, runner=boom, today=lambda: "x").analyze(name="a", text="b", image=None, image_ext=None)


if __name__ == "__main__":
    unittest.main()


class DefaultModelTest(unittest.TestCase):
    def test_haiku_unless_overridden(self):
        import os
        from dmi.adapters.ai_claude import default_model
        old = os.environ.pop("DMI_CLAUDE_MODEL", None)
        try:
            self.assertEqual(default_model(), "haiku")           # 연동 AI는 가장 저렴한 모델이 기본
            os.environ["DMI_CLAUDE_MODEL"] = "sonnet"
            self.assertEqual(default_model(), "sonnet")
            os.environ["DMI_CLAUDE_MODEL"] = "default"
            self.assertIsNone(default_model())                   # CLI 기본 모델
        finally:
            os.environ.pop("DMI_CLAUDE_MODEL", None)
            if old is not None:
                os.environ["DMI_CLAUDE_MODEL"] = old


class EnvFileTest(unittest.TestCase):
    def test_env_file_fills_only_missing(self):
        from dmi.main import load_env_file
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            with open(p, "w", encoding="utf-8") as f:
                f.write("# 주석\nDMI_TEST_A=hello\nDMI_TEST_B = 'quoted'\nDMI_TEST_C=keep\n\n")
            os.environ["DMI_TEST_C"] = "already"
            try:
                load_env_file(p)
                self.assertEqual((os.environ["DMI_TEST_A"], os.environ["DMI_TEST_B"], os.environ["DMI_TEST_C"]), ("hello", "quoted", "already"))
                load_env_file(os.path.join(d, "none.env"))      # 없으면 조용히 넘어감
            finally:
                for k in ("DMI_TEST_A", "DMI_TEST_B", "DMI_TEST_C"):
                    os.environ.pop(k, None)
