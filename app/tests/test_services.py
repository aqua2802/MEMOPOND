import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.domain import AiError, NotFound, STAGE_AI, STAGE_DONE, STAGE_EXTRACT
from tests.helpers import make_docx, make_services


class RecordingAi(FakeAi):
    def __init__(self, fail_times=0, result=None):
        super().__init__()
        self.fail_times, self.calls, self.result = fail_times, [], result

    def analyze(self, name, text, image, image_ext):
        self.calls.append(text)
        if self.fail_times:
            self.fail_times -= 1
            raise AiError("AI 브리지에 연결할 수 없어요")
        return self.result or super().analyze(name, text, image, image_ext)


class IngestAndProcessTest(unittest.TestCase):
    def test_text_flow_done_with_analysis_and_search(self):
        s = make_services()
        job = s.ingest.ingest_text(title="", text="데이터베이스 정규화 정리\n2NF 부분 종속 제거", memo="시험 대비")
        job = s.repo.get_job(job.id)
        self.assertEqual((job.state, job.stage), ("done", STAGE_DONE))
        it = s.repo.get_item(job.item_id)
        self.assertEqual(it.title, "데이터베이스 정규화 정리")
        self.assertEqual(it.source, "직접 작성")
        self.assertEqual(it.memo, "시험 대비")
        self.assertTrue(it.summary)
        res = s.search.search("부분 종속")
        self.assertIn(it.id, res["hits"])
        self.assertEqual(s.search.search("시험")["hits"][it.id]["blocks"][0]["field"], "memo")

    def test_guard_masks_before_ai_and_records_findings(self):
        ai = RecordingAi()
        s = make_services(ai=ai)
        job = s.ingest.ingest_file("팀 연락처.txt", "민호 010-1234-5678 학번 2021123456".encode(), memo="")
        self.assertNotIn("010-1234-5678", ai.calls[0])
        self.assertIn("[전화번호]", ai.calls[0])
        it = s.repo.get_item(s.repo.get_job(job.id).item_id)
        self.assertEqual(it.guard, {"전화번호": 1, "학번": 1})
        # 원문 블록(내 PC 안)은 그대로 → 내가 검색하면 찾힌다
        self.assertIn(it.id, s.search.search("010-1234")["hits"])

    def test_ai_failure_keeps_keyword_search_then_retry_succeeds(self):
        ai = RecordingAi(fail_times=1)
        s = make_services(ai=ai)
        job = s.repo.get_job(s.ingest.ingest_file("회의록.md", "다음 회의 안건: 예산".encode(), memo="").id)
        self.assertEqual((job.state, job.stage), ("fail", STAGE_AI))
        self.assertIn("AI", job.error)
        self.assertIn(job.item_id, s.search.search("예산")["hits"])  # NFR-04
        job = s.jobs.retry(job.id)
        self.assertEqual((job.state, job.stage, job.tries), ("done", STAGE_DONE, 2))

    def test_extract_failure_and_retry_needs_new_stage(self):
        s = make_services()
        job = s.repo.get_job(s.ingest.ingest_file("깨진.docx", b"broken", memo="").id)
        self.assertEqual((job.state, job.stage), ("fail", STAGE_EXTRACT))
        self.assertTrue(job.error)
        with self.assertRaises(ValueError):
            s.jobs.retry(s.ingest.ingest_text("", "정상", "").id)  # 실패하지 않은 작업은 다시 시도 불가

    def test_docx_and_dupe(self):
        s = make_services()
        data = make_docx(["자기소개서 초안", "지원 동기"])
        j1 = s.ingest.ingest_file("자소서.docx", data, memo="")
        j2 = s.ingest.ingest_file("자소서 복사본.docx", data, memo="")
        self.assertTrue(j2.dupe)
        self.assertEqual(j2.item_id, s.repo.get_job(j1.id).item_id)
        self.assertEqual(len(s.repo.list_items()), 1)

    def test_validation(self):
        s = make_services()
        for name, data in [("a.exe", b"x"), ("a.txt", b""), ("", b"x")]:
            with self.assertRaises(ValueError, msg=name):
                s.ingest.ingest_file(name, data, memo="")
        with self.assertRaises(ValueError):
            s.ingest.ingest_text("제목", "   ", "")
        with self.assertRaises(ValueError):
            s.ingest.ingest_file("big.txt", b"x" * (s.ingest.max_bytes + 1), memo="")

    def test_resume_requeues_running_jobs(self):
        s = make_services()
        job = s.ingest.ingest_text("", "재시작 테스트", "")
        j = s.repo.get_job(job.id)
        j.state, j.stage = "run", STAGE_AI
        s.repo.save_job(j)
        self.assertEqual([x.id for x in s.repo.jobs_to_resume()], [job.id])


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.ai = RecordingAi(result={"title": "AI 제목", "summary": ["AI 요약"], "category": "study", "tags": ["AI태그"]})
        self.s = make_services(ai=self.ai)
        job = self.s.ingest.ingest_text("", "원문 내용 첫 줄", "")
        self.id = self.s.repo.get_job(job.id).item_id

    def test_edit_marks_fields_and_ai_does_not_overwrite(self):
        it = self.s.library.update_item(self.id, {"title": "내 제목", "tags": ["내태그"], "summary": ["AI 요약"], "cat": "team"})
        self.assertEqual(sorted(it.edited), ["cat", "tags", "title"])
        self.assertEqual(it.category, "team")
        self.assertIn(self.id, self.s.search.search("내태그")["hits"])
        # AI 다시 돌려도 직접 고친 값은 유지
        self.s.processor.reanalyze(self.id)
        it = self.s.repo.get_item(self.id)
        self.assertEqual((it.title, it.tags, it.category), ("내 제목", ["내태그"], "team"))

    def test_update_validation(self):
        with self.assertRaises(ValueError):
            self.s.library.update_item(self.id, {"cat": "우주"})
        with self.assertRaises(ValueError):
            self.s.library.update_item(self.id, {"title": "   "})
        with self.assertRaises(NotFound):
            self.s.library.update_item("nope", {"title": "x"})

    def test_notes_crud_and_search(self):
        n = self.s.library.add_note(self.id, "  교수님께 질문  ")
        self.assertEqual(n.text, "교수님께 질문")
        self.assertIn(self.id, self.s.search.search("질문")["hits"])
        n2 = self.s.library.update_note(n.id, "조교님께 질문")
        self.assertEqual(n2.updated_at, "2026-11-25T09:00:00")
        self.assertNotIn(self.id, self.s.search.search("교수님")["hits"])
        self.s.library.delete_note(n.id)
        self.assertNotIn(self.id, self.s.search.search("조교님")["hits"])
        with self.assertRaises(ValueError):
            self.s.library.add_note(self.id, "  ")
        with self.assertRaises(NotFound):
            self.s.library.update_note("none", "x")

    def test_blocks_edit_reindexes_and_delete(self):
        self.s.library.update_blocks(self.id, [["1줄", "오탈자 고친 문장"]])
        self.assertIn(self.id, self.s.search.search("고친 문장")["hits"])
        self.assertNotIn(self.id, self.s.search.search("원문")["hits"])
        self.s.library.delete_item(self.id)
        self.assertEqual(self.s.search.search("고친")["hits"], {})
        with self.assertRaises(NotFound):
            self.s.library.get(self.id)


class SearchTest(unittest.TestCase):
    def test_ranking_and_ranges(self):
        s = make_services(ai=RecordingAi(result={"title": "SQL 조인 정리", "tags": ["SQL"]}))
        a = s.repo.get_job(s.ingest.ingest_text("", "LEFT JOIN 예시 sql 문장", "").id).item_id
        s2 = s.ingest.ingest_file("other.txt", "본문 어딘가에 SQL 한 번".encode(), memo="")
        b = s.repo.get_job(s2.id).item_id
        res = s.search.search("SQL")
        self.assertEqual(res["key"], "SQL")
        self.assertGreater(res["hits"][a]["score"], 0)
        blk = res["hits"][b]["blocks"][0]
        self.assertEqual(blk["text"][blk["ranges"][0][0]:blk["ranges"][0][1]], "SQL")
        self.assertEqual(s.search.search("   ")["hits"], {})

    def test_all_terms_reported(self):
        s = make_services()
        a = s.repo.get_job(s.ingest.ingest_text("", "정규화와 조인", "").id).item_id
        h = s.search.search("정규화 조인 없는말")["hits"][a]
        self.assertEqual(sorted(h["terms"]), ["정규화", "조인"])


if __name__ == "__main__":
    unittest.main()
