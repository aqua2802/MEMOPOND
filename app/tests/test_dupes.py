"""같은 자료를 또 넣으면: 바로 버리지 않고 '확인 대기'(물속에서는 알)로 두고 물어본다 → 그래도 넣기 / 버리기."""
import unittest

from tests.helpers import make_docx, make_services


class DupeTest(unittest.TestCase):
    def setUp(self):
        self.s = make_services()
        self.data = make_docx(["자기소개서 초안", "지원 동기"])
        self.j1 = self.s.ingest.ingest_file("자소서.docx", self.data)

    def test_same_file_waits_for_decision(self):
        j2 = self.s.ingest.ingest_file("자소서.docx", self.data)
        self.assertTrue(j2.dupe)
        self.assertEqual(j2.state, "ask")
        self.assertEqual(j2.item_id, self.s.repo.get_job(self.j1.id).item_id)   # 이미 있는 자료를 가리킴
        self.assertEqual(len(self.s.repo.list_items()), 1)
        self.assertEqual(self.s.repo.jobs_to_resume(), [])                        # 처리 대기열에는 안 들어감

    def test_keep_creates_second_item(self):
        j2 = self.s.ingest.ingest_file("자소서.docx", self.data)
        new = self.s.jobs.keep(j2.id)
        self.assertFalse(new.dupe)
        self.assertEqual(self.s.repo.get_job(new.id).state, "done")
        self.assertEqual(len(self.s.repo.list_items()), 2)
        self.assertEqual(self.s.repo.get_job(j2.id).state, "done")
        with self.assertRaises(ValueError):
            self.s.jobs.keep(j2.id)                                                # 한 번 정하면 끝

    def test_dismiss_keeps_one(self):
        j2 = self.s.ingest.ingest_file("자소서 복사본.docx", self.data)
        self.s.jobs.dismiss(j2.id)
        self.assertEqual(self.s.repo.get_job(j2.id).state, "done")
        self.assertEqual(len(self.s.repo.list_items()), 1)
        with self.assertRaises(ValueError):
            self.s.jobs.dismiss(self.j1.id)                                        # 중복이 아닌 작업은 안 됨

    def test_same_memo_text_is_also_asked(self):
        self.s.ingest.ingest_text("", "도서관 책 반납 12월 2일까지")
        j = self.s.ingest.ingest_text("", "도서관 책 반납 12월 2일까지")
        self.assertEqual((j.dupe, j.state), (True, "ask"))


if __name__ == "__main__":
    unittest.main()
