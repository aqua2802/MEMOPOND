"""🎓 시간표 사진을 그냥 연못에 넣어도: AI가 시간표인 걸 알아보고 → 학업 모드 자동 설정 → 기존 자료에 과목·주차(학사모)."""
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import semester_start
from tests.helpers import make_services

PNG = b"\x89PNG\r\n\x1a\nfake"


class TimetableAi(FakeAi):
    def __init__(self, flag=True, courses=None, text=""):
        super().__init__(today=lambda: "2026-11-25")
        self.flag, self.courses, self.text = flag, courses, text

    def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
        if image is None:
            return super().analyze(name, text, image, image_ext)
        r = {"title": "2026-2학기 시간표", "summary": ["수업 시간표"], "category": "study", "text": self.text, "timetable": self.flag}
        if self.courses is not None:
            r["timetable_courses"] = self.courses
        return r


def add_text(s, text):
    job = s.ingest.ingest_text("", text)
    return s.repo.get_job(job.id).item_id


class TimetableDropTest(unittest.TestCase):
    def test_semester_start(self):
        self.assertEqual(semester_start("2026-11-25"), "2026-09-01")
        self.assertEqual(semester_start("2027-01-10"), "2026-09-01")
        self.assertEqual(semester_start("2027-04-02"), "2027-03-02")

    def test_dropped_timetable_sets_study_and_caps(self):
        s = make_services(ai=TimetableAi(courses=["패턴인식", "네트워크보안", "게임의역사"]))
        note = add_text(s, "패턴인식 7주차 강의노트\n베이즈 결정 이론")
        job = s.ingest.ingest_file("image.jpg", PNG)
        st = s.study.get()
        self.assertEqual([c["name"] for c in st["courses"]], ["패턴인식", "네트워크보안", "게임의역사"])
        self.assertEqual(st["semesterStart"], "2026-09-01")
        self.assertEqual((s.repo.get_item(note).course, s.repo.get_item(note).week), ("패턴인식", 7))   # 이미 있던 자료에 학사모
        tt = s.repo.get_item(s.repo.get_job(job.id).item_id)
        self.assertEqual(tt.role, "timetable")
        self.assertIsNone(tt.course)                                      # 시간표 사진 자체는 과목 없음

    def test_filename_rule_when_ai_flag_missing(self):
        s = make_services(ai=TimetableAi(flag=False, text="화 10:00 패턴인식 공학관 401호\n수 생성형AI와 서비스개발"))
        s.ingest.ingest_file("내_시간표_2026_2학기.jpg", PNG)
        self.assertEqual([c["name"] for c in s.study.get()["courses"]], ["패턴인식", "생성형AI와 서비스개발"])

    def test_ordinary_photo_is_not_timetable(self):
        s = make_services(ai=TimetableAi(flag=False, text="오사카 숙소 예약 확인"))
        job = s.ingest.ingest_file("숙소.jpg", PNG)
        self.assertEqual(s.study.get()["courses"], [])
        self.assertEqual(s.repo.get_item(s.repo.get_job(job.id).item_id).role, "")

    def test_keeps_existing_semester_start(self):
        s = make_services(ai=TimetableAi(courses=["패턴인식", "게임의역사"]))
        s.study.set({"semesterStart": "2026-09-07", "courses": ["옛과목"]})
        s.ingest.ingest_file("image.jpg", PNG)
        st = s.study.get()
        self.assertEqual((st["semesterStart"], [c["name"] for c in st["courses"]]), ("2026-09-07", ["패턴인식", "게임의역사"]))


if __name__ == "__main__":
    unittest.main()
