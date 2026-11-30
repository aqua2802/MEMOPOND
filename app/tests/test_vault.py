"""🛡 잠금 보관함: 잠근 자료는 PIN을 넣기 전까지 내용·원본·검색에서 숨긴다."""
import unittest

from dmi.adapters.http_api import Api
from dmi.services import VaultService
from tests.helpers import make_services


def add_text(s, text):
    job = s.ingest.ingest_text(title="", text=text)
    return s.repo.get_item(s.repo.get_job(job.id).item_id)


class Tick:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class VaultTest(unittest.TestCase):
    def setUp(self):
        self.s = make_services()
        self.tick = Tick()
        self.s.vault = VaultService(self.s.repo, now=self.tick)
        self.api = Api(self.s, ".", "fake")
        self.it = add_text(self.s, "보험 청구 영수증 고유어수달\n진료비 18,400원")
        self.s.library.update_item(self.it.id, {"private": True})

    def test_pin_set_unlock_and_expire(self):
        self.assertFalse(self.s.vault.has_pin())
        self.s.vault.set_pin("", "4826")
        self.assertTrue(self.s.vault.has_pin())
        self.assertNotIn("4826", str(self.s.repo.get_setting("vault")))   # PIN은 해시로만
        with self.assertRaises(ValueError):
            self.s.vault.unlock("0000")
        tok = self.s.vault.unlock("4826")
        self.assertTrue(self.s.vault.is_open(tok))
        self.tick.t += 601                                                 # 10분 지나면 다시 잠김
        self.assertFalse(self.s.vault.is_open(tok))
        with self.assertRaises(ValueError):
            self.s.vault.set_pin("1111", "9999")                           # 바꿀 때는 지금 PIN 필요
        with self.assertRaises(ValueError):
            self.s.vault.set_pin("4826", "12")                             # 4자리 이상 숫자

    def test_locked_item_is_redacted_until_unlocked(self):
        self.s.vault.set_pin("", "4826")
        it = self.s.repo.get_item(self.it.id)
        self.assertTrue(it.private)
        closed = self.api.item_view(it, token=None)
        self.assertTrue(closed["locked"])
        self.assertEqual(closed["blocks"], [])
        self.assertNotIn("18,400", str(closed))
        self.assertNotIn("imgUrl", closed)
        opened = self.api.item_view(it, token=self.s.vault.unlock("4826"))
        self.assertFalse(opened["locked"])
        self.assertIn("18,400", str(opened["blocks"]))

    def test_search_hides_locked_items(self):
        self.s.vault.set_pin("", "4826")
        self.assertEqual(self.api.search_view("고유어수달", token=None)["hits"], {})
        tok = self.s.vault.unlock("4826")
        self.assertIn(self.it.id, self.api.search_view("고유어수달", token=tok)["hits"])

    def test_private_without_pin_is_not_locked(self):
        it = self.s.repo.get_item(self.it.id)
        self.assertFalse(self.api.item_view(it, token=None)["locked"])   # PIN을 아직 안 정했으면 표시만(선글라스)


if __name__ == "__main__":
    unittest.main()
