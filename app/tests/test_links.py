"""🔗 링크 넣기: 주소만 주면 페이지 제목·설명(유튜브는 영상 제목·채널)을 가져와 정리·검색되게."""
import unittest

from dmi.adapters.link_fetcher import parse_html, youtube_id
from tests.helpers import make_services


class FakeFetcher:
    def __init__(self, result=None, fail=False):
        self.result, self.fail, self.urls = result or {}, fail, []

    def fetch(self, url):
        self.urls.append(url)
        if self.fail:
            return {}
        return self.result


class LinkTest(unittest.TestCase):
    def test_link_item_gets_page_title_and_is_searchable(self):
        f = FakeFetcher({"title": "운영체제 페이징 강의", "description": "TLB와 페이지 폴트를 18분에 정리", "site": "YouTube", "text": ""})
        s = make_services()
        s.processor.links = f
        job = s.ingest.ingest_link("https://youtu.be/abc123", memo="기말 대비")
        job = s.repo.get_job(job.id)
        self.assertEqual(job.state, "done")
        it = s.repo.get_item(job.item_id)
        self.assertEqual(it.source, "링크")
        self.assertEqual(f.urls, ["https://youtu.be/abc123"])
        self.assertIn(("주소", "https://youtu.be/abc123"), s.repo.get_blocks(it.id))
        self.assertEqual(it.title, "운영체제 페이징 강의")
        self.assertIn(it.id, s.search.search("페이지 폴트")["hits"])

    def test_unreachable_link_still_saved(self):
        s = make_services()
        s.processor.links = FakeFetcher(fail=True)
        job = s.repo.get_job(s.ingest.ingest_link("https://example.com/a").id)
        self.assertEqual(job.state, "done")
        self.assertIn(("주소", "https://example.com/a"), s.repo.get_blocks(job.item_id))

    def test_rejects_non_url(self):
        s = make_services()
        with self.assertRaises(ValueError):
            s.ingest.ingest_link("javascript:alert(1)")
        with self.assertRaises(ValueError):
            s.ingest.ingest_link("http://127.0.0.1:8780/api/items")   # 내 PC 안쪽 주소는 가져오지 않음

    def test_ssl_failure_retries_with_system_curl(self):
        import ssl
        import urllib.error
        from dmi.adapters.link_fetcher import HttpLinkFetcher

        def urlopen_fail(*a, **k):
            raise urllib.error.URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate"))
        calls = []

        def curl(url, timeout):
            calls.append(url)
            return "<title>Example Domain</title>".encode()
        r = HttpLinkFetcher(urlopen=urlopen_fail, curl=curl).fetch("https://example.com")
        self.assertEqual((r["title"], calls), ("Example Domain", ["https://example.com"]))

    def test_parse_html_and_youtube_id(self):
        html = ('<html><head><title> 무드보드 &amp; 레퍼런스 </title><meta property="og:description" content="잉어 연못 UI">'
                '<script>var x=1</script></head><body><h1>본문 제목</h1><p>픽셀 폰트</p></body></html>')
        r = parse_html(html)
        self.assertEqual(r["title"], "무드보드 & 레퍼런스")
        self.assertEqual(r["description"], "잉어 연못 UI")
        self.assertIn("픽셀 폰트", r["text"])
        self.assertNotIn("var x", r["text"])
        self.assertEqual(youtube_id("https://youtu.be/k9xQ2abc"), "k9xQ2abc")
        self.assertEqual(youtube_id("https://www.youtube.com/watch?v=dQw4w9&t=3"), "dQw4w9")
        self.assertIsNone(youtube_id("https://example.com"))


if __name__ == "__main__":
    unittest.main()
