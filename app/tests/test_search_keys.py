"""4번째 보관 형태 '검색용 정보': 본문에 없는 비슷한 말·상위 개념·영어 표현(검색 단서)을 색인 → 비슷한 뜻으로도 찾힌다."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import normalize_analysis, related_keys
from tests.helpers import make_services


class KeysTest(unittest.TestCase):
    def test_normalize_keys(self):
        a = normalize_analysis({"keys": ["시험", " exam ", "시험", "", 3, "Bayes decision theory minimum error rate"]}, "t")
        self.assertEqual(a["keys"], ["시험", "exam", "Bayes decision theory minimum"])   # 길면 단어 단위로 자름
        self.assertEqual(normalize_analysis({}, "t")["keys"], [])

    def test_rule_keys_without_ai(self):
        self.assertIn("시험", related_keys("컴퓨터네트워크 기말 범위 안내"))
        self.assertIn("돈", related_keys("관리비 고지서 납부"))
        self.assertNotIn("시험", related_keys("시험 일정"))     # 본문에 이미 있는 말은 단서로 안 넣음
        r = FakeAi(today=lambda: "2026-12-01").analyze("a.md", "기말 범위 안내", None, None)
        self.assertIn("시험", r["keys"])

    def test_search_finds_by_similar_meaning(self):
        s = make_services()
        job = s.ingest.ingest_text("", "컴퓨터네트워크 기말 범위 안내\n4장 ~ 6장")
        iid = s.repo.get_job(job.id).item_id
        self.assertIn("시험", s.repo.get_item(iid).keys)
        hit = s.search.search("시험")["hits"][iid]
        self.assertEqual(hit["blocks"][0]["field"], "keys")


if __name__ == "__main__":
    unittest.main()
