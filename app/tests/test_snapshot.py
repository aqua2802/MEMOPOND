"""시연용 샘플 연못: 한 번 만들어 저장해 두고, 켤 때마다 복사본을 오늘 날짜에 맞춰 꺼낸다(AI 다시 안 부름)."""
import os
import tempfile
import unittest

from dmi.adapters.ai_fake import FakeAi
from dmi.adapters.blob_store import FileBlobStore
from dmi.adapters.extractors import DefaultExtractor
from dmi.adapters.sqlite_repo import SqliteRepository
from dmi.services import Services
from dmi.snapshot import restore, save, shift_text
from tests.helpers import FixedClock, InlineWorker


def services_at(data_dir, today="2026-12-02"):
    os.makedirs(data_dir, exist_ok=True)
    repo = SqliteRepository(os.path.join(data_dir, "dmi.sqlite3"))
    w = InlineWorker()
    s = Services(repo=repo, blobs=FileBlobStore(os.path.join(data_dir, "originals")), extractor=DefaultExtractor(),
                 ai=FakeAi(today=lambda: today), clock=FixedClock(today + "T09:00:00"), worker=w)
    w.processor = s.processor
    return s


class ShiftTextTest(unittest.TestCase):
    def test_korean_and_slash_dates_move(self):
        self.assertEqual(shift_text("보고서 12월 5일까지, 자료 12/3 18:00", 8, 2026), "보고서 12월 13일까지, 자료 12/11 18:00")
        self.assertEqual(shift_text("12월 30일 마감", 5, 2026), "1월 4일 마감")
        self.assertEqual(shift_text("날짜 없음 3.5학점", 8, 2026), "날짜 없음 3.5학점")
        self.assertEqual(shift_text("12월 5일", 0, 2026), "12월 5일")


class SnapshotTest(unittest.TestCase):
    def test_save_then_restore_on_a_later_day(self):
        with tempfile.TemporaryDirectory() as d:
            demo, snap, again = (os.path.join(d, x) for x in ("demo", "snap", "again"))
            s = services_at(demo)
            job = s.ingest.ingest_text("", "과제 제출 12월 5일까지\n교재 3장")
            iid = s.repo.get_job(job.id).item_id
            s.library.update_item(iid, {"bowl": True})
            s.repo.close()
            save(demo, snap, today="2026-12-02")
            self.assertTrue(os.path.isfile(os.path.join(snap, "dmi.sqlite3")))

            restore(snap, again, today="2026-12-10")            # 8일 뒤 발표 날
            r = services_at(again, today="2026-12-10")
            it = r.repo.get_item(iid)
            self.assertEqual(it.deadlines[0]["at"], "2026-12-13T23:59")   # D-3 그대로
            self.assertTrue(it.bowl)                                       # 어항 등 상태도 그대로
            self.assertIn("12월 13일", "\n".join(t for _, t in r.repo.get_blocks(iid)))
            self.assertTrue(it.created_at.startswith("2026-12-10"))
            self.assertIn(iid, r.search.search("12월 13일")["hits"])          # 검색 색인도 새 날짜로
            self.assertTrue(r.blobs.read(it.blob_path))                    # 원본 파일도 같이
            r.repo.close()

    def test_restore_without_snapshot_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):
                restore(os.path.join(d, "none"), os.path.join(d, "x"))


if __name__ == "__main__":
    unittest.main()


class SaveOverExistingTest(unittest.TestCase):
    def test_save_replaces_old_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            demo, snap = os.path.join(d, "demo"), os.path.join(d, "snap")
            s = services_at(demo)
            s.ingest.ingest_text("", "첫 번째 자료")
            s.repo.close()
            save(demo, snap, today="2026-12-01")
            s = services_at(demo)
            s.ingest.ingest_text("", "두 번째 자료")
            s.repo.close()
            save(demo, snap, today="2026-12-02")              # 옛 저장본 위에 다시
            r = services_at(os.path.join(d, "again"))
            r.repo.close()
            restore(snap, os.path.join(d, "again"), today="2026-12-02")
            r = services_at(os.path.join(d, "again"), today="2026-12-02")
            self.assertEqual(len(r.repo.list_items()), 2)
            self.assertFalse(os.path.exists(snap + ".new"))
            r.repo.close()
