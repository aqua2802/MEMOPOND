"""⏰ AI가 없거나 실패해도 기한 레이더가 동작하도록: 글에서 날짜 규칙으로 기한 뽑기."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import find_deadlines


class FindDeadlinesTest(unittest.TestCase):
    def test_korean_and_slash_dates_with_time(self):
        d = find_deadlines("최종 보고서 12월 6일까지 제출\n발표 자료는 12/3 18:00까지", "2026-12-01")
        self.assertEqual([x["at"] for x in d], ["2026-12-06T23:59", "2026-12-03T18:00"])
        self.assertEqual(d[0]["kind"], "due")
        self.assertIn("최종 보고서", d[0]["quote"])

    def test_exam_kind_next_year_and_relative(self):
        d = find_deadlines("기말 시험 1월 8일 오전 10시", "2026-12-01")
        self.assertEqual((d[0]["kind"], d[0]["at"]), ("exam", "2027-01-08T10:00"))
        self.assertEqual(find_deadlines("내일까지 반납", "2026-12-01")[0]["at"], "2026-12-02T23:59")
        self.assertEqual(find_deadlines("과제 D-3", "2026-12-01")[0]["at"], "2026-12-04T23:59")
        self.assertEqual(find_deadlines("그냥 메모", "2026-12-01"), [])

    def test_fake_ai_returns_deadlines(self):
        r = FakeAi(today=lambda: "2026-12-01").analyze("공지.md", "회식 장소 투표 12월 2일까지", None, None)
        self.assertEqual(r["deadlines"][0]["at"], "2026-12-02T23:59")


if __name__ == "__main__":
    unittest.main()
