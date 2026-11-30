"""📒 노션 가져오기: ① 노션 '내보내기(Markdown & CSV)' zip ② 노션 API(토큰은 사용자가 .env에)."""
import io
import unittest
import zipfile

from dmi.adapters.notion import NotionApi, blocks_to_text, page_title
from tests.helpers import make_services


def export_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Export-abc/캡스톤 회의록 1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d.md", "# 캡스톤 회의록\n\n역할 분담: 민지 프론트, 준호 백엔드\n발표 12월 4일까지")
        z.writestr("Export-abc/캡스톤 회의록/할 일 0f9e8d7c6b5a49382716051423324150.csv", "이름,상태\n보고서,진행 중\n")
        z.writestr("Export-abc/캡스톤 회의록/image.png", b"\x89PNG")
        z.writestr("Export-abc/빈 페이지 aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.md", "   ")
    return buf.getvalue()


class FakeNotion:
    def __init__(self):
        self.calls = []

    def request(self, method, path, body=None):
        self.calls.append((method, path))
        if path == "/v1/search":
            return {"results": [{"object": "page", "id": "p1", "url": "https://www.notion.so/p1",
                                 "properties": {"이름": {"type": "title", "title": [{"plain_text": "운영체제 정리"}]}}}],
                    "has_more": False}
        if path.startswith("/v1/blocks/p1/children"):
            return {"results": [
                {"type": "heading_2", "heading_2": {"rich_text": [{"plain_text": "가상 메모리"}]}},
                {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "페이지 폴트 처리 순서"}]}},
                {"type": "to_do", "to_do": {"rich_text": [{"plain_text": "기출 풀기"}], "checked": True}},
                {"type": "image", "image": {}}], "has_more": False}
        raise AssertionError(path)


class NotionZipTest(unittest.TestCase):
    def test_zip_pages_become_items(self):
        s = make_services()
        jobs = s.notion.import_zip(export_zip())
        self.assertEqual(len(jobs), 2)                       # md 1 + csv 1 (이미지·빈 페이지 제외)
        items = s.repo.list_items()
        page = next(i for i in items if i.original_name.endswith(".md"))
        self.assertEqual(page.title, "캡스톤 회의록")          # 노션이 붙인 긴 id는 뗀다
        self.assertEqual(page.source, "노션")
        self.assertTrue(any(i.kind == "csv" for i in items))
        self.assertEqual(len(s.notion.import_zip(export_zip())), 2)   # 다시 넣으면 같은 자료(중복)로 알려 줌
        self.assertTrue(all(j.dupe for j in s.notion.import_zip(export_zip())))

    def test_bad_zip(self):
        s = make_services()
        with self.assertRaises(ValueError):
            s.notion.import_zip(b"not a zip")


class NotionApiTest(unittest.TestCase):
    def test_blocks_to_text_and_title(self):
        page = {"properties": {"title": {"type": "title", "title": [{"plain_text": "A"}, {"plain_text": "B"}]}}}
        self.assertEqual(page_title(page), "AB")
        txt = blocks_to_text(FakeNotion().request("GET", "/v1/blocks/p1/children")["results"])
        self.assertEqual(txt, "## 가상 메모리\n페이지 폴트 처리 순서\n☑ 기출 풀기")

    def test_api_import_creates_items(self):
        s = make_services()
        fake = FakeNotion()
        jobs = s.notion.import_api(NotionApi(client=fake))
        self.assertEqual(len(jobs), 1)
        it = s.repo.get_item(jobs[0].item_id)
        self.assertEqual((it.title, it.source), ("운영체제 정리", "노션"))
        self.assertIn("페이지 폴트", "\n".join(t for _, t in s.repo.get_blocks(it.id)))

    def test_api_needs_token(self):
        s = make_services()
        with self.assertRaises(ValueError):
            s.notion.import_api(NotionApi(token=""))


if __name__ == "__main__":
    unittest.main()
