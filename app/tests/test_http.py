"""통합 테스트: 실제 HTTP 서버와 워커 스레드를 임시 포트·임시 폴더로 띄워 사용자 흐름을 그대로 따라간다."""
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

from dmi.adapters.ai_fake import FakeAi
from dmi.main import build_app
from tests.helpers import make_xlsx


class HttpFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        web = os.path.join(cls.tmp.name, "web")
        os.makedirs(web)
        with open(os.path.join(web, "index.html"), "w", encoding="utf-8") as f:
            f.write("<!doctype html><title>t</title>")
        cls.app = build_app(data_dir=os.path.join(cls.tmp.name, "data"), web_dir=web, ai=FakeAi(), host="127.0.0.1", port=0)
        cls.app.start()
        cls.base = f"http://127.0.0.1:{cls.app.port}"

    @classmethod
    def tearDownClass(cls):
        cls.app.stop()
        cls.tmp.cleanup()

    def call(self, method, path, body=None, headers=None, raw=False):
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers or {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                b = r.read()
                return r.status, (b if raw else json.loads(b or b"null"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    def wait_done(self, job_id):
        for _ in range(100):
            _, jobs = self.call("GET", "/api/jobs")
            j = next(x for x in jobs if x["id"] == job_id)
            if j["state"] != "run":
                return j
            time.sleep(0.05)
        self.fail("작업이 끝나지 않음")

    def upload(self, name, data, memo=""):
        return self.call("POST", "/api/items/upload", data, {"X-File-Name": urllib.parse.quote(name), "X-Memo": urllib.parse.quote(memo),
                                                             "Content-Type": "application/octet-stream"})

    def test_text_upload_search_edit_notes_flow(self):
        st, job = self.call("POST", "/api/items/text", {"title": "알고리즘 과제", "text": "다익스트라로 캠퍼스 최단 경로 구하기", "memo": "수업 활용"})
        self.assertEqual(st, 200)
        self.assertEqual(job["state"], "run")
        job = self.wait_done(job["id"])
        self.assertEqual((job["state"], job["stage"]), ("done", 4))
        st, it = self.call("GET", f"/api/items/{job['itemId']}")
        self.assertEqual(it["title"], "다익스트라로 캠퍼스 최단 경로 구하기")   # FakeAi가 첫 줄로 제목을 만든다
        self.assertEqual(it["blocks"][0], ["1줄", "다익스트라로 캠퍼스 최단 경로 구하기"])
        self.assertEqual(it["source"], "직접 작성")
        # 검색: 원문 일치 위치
        st, res = self.call("GET", "/api/search?q=" + urllib.parse.quote("최단 경로"))
        hit = res["hits"][it["id"]]
        self.assertEqual(sorted(hit["terms"]), ["경로", "최단"])
        # 편집 → 직접 수정 표시
        st, it2 = self.call("PATCH", f"/api/items/{it['id']}", {"title": "내가 붙인 제목", "tags": ["그래프"]})
        self.assertEqual(st, 200)
        self.assertEqual(sorted(it2["edited"]), ["tags", "title"])
        # 메모
        st, n = self.call("POST", f"/api/items/{it['id']}/notes", {"text": "조교님께 질문"})
        self.assertEqual(st, 200)
        st, n2 = self.call("PATCH", f"/api/notes/{n['id']}", {"text": "교수님께 질문"})
        self.assertEqual(n2["text"], "교수님께 질문")
        _, res = self.call("GET", "/api/search?q=" + urllib.parse.quote("교수님"))
        self.assertIn(it["id"], res["hits"])
        st, _ = self.call("DELETE", f"/api/notes/{n['id']}")
        self.assertEqual(st, 200)
        # 원본은 그대로 내려받을 수 있다
        st, raw = self.call("GET", f"/api/items/{it['id']}/original", raw=True)
        self.assertIn("다익스트라".encode(), raw)

    def test_xlsx_upload_with_korean_name_and_bootstrap(self):
        st, job = self.upload("팀플 역할분담.xlsx", make_xlsx([["이름", "역할"], ["민호", "발표"]]), memo="3조")
        self.assertEqual(st, 200)
        job = self.wait_done(job["id"])
        self.assertEqual(job["state"], "done")
        st, boot = self.call("GET", "/api/bootstrap")
        it = next(x for x in boot["items"] if x["id"] == job["itemId"])
        self.assertEqual(it["kind"], "xlsx")
        self.assertEqual(it["memo"], "3조")
        self.assertIn("links", boot)
        self.assertEqual(boot["ai"], "fake")

    def test_failed_job_retry_endpoint_and_errors(self):
        st, job = self.upload("깨진.pdf", b"%PDF-broken")
        job = self.wait_done(job["id"])
        self.assertEqual((job["state"], job["stage"]), ("fail", 1))
        self.assertTrue(job["error"])
        st, j2 = self.call("POST", f"/api/jobs/{job['id']}/retry")
        self.assertEqual(st, 200)
        self.assertEqual(self.wait_done(job["id"])["tries"], 2)
        self.assertEqual(self.upload("a.exe", b"MZ")[0], 400)
        self.assertEqual(self.call("GET", "/api/items/nope")[0], 404)
        self.assertEqual(self.call("POST", "/api/items/text", {"text": "  "})[0], 400)
        self.assertEqual(self.call("POST", "/api/items/text", b"{not json")[0], 400)
        self.assertEqual(self.call("GET", "/api/unknown")[0], 404)

    def test_static_and_traversal(self):
        st, body = self.call("GET", "/", raw=True)
        self.assertEqual(st, 200)
        self.assertIn(b"<title>", body)
        req = urllib.request.Request(self.base + "/..%2f..%2fdata/dmi.sqlite3")
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(cm.exception.code, 404)

    def test_delete_hides_item(self):
        _, job = self.call("POST", "/api/items/text", {"text": "지울 자료 고유단어쿼카"})
        job = self.wait_done(job["id"])
        self.assertEqual(self.call("DELETE", f"/api/items/{job['itemId']}")[0], 200)
        _, res = self.call("GET", "/api/search?q=" + urllib.parse.quote("고유단어쿼카"))
        self.assertEqual(res["hits"], {})

    def test_bowl_and_categories_over_http(self):
        _, job = self.call("POST", "/api/items/text", {"text": "어항에 넣을 자료 고유단어수달"})
        job = self.wait_done(job["id"])
        st, it = self.call("PATCH", f"/api/items/{job['itemId']}", {"bowl": True})
        self.assertEqual((st, it["bowl"]), (200, True))
        st, cat = self.call("POST", "/api/categories", {"name": "졸업작품"})
        self.assertEqual(st, 200)
        self.assertEqual(self.call("POST", "/api/categories", {"name": ""})[0], 400)
        _, boot = self.call("GET", "/api/bootstrap")
        self.assertIn(cat["key"], [c["key"] for c in boot["categories"]])
        self.assertTrue(next(i for i in boot["items"] if i["id"] == job["itemId"])["bowl"])


    def test_study_mode_over_http(self):
        st, s = self.call("PUT", "/api/study", {"semesterStart": "2026-09-01", "courses": "월 09:00 컴퓨터그래픽스 (공학관 301)\n화 인공지능개론"})
        self.assertEqual((st, [c["name"] for c in s["courses"]]), (200, ["컴퓨터그래픽스", "인공지능개론"]))
        _, job = self.call("POST", "/api/items/text", {"text": "컴퓨터그래픽스 4주차 래스터화 정리"})
        job = self.wait_done(job["id"])
        _, it = self.call("GET", f"/api/items/{job['itemId']}")
        self.assertEqual((it["course"], it["week"]), ("컴퓨터그래픽스", 4))
        _, ov = self.call("GET", "/api/study/overview")
        self.assertIn("4", ov["courses"][0]["weeks"])
        st, note = self.call("POST", "/api/study/exam-note", {"course": "컴퓨터그래픽스"})
        self.assertEqual((st, note["count"]), (200, 1))
        self.assertEqual(self.call("PUT", "/api/study", {"semesterStart": "x", "courses": []})[0], 400)


    def test_todo_suggestions_over_http(self):
        _, job = self.call("POST", "/api/items/text", {"text": "[동아리 공지]\n회비 12월 20일까지 입금\n정기공연 리허설 12/27 14:00"})
        job = self.wait_done(job["id"])
        _, it = self.call("GET", f"/api/items/{job['itemId']}")
        self.assertEqual(len(it["todos"]), 2)
        st, res = self.call("POST", f"/api/items/{job['itemId']}/todos", {"approve": [1]})
        self.assertEqual((st, len(res["jobs"])), (200, 1))
        self.assertEqual([t["status"] for t in res["item"]["todos"]], ["dismissed", "approved"])
        self.assertEqual(self.call("POST", f"/api/items/{job['itemId']}/todos", {"approve": [0]})[0], 400)


    def test_vault_over_http(self):
        _, job = self.call("POST", "/api/items/text", {"text": "잠글 자료 고유단어너구리 비밀"})
        job = self.wait_done(job["id"])
        iid = job["itemId"]
        self.call("PATCH", f"/api/items/{iid}", {"private": True})
        self.assertEqual(self.call("PUT", "/api/vault/pin", {"new": "2580"})[0], 200)
        _, it = self.call("GET", f"/api/items/{iid}")
        self.assertTrue(it["locked"])
        self.assertEqual(self.call("GET", f"/api/items/{iid}/original")[0], 400)
        self.assertEqual(self.call("POST", "/api/vault/unlock", {"pin": "1111"})[0], 400)
        _, tok = self.call("POST", "/api/vault/unlock", {"pin": "2580"})
        _, it = self.call("GET", f"/api/items/{iid}", headers={"X-Vault-Token": tok["token"]})
        self.assertFalse(it["locked"])
        self.assertIn("너구리", str(it["blocks"]))
        self.call("PATCH", f"/api/items/{iid}", {"private": False}, headers={"Content-Type": "application/json", "X-Vault-Token": tok["token"]})


    def test_dupe_keep_and_dismiss_over_http(self):
        body = {"text": "중복 확인용 고유단어해달 메모"}
        _, j1 = self.call("POST", "/api/items/text", body)
        self.wait_done(j1["id"])
        _, j2 = self.call("POST", "/api/items/text", body)
        self.assertEqual((j2["dupe"], j2["state"]), (True, "ask"))
        st, new = self.call("POST", f"/api/jobs/{j2['id']}/keep")
        self.assertEqual((st, new["dupe"]), (200, False))
        _, j3 = self.call("POST", "/api/items/text", body)
        self.assertEqual(self.call("POST", f"/api/jobs/{j3['id']}/dismiss")[1]["state"], "done")
        self.assertEqual(self.call("POST", f"/api/jobs/{j3['id']}/dismiss")[0], 400)


    def test_compose_over_http(self):
        _, j = self.call("POST", "/api/items/text", {"text": "문서용 고유단어너구리 메모\n두 번째 줄"})
        j = self.wait_done(j["id"])
        st, doc = self.call("POST", "/api/compose", {"ids": [j["itemId"]], "title": "테스트 정리"})
        self.assertEqual((st, doc["title"], doc["count"]), (200, "테스트 정리", 1))
        self.assertIn("# 테스트 정리", doc["md"])
        self.assertEqual(self.call("POST", "/api/compose", {"ids": []})[0], 400)


class RootRedirectTest(unittest.TestCase):
    def test_root_goes_to_pond_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            web = os.path.join(tmp, "web")
            os.makedirs(os.path.join(web, "pond"))
            for p in ("index.html", os.path.join("pond", "pond-dot.html")):
                with open(os.path.join(web, p), "w", encoding="utf-8") as f:
                    f.write("<!doctype html><title>p</title>")
            app = build_app(data_dir=os.path.join(tmp, "data"), web_dir=web, ai=FakeAi(), host="127.0.0.1", port=0)
            app.start()
            try:
                class NoRedirect(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self, *a, **k):
                        return None
                opener = urllib.request.build_opener(NoRedirect)
                with self.assertRaises(urllib.error.HTTPError) as cm:
                    opener.open(f"http://127.0.0.1:{app.port}/", timeout=5)
                self.assertEqual(cm.exception.code, 302)
                self.assertEqual(cm.exception.headers["Location"], "/pond/pond-dot.html")
                with urllib.request.urlopen(f"http://127.0.0.1:{app.port}/index.html", timeout=5) as r:
                    self.assertEqual(r.status, 200)   # 기존 실무 화면은 그대로
            finally:
                app.stop()


class BridgeTest(unittest.TestCase):
    def test_bridge_requires_token_and_serializes(self):
        from bridge.claude_bridge import make_server

        class Ai:
            name = "x"
            active = 0
            peak = 0

            def analyze(self, name, text, image, image_ext):
                Ai.active += 1
                Ai.peak = max(Ai.peak, Ai.active)
                time.sleep(0.05)
                Ai.active -= 1
                return {"title": name, "img": bool(image)}
        srv = make_server("127.0.0.1", 0, "secret", Ai())
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            from dmi.adapters.ai_claude import ClaudeBridgeAi
            from dmi.domain import AiError
            with self.assertRaises(AiError):
                ClaudeBridgeAi(url, "wrong").analyze("a", "b", None, None)
            ok = ClaudeBridgeAi(url, "secret")
            self.assertTrue(ok.health())
            outs = []
            ts = [threading.Thread(target=lambda: outs.append(ok.analyze("a", "b", b"\x89PNG", "png"))) for _ in range(3)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(outs, [{"title": "a", "img": True}] * 3)
            self.assertEqual(Ai.peak, 1)   # 구독 한도 보호: 한 번에 하나씩
        finally:
            srv.shutdown()
            srv.server_close()

    def test_unreachable_bridge(self):
        from dmi.adapters.ai_claude import ClaudeBridgeAi
        from dmi.domain import AiError
        with self.assertRaises(AiError):
            ClaudeBridgeAi("http://127.0.0.1:9", "t", timeout=2).analyze("a", "b", None, None)


if __name__ == "__main__":
    unittest.main()
