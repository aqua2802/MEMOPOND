"""📝 저장 자료로 새 문서: 고른 자료를 일자별(주차·날짜)로 묶은 정리 글 → AI가 다듬기(실패하면 규칙 초안) → .md·PDF."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import AiError
from tests.helpers import FixedClock, make_services


def add(s, text, at=None):
    if at:
        s.clock.value = at
    job = s.ingest.ingest_text("", text)
    return s.repo.get_job(job.id).item_id


class ComposeAi(FakeAi):
    def __init__(self, result=None, fail=False):
        super().__init__(today=lambda: "2026-12-02")
        self.result, self.fail, self.got = result, fail, None

    def compose(self, title, draft):
        self.got = (title, draft)
        if self.fail:
            raise AiError("로그인되어 있지 않아요")
        return self.result


class ComposeTest(unittest.TestCase):
    def test_group_by_week_for_study_notes(self):
        s = make_services()
        s.study.set({"semesterStart": "2026-09-01", "courses": ["패턴인식"]})
        b = add(s, "패턴인식 9주차 강의노트\nSVM 마진 최대화")
        a = add(s, "패턴인식 7주차 강의노트\n베이즈 결정 이론")
        doc = s.docs.compose([b, a], use_ai=False)
        heads = [x["h"] for x in doc["secs"]]
        self.assertEqual(heads[0], "한눈에")
        self.assertEqual(heads[1:], ["7주차", "9주차"])          # 주차 순
        self.assertIn("패턴인식 7주차 강의노트", doc["md"])
        self.assertFalse(doc["ai"])

    def test_group_by_date_otherwise(self):
        s = make_services()
        x = add(s, "카페 알바 근무표\n월·수 저녁", at="2026-12-03T10:00:00")
        y = add(s, "동아리 회비 정리\n1인 35,000원", at="2026-12-01T10:00:00")
        doc = s.docs.compose([x, y], title="이번 주 정리", use_ai=False)
        self.assertEqual(doc["title"], "이번 주 정리")
        self.assertEqual([h["h"] for h in doc["secs"][1:]], ["12월 1일(화)", "12월 3일(목)"])   # 날짜 순
        self.assertTrue(doc["md"].startswith("# 이번 주 정리"))

    def test_ai_polishes_when_valid(self):
        ai = ComposeAi({"title": "다듬은 제목", "secs": [{"h": "한눈에", "lines": ["요약 한 줄"]}, {"h": "12월 2일(수)", "lines": ["다듬은 글"]}]})
        s = make_services(ai=ai)
        i = add(s, "회의록\n역할 분담")
        doc = s.docs.compose([i])
        self.assertTrue(doc["ai"])
        self.assertEqual(doc["title"], "다듬은 제목")
        self.assertIn("회의록", ai.got[1])                         # AI에는 규칙 초안을 넘김
        self.assertIn("## 12월 2일(수)", doc["md"])

    def test_falls_back_to_draft(self):
        for ai in (ComposeAi(fail=True), ComposeAi({"secs": "엉터리"}), FakeAi()):
            s = make_services(ai=ai)
            i = add(s, "회의록\n역할 분담")
            doc = s.docs.compose([i])
            self.assertFalse(doc["ai"])
            self.assertEqual(doc["count"], 1)

    def test_needs_items(self):
        s = make_services()
        with self.assertRaises(ValueError):
            s.docs.compose([])


class BridgeComposeTest(unittest.TestCase):
    def test_compose_through_bridge(self):
        import threading
        from bridge.claude_bridge import make_server
        from dmi.adapters.ai_claude import ClaudeBridgeAi
        srv = make_server("127.0.0.1", 0, "tok", ComposeAi({"title": "t", "secs": [{"h": "한눈에", "lines": ["a"]}]}))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}"
            self.assertEqual(ClaudeBridgeAi(url, "tok").compose("제목", "초안")["title"], "t")
            with self.assertRaises(AiError):
                ClaudeBridgeAi(url, "wrong").compose("제목", "초안")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
