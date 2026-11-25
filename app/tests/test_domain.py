import unittest

from dmi.domain import (guard, guess_kind, normalize_analysis, extract_json, find_ranges, split_terms,
                        AiError, CATEGORIES)


class GuardTest(unittest.TestCase):
    def test_masks_phone_rrn_email_student_account(self):
        text = "민호 010-1234-5678, 주민 990101-1234567, a.b@uni.ac.kr, 학번 2021123456, 국민 123456-78-901234"
        masked, found = guard(text)
        for raw in ["010-1234-5678", "990101-1234567", "a.b@uni.ac.kr", "2021123456", "123456-78-901234"]:
            self.assertNotIn(raw, masked)
        self.assertEqual(found, {"주민등록번호": 1, "전화번호": 1, "이메일": 1, "학번": 1, "계좌번호": 1})
        self.assertIn("[전화번호]", masked)

    def test_dates_and_short_numbers_are_not_masked(self):
        text = "마감 2026-11-25, 3조 발표 10:30, 가격 12,000원"
        masked, found = guard(text)
        self.assertEqual(masked, text)
        self.assertEqual(found, {})

    def test_counts_multiple_and_empty(self):
        self.assertEqual(guard("")[1], {})
        _, found = guard("01012345678 그리고 010 9999 8888")
        self.assertEqual(found, {"전화번호": 2})


class LandlineGuardTest(unittest.TestCase):
    def test_area_and_representative_numbers(self):
        masked, found = guard("집 02-123-4567, 학과 031-1234-5678, 인터넷 070-1234-5678, 고객센터 1588-1234, (02)987-6543")
        self.assertEqual(found, {"전화번호": 5})
        for raw in ["02-123-4567", "031-1234-5678", "1588-1234", "987-6543"]:
            self.assertNotIn(raw, masked)

    def test_not_years_or_counts(self):
        masked, found = guard("2026-1234 과제, 1999년, 페이지 1588")
        self.assertEqual(found, {})


class KindTest(unittest.TestCase):
    def test_kinds(self):
        cases = {"a.PDF": "pdf", "b.docx": "docx", "c.xlsx": "xlsx", "d.csv": "csv", "e.txt": "text", "f.md": "text",
                 "카톡_캡처.png": "kakao", "insta_1.png": "insta", "s.png": "shot", "p.jpg": "photo", "p.jpeg": "photo"}
        for name, kind in cases.items():
            self.assertEqual(guess_kind(name), kind, name)

    def test_unsupported(self):
        self.assertIsNone(guess_kind("virus.exe"))
        self.assertIsNone(guess_kind("noext"))


class NormalizeTest(unittest.TestCase):
    def test_full(self):
        a = normalize_analysis({"title": "  ERP 정리 ", "summary": ["a", "", "b", "c", "d"], "category": "study",
                                "tags": ["#ERP", "erp", "SCM", ""], "entities": {"사람": ["김교수"], "기관": "x"},
                                "deadlines": [{"kind": "due", "at": "2026-12-01T23:59", "quote": "월요일까지"},
                                              {"kind": "nope", "at": "2026-12-01"}, {"kind": "exam", "at": "언젠가"}],
                                "text": "OCR"}, fallback_title="file.pdf")
        self.assertEqual(a["title"], "ERP 정리")
        self.assertEqual(a["summary"], ["a", "b", "c"])
        self.assertEqual(a["category"], "study")
        self.assertEqual(a["tags"], ["ERP", "SCM"])
        self.assertEqual(a["entities"], {"사람": ["김교수"]})
        self.assertEqual(a["deadlines"], [{"kind": "due", "at": "2026-12-01T23:59", "quote": "월요일까지"}])
        self.assertEqual(a["text"], "OCR")

    def test_garbage_falls_back(self):
        a = normalize_analysis({"title": "", "summary": "한 줄\n두 줄", "category": "space", "tags": "x"}, fallback_title="memo.txt")
        self.assertEqual(a["title"], "memo.txt")
        self.assertEqual(a["summary"], ["한 줄", "두 줄"])
        self.assertIsNone(a["category"])
        self.assertEqual(a["tags"], [])
        self.assertEqual(set(CATEGORIES), {"study", "team", "work", "design", "life", "travel"})

    def test_long_title_cut(self):
        self.assertEqual(len(normalize_analysis({"title": "가" * 300}, fallback_title="x")["title"]), 80)


class ExtractJsonTest(unittest.TestCase):
    def test_fenced(self):
        self.assertEqual(extract_json('설명\n```json\n{"a": 1}\n```'), {"a": 1})

    def test_plain_with_noise(self):
        self.assertEqual(extract_json('결과: {"a": {"b": "}"}} 끝'), {"a": {"b": "}"}})

    def test_invalid(self):
        with self.assertRaises(AiError):
            extract_json("JSON 없음")


class SearchHelpersTest(unittest.TestCase):
    def test_ranges_case_insensitive(self):
        self.assertEqual(find_ranges("SQL 조인과 sql", "sql"), [(0, 3), (8, 11)])
        self.assertEqual(find_ranges("abc", ""), [])

    def test_terms(self):
        self.assertEqual(split_terms("  정규화  ERD 정규화 "), ["정규화", "ERD"])
        self.assertEqual(split_terms(""), [])


class FakeAiTest(unittest.TestCase):
    def test_markdown_heading_stripped_and_category(self):
        from dmi.adapters.ai_fake import FakeAi
        r = FakeAi().analyze("a.md", "# 오사카 여행\n- 호텔 체크인", None, None)
        self.assertEqual(r["title"], "오사카 여행")
        self.assertEqual(r["category"], "travel")


if __name__ == "__main__":
    unittest.main()
