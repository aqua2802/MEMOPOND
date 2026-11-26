"""시연 안정성: Claude가 실패해도(로그인 풀림·시간 초과·브리지 꺼짐) 규칙 정리로 대신해 자료가 끝까지 처리된다."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.adapters.ai_fallback import FallbackAi
from dmi.domain import AiError
from tests.helpers import make_services


class Broken:
    name = "claude-cli"

    def __init__(self):
        self.calls = 0

    def analyze(self, name, text, image, image_ext, extra_categories=None):
        self.calls += 1
        raise AiError("Claude Code에 로그인되어 있지 않아요")

    def health(self):
        return False


class Good(Broken):
    def analyze(self, name, text, image, image_ext, extra_categories=None):
        self.calls += 1
        return {"title": "진짜 AI", "summary": ["a"], "category": "study", "tags": [], "deadlines": []}


class FallbackTest(unittest.TestCase):
    def test_uses_rules_when_ai_fails_and_job_finishes(self):
        ai = FallbackAi(Broken(), FakeAi(today=lambda: "2026-12-01"))
        s = make_services(ai=ai)
        job = s.ingest.ingest_text(title="", text="알고리즘 과제 12월 3일까지 제출")
        job = s.repo.get_job(job.id)
        self.assertEqual(job.state, "done")
        it = s.repo.get_item(job.item_id)
        self.assertEqual(it.deadlines[0]["at"], "2026-12-03T23:59")
        self.assertEqual(ai.last_error, "Claude Code에 로그인되어 있지 않아요")
        self.assertFalse(ai.health())

    def test_uses_primary_when_it_works(self):
        p = Good()
        ai = FallbackAi(p, FakeAi())
        r = ai.analyze("a.md", "x", None, None, extra_categories=[("c1", "캡스톤")])
        self.assertEqual(r["title"], "진짜 AI")
        self.assertEqual(ai.name, "claude-cli")
        self.assertIsNone(ai.last_error)

    def test_skips_primary_for_a_while_after_failure(self):
        p = Broken()
        t = [0.0]
        ai = FallbackAi(p, FakeAi(), cooldown=60, now=lambda: t[0])
        ai.analyze("a.md", "x", None, None)
        ai.analyze("b.md", "y", None, None)          # 방금 실패했으니 바로 규칙으로(시연 중 기다리지 않게)
        self.assertEqual(p.calls, 1)
        t[0] = 61
        ai.analyze("c.md", "z", None, None)
        self.assertEqual(p.calls, 2)


if __name__ == "__main__":
    unittest.main()
