"""연못 화면 연결에 필요한 기능: 어항 보관(DB 저장), 사용자 카테고리(새 연못), 첫 화면 이동."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import normalize_analysis
from tests.helpers import make_services


def add_text(s, text, title=""):
    job = s.ingest.ingest_text(title=title, text=text)
    return s.repo.get_item(s.repo.get_job(job.id).item_id)


class BowlTest(unittest.TestCase):
    def test_bowl_is_saved_and_not_marked_as_edit(self):
        s = make_services()
        it = add_text(s, "캡스톤 중간발표 자료")
        self.assertFalse(it.bowl)
        s.library.update_item(it.id, {"bowl": True})
        again = s.repo.get_item(it.id)
        self.assertTrue(again.bowl)
        self.assertNotIn("bowl", again.edited)
        s.library.update_item(it.id, {"bowl": False})
        self.assertFalse(s.repo.get_item(it.id).bowl)

    def test_bowl_holds_at_most_five(self):
        s = make_services()
        items = [add_text(s, f"자료 {i}번 고유내용") for i in range(6)]
        for it in items[:5]:
            s.library.update_item(it.id, {"bowl": True})
        with self.assertRaises(ValueError):
            s.library.update_item(items[5].id, {"bowl": True})


class CategoryTest(unittest.TestCase):
    def test_builtin_and_custom_categories(self):
        s = make_services()
        keys = [c["key"] for c in s.categories.list()]
        self.assertEqual(keys[:6], ["study", "team", "work", "design", "life", "travel"])
        c = s.categories.add("캡스톤")
        self.assertTrue(c["key"].startswith("c"))
        self.assertEqual(c["name"], "캡스톤")
        self.assertTrue(c["color"].startswith("#"))
        self.assertIn(c["key"], [x["key"] for x in s.categories.list()])
        with self.assertRaises(ValueError):
            s.categories.add("  ")
        with self.assertRaises(ValueError):
            s.categories.add("캡스톤")   # 같은 이름은 한 번만

    def test_move_item_to_custom_category(self):
        s = make_services()
        c = s.categories.add("캡스톤")
        it = add_text(s, "아무 내용 메모")
        s.library.update_item(it.id, {"cat": c["key"]})
        self.assertEqual(s.repo.get_item(it.id).category, c["key"])
        with self.assertRaises(ValueError):
            s.library.update_item(it.id, {"cat": "nope"})

    def test_ai_receives_custom_categories_and_may_choose_them(self):
        s = make_services()
        c = s.categories.add("캡스톤")
        it = add_text(s, "캡스톤 최종 보고서 초안")
        self.assertEqual(it.category, c["key"])   # 가짜 AI는 이름이 본문에 있으면 그 연못으로

    def test_normalize_accepts_only_allowed_categories(self):
        a = normalize_analysis({"category": "c123"}, "t", categories=("study", "c123"))
        self.assertEqual(a["category"], "c123")
        self.assertIsNone(normalize_analysis({"category": "c999"}, "t", categories=("study", "c123"))["category"])
        self.assertIsNone(normalize_analysis({"category": "c123"}, "t")["category"])


class RecordingCatAi(FakeAi):
    def __init__(self):
        super().__init__()
        self.extra = None

    def analyze(self, name, text, image, image_ext, extra_categories=None):
        self.extra = extra_categories
        return super().analyze(name, text, image, image_ext, extra_categories)


class AiPortTest(unittest.TestCase):
    def test_processor_passes_custom_categories_to_ai(self):
        ai = RecordingCatAi()
        s = make_services(ai=ai)
        c = s.categories.add("동아리 공연")
        add_text(s, "공연 연습 일정")
        self.assertEqual(ai.extra, [(c["key"], "동아리 공연")])


if __name__ == "__main__":
    unittest.main()
