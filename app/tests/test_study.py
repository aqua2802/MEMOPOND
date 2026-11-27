"""🎓 학업 모드: 시간표 → 과목·주차 자동 분류, 빈 주차, 시험 대비 요약."""
import unittest

from dmi.domain import course_of, parse_timetable, week_of
from tests.helpers import make_services


def add_text(s, text, title=""):
    job = s.ingest.ingest_text(title=title, text=text)
    return s.repo.get_item(s.repo.get_job(job.id).item_id)


class DomainTest(unittest.TestCase):
    def test_parse_timetable_lines(self):
        txt = "월 09:00-10:30 운영체제 (공학관 301)\n화 13:00 데이터베이스\n수 알고리즘 B동 204호\n목 10:30 운영체제\n금 선형대수"
        self.assertEqual(parse_timetable(txt), ["운영체제", "데이터베이스", "알고리즘", "선형대수"])
        self.assertEqual(parse_timetable("운영체제, 컴퓨터네트워크"), ["운영체제", "컴퓨터네트워크"])
        self.assertEqual(parse_timetable("데이터베이스\n김민수 교수\n화 13:00 데이터베이스 김민수 교수님"), ["데이터베이스"])
        self.assertEqual(parse_timetable("데이터베이스 김민수 교수"), ["데이터베이스"])
        self.assertEqual(parse_timetable("2학기 시간표\n시간 월 화 수\n교시 과목 강의실\n09:00 운영체제"), ["운영체제"])   # 표 머리글은 버림
        self.assertEqual(parse_timetable("요일: 월 화 수\n시간: 9 10 11\n패턴인식\n게임의역사,"), ["패턴인식", "게임의역사"])   # 쌍점 붙은 머리글도

    def test_course_of_prefers_longest_and_ignores_spaces(self):
        courses = ["네트워크", "컴퓨터네트워크", "운영체제"]
        self.assertEqual(course_of("컴퓨터 네트워크 기말 범위", courses), "컴퓨터네트워크")
        self.assertEqual(course_of("운영체제 7주차", courses), "운영체제")
        self.assertIsNone(course_of("동아리 회비", courses))

    def test_week_from_text_or_date(self):
        self.assertEqual(week_of("7주차 가상 메모리", "2026-11-25T09:00:00", "2026-09-01"), 7)
        self.assertEqual(week_of("가상 메모리", "2026-09-15T09:00:00", "2026-09-01"), 3)
        self.assertIsNone(week_of("가상 메모리", "2026-08-01T09:00:00", "2026-09-01"))
        self.assertIsNone(week_of("가상 메모리", "2026-11-25T09:00:00", None))


class StudyServiceTest(unittest.TestCase):
    def setUp(self):
        self.s = make_services()   # 시계: 2026-11-25
        self.s.study.set({"semesterStart": "2026-09-01", "courses": ["운영체제", "데이터베이스"]})

    def test_settings_roundtrip_and_now_week(self):
        st = self.s.study.get()
        self.assertEqual([c["name"] for c in st["courses"]], ["운영체제", "데이터베이스"])
        self.assertTrue(all(c["color"].startswith("#") for c in st["courses"]))
        self.assertEqual(st["nowWeek"], 13)
        with self.assertRaises(ValueError):
            self.s.study.set({"semesterStart": "어제", "courses": []})

    def test_new_item_gets_course_and_week(self):
        it = add_text(self.s, "운영체제 7주차 강의노트\n페이지 폴트")
        self.assertEqual((it.course, it.week), ("운영체제", 7))
        self.assertEqual(it.category, "study")

    def test_non_study_item_uses_first_line_too(self):
        from dmi.domain import Item, apply_study
        it = Item(id="i1", kind="text", title="생성형AI·서비스개발 팀 프로젝트 기획서", original_name="a.md", blob_path="x", sha256="s",
                  size=1, created_at="2026-12-02T09:00:00", category="team")
        st = {"semesterStart": "2026-09-01", "courses": [{"name": "생성형AI와 서비스개발"}]}
        apply_study(it, "생성형AI와 서비스개발 팀 프로젝트 기획서\n주제: 웹서비스", st)   # 본문 첫 줄 = 내가 쓴 원래 제목
        self.assertEqual(it.course, "생성형AI와 서비스개발")

    def test_non_study_item_needs_course_in_title(self):
        it = add_text(self.s, "도서관 책 반납\n운영체제 교재 오늘까지 반납")
        self.assertIsNone(it.course)
        it2 = add_text(self.s, "운영체제 팀플 회의록\n조원 역할")
        self.assertEqual(it2.course, "운영체제")

    def test_setting_timetable_reclassifies_existing_but_keeps_manual(self):
        s = make_services()
        a = add_text(s, "데이터베이스 정규화 3NF")
        b = add_text(s, "데이터베이스 ERD 과제")
        s.library.update_item(b.id, {"course": "직접과목"})
        s.study.set({"semesterStart": "2026-09-01", "courses": ["데이터베이스"]})
        self.assertEqual(s.repo.get_item(a.id).course, "데이터베이스")
        self.assertEqual(s.repo.get_item(a.id).week, 13)        # 본문에 주차가 없으면 넣은 날짜로
        self.assertEqual(s.repo.get_item(b.id).course, "직접과목")

    def test_overview_shows_missing_weeks(self):
        add_text(self.s, "운영체제 1주차 소개")
        add_text(self.s, "운영체제 3주차 프로세스")
        ov = {c["name"]: c for c in self.s.study.overview()["courses"]}
        os_ = ov["운영체제"]
        self.assertEqual(sorted(int(w) for w in os_["weeks"]), [1, 3])
        self.assertIn(2, os_["missing"])
        self.assertNotIn(1, os_["missing"])
        self.assertEqual(max(os_["missing"]), 13)
        self.assertEqual(ov["데이터베이스"]["count"], 0)

    def test_exam_note_orders_by_week_and_lists_gaps(self):
        add_text(self.s, "운영체제 3주차 프로세스와 스레드")
        add_text(self.s, "운영체제 1주차 운영체제 소개")
        n = self.s.study.exam_note("운영체제")
        self.assertEqual(n["title"], "운영체제 시험 대비 요약")
        heads = [x["h"] for x in n["secs"]]
        self.assertTrue(heads[1].startswith("1주차"))
        self.assertTrue(heads[2].startswith("3주차"))
        gap = next(x for x in n["secs"] if x["h"] == "빈 주차")
        self.assertIn("2", gap["lines"][0])
        self.assertIn("# 운영체제 시험 대비 요약", n["md"])
        with self.assertRaises(ValueError):
            self.s.study.exam_note("없는과목")


if __name__ == "__main__":
    unittest.main()


class StudyAiTest(unittest.TestCase):
    """진짜 AI가 있을 때: 과목 이름이 본문에 없어도 AI가 고른 과목, 시간표 사진 → 과목."""

    def test_ai_course_used_when_rules_find_nothing(self):
        from dmi.adapters.ai_fake import FakeAi

        class CourseAi(FakeAi):
            def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
                self.courses = courses
                r = super().analyze(name, text, image, image_ext)
                r.update(category="study", course="운영체제" if "페이지" in text else "없는과목")
                return r
        ai = CourseAi()
        s = make_services(ai=ai)
        s.study.set({"semesterStart": "2026-09-01", "courses": ["운영체제", "데이터베이스"]})
        it = add_text(s, "페이지 교체 LRU 정리")
        self.assertEqual(ai.courses, ["운영체제", "데이터베이스"])
        self.assertEqual((it.course, it.week), ("운영체제", 13))
        self.assertIsNone(add_text(s, "정체불명 메모 정리").course)      # 시간표에 없는 과목은 버림

    def test_courses_from_timetable_photo(self):
        from dmi.adapters.ai_fake import FakeAi

        class ReadAi(FakeAi):
            def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
                assert image == b"PNG"
                return {"title": "시간표", "text": "월 화 수\n09:00 운영체제 공학관301\n10:30 데이터베이스 김교수\n13:00 운영체제"}
        s = make_services(ai=ReadAi())
        self.assertEqual(s.study.courses_from_image(b"PNG", "시간표.png"), ["운영체제", "데이터베이스"])

    def test_photo_without_ai_explains(self):
        s = make_services()
        with self.assertRaises(ValueError):
            s.study.courses_from_image(b"PNG", "시간표.png")
