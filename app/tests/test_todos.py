"""💬 카톡 스샷·단톡 공지 → 할 일 제안 → 고른 것만 할 일(기한 있는 자료)로."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import normalize_analysis
from tests.helpers import make_services

NOTICE = "[캡스톤 공지]\n최종 보고서 12월 6일까지 제출\n발표 자료는 12/3까지 공유 폴더에\n회식 장소 투표 12/2까지"


def add_text(s, text, title=""):
    job = s.ingest.ingest_text(title=title, text=text)
    return s.repo.get_item(s.repo.get_job(job.id).item_id)


class TodoTest(unittest.TestCase):
    def setUp(self):
        self.s = make_services(ai=FakeAi(today=lambda: "2026-12-01"))

    def test_notice_gets_todo_suggestions(self):
        it = add_text(self.s, NOTICE)
        self.assertEqual([t["title"] for t in it.todos], ["최종 보고서 제출", "발표 자료는 공유 폴더에", "회식 장소 투표"])
        self.assertEqual(it.todos[0]["at"], "2026-12-06T23:59")
        self.assertTrue(all(t["status"] == "suggested" for t in it.todos))

    def test_plain_memo_has_no_todos(self):
        self.assertEqual(add_text(self.s, "도서관 책 12월 2일까지 반납").todos, [])

    def test_approve_creates_items_with_kept_deadline(self):
        src = add_text(self.s, NOTICE)
        res = self.s.todos.approve(src.id, [0, 2])
        self.assertEqual(len(res["jobs"]), 2)
        src = self.s.repo.get_item(src.id)
        self.assertEqual([t["status"] for t in src.todos], ["approved", "dismissed", "approved"])
        new = self.s.repo.get_item(src.todos[0]["itemId"])
        self.assertEqual(new.title, "최종 보고서 제출")
        self.assertEqual([(d["at"], d["status"]) for d in new.deadlines if d["status"] == "approved"], [("2026-12-06T23:59", "approved")])
        self.assertEqual(new.category, src.category)          # 원래 공지와 같은 연못
        self.assertEqual(new.todos, [])                       # 할 일 자료가 또 할 일을 제안하지 않음
        with self.assertRaises(ValueError):
            self.s.todos.approve(src.id, [1])                # 이미 정한 제안은 다시 못 함

    def test_reanalyze_keeps_approved_deadlines(self):
        src = add_text(self.s, NOTICE)
        self.s.todos.approve(src.id, [0])
        new_id = self.s.repo.get_item(src.id).todos[0]["itemId"]
        self.s.processor.reanalyze(new_id)
        self.assertIn("approved", [d["status"] for d in self.s.repo.get_item(new_id).deadlines])

    def test_normalize_todos(self):
        a = normalize_analysis({"todos": [{"title": "보고서", "at": "2026-12-06T23:59", "quote": "q"}, {"title": "", "at": "x"}, "bad"]}, "t")
        self.assertEqual(a["todos"], [{"title": "보고서", "at": "2026-12-06T23:59", "quote": "q"}])


if __name__ == "__main__":
    unittest.main()
