"""HTTP 어댑터: REST API + 정적 웹 UI(prototype 기반). 브라우저는 이 API만 부르고 AI 토큰은 어디에도 없다."""
from __future__ import annotations

import json
import mimetypes
import os
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dmi.domain import IMAGE_KINDS, DmiError, NotFound
from dmi.services import MAX_UPLOAD

_TYPES = {".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
          ".html": "text/html; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml"}


def job_json(j):
    return {"id": j.id, "itemId": j.item_id, "name": j.name, "kind": j.kind, "stage": j.stage, "state": j.state,
            "error": j.error, "tries": j.tries, "dupe": j.dupe, "at": j.created_at}


def note_json(n):
    return {"id": n.id, "text": n.text, "at": n.created_at, "updated": n.updated_at}


def item_json(it, blocks, notes):
    url = f"/api/items/{it.id}/original"
    d = {"id": it.id, "kind": it.kind, "title": it.title, "cat": it.category, "course": it.course, "week": it.week,
         "date": it.created_at[:16], "source": it.source, "memo": it.memo, "summary": it.summary, "tags": it.tags,
         "ent": it.entities or None, "blocks": [[loc, t] for loc, t in blocks], "guard": [[k, c] for k, c in it.guard.items()],
         "deadlines": [{"kind": d["kind"], "at": d["at"], "status": d.get("status", "suggested"), "loc": d.get("quote", "")} for d in it.deadlines],
         "edited": it.edited, "notes": [note_json(n) for n in notes], "originalName": it.original_name, "size": it.size,
         "mime": it.mime, "originalUrl": url, "bowl": it.bowl, "todos": it.todos, "private": it.private, "locked": False, "keys": it.keys, "role": it.role}
    if it.kind in IMAGE_KINDS:
        d["imgUrl"] = url
    return d


def redact(d):
    """🛡 잠긴 자료: 제목·종류·기한만 남기고 내용은 비운다(PIN을 넣으면 다시 받아 감)."""
    d = dict(d, locked=True, blocks=[], summary=[], tags=[], notes=[], ent=None, memo="", todos=[], keys=[])
    d.pop("imgUrl", None)
    return d


class Api:
    """라우팅과 표현(JSON 모양)만 맡는다. 일은 Services가 한다."""

    def __init__(self, services, web_dir, ai_name, ai_health=None, notion=None):
        self.s, self.web_dir, self.ai_name, self.ai_health = services, os.path.abspath(web_dir), ai_name, ai_health
        self.notion = notion   # NotionApi(토큰은 .env) — 없으면 zip 가져오기만
        self.routes = [
            ("GET", r"/api/health", self.health), ("GET", r"/api/bootstrap", self.bootstrap),
            ("POST", r"/api/items/upload", self.upload), ("POST", r"/api/items/text", self.text), ("POST", r"/api/items/link", self.link),
            ("GET", r"/api/jobs", self.jobs), ("POST", r"/api/jobs/(\w+)/retry", self.retry),
            ("POST", r"/api/jobs/(\w+)/keep", self.keep), ("POST", r"/api/jobs/(\w+)/dismiss", self.dismiss),
            ("GET", r"/api/items/(\w+)", self.get_item), ("PATCH", r"/api/items/(\w+)", self.patch_item),
            ("DELETE", r"/api/items/(\w+)", self.delete_item), ("PUT", r"/api/items/(\w+)/blocks", self.put_blocks),
            ("GET", r"/api/items/(\w+)/original", self.original), ("POST", r"/api/items/(\w+)/notes", self.add_note),
            ("PATCH", r"/api/notes/(\w+)", self.patch_note), ("DELETE", r"/api/notes/(\w+)", self.delete_note),
            ("GET", r"/api/search", self.search),
            ("POST", r"/api/items/(\w+)/todos", self.approve_todos),
            ("POST", r"/api/import/notion-zip", self.notion_zip), ("GET", r"/api/import/notion", self.notion_status),
            ("POST", r"/api/import/notion", self.notion_api),
            ("POST", r"/api/compose", self.compose),
            ("GET", r"/api/vault", self.vault_get), ("PUT", r"/api/vault/pin", self.vault_pin), ("POST", r"/api/vault/unlock", self.vault_unlock),
            ("GET", r"/api/study", self.study_get), ("PUT", r"/api/study", self.study_set),
            ("GET", r"/api/study/overview", self.study_overview), ("POST", r"/api/study/timetable-image", self.timetable_image), ("POST", r"/api/study/exam-note", self.exam_note),
            ("GET", r"/api/categories", self.list_categories), ("POST", r"/api/categories", self.add_category),
        ]

    @staticmethod
    def _token(req):
        return req.headers.get("X-Vault-Token", "") if req is not None else ""

    def item_view(self, it, token=None):
        d = item_json(it, self.s.repo.get_blocks(it.id), self.s.repo.list_notes(it.id))
        return redact(d) if self.s.vault.locked(it, token) else d

    def _item(self, it, req=None):
        return self.item_view(it, self._token(req))

    def search_view(self, q, token=None):
        res = self.s.search.search(q)
        res["hits"] = {i: h for i, h in res["hits"].items() if not ((it := self.s.repo.get_item(i)) and self.s.vault.locked(it, token))}
        return res

    def notion_zip(self, req):
        return {"jobs": [job_json(j) for j in self.s.notion.import_zip(req.body())]}

    def notion_status(self, req):
        return {"configured": bool(self.notion and self.notion.configured)}

    def notion_api(self, req):
        if not self.notion:
            raise ValueError("노션 토큰이 없어요 · .env에 DMI_NOTION_TOKEN을 넣고 서버를 다시 켜 주세요")
        return {"jobs": [job_json(j) for j in self.s.notion.import_api(self.notion)]}

    def compose(self, req):
        b = req.json()
        return self.s.docs.compose(b.get("ids") or [], b.get("title"), bool(b.get("ai", True)), self._token(req))

    def vault_get(self, req):
        return {"hasPin": self.s.vault.has_pin(), "open": self.s.vault.is_open(self._token(req))}

    def vault_pin(self, req):
        b = req.json()
        self.s.vault.set_pin(str(b.get("old") or ""), str(b.get("new") or ""))
        return {"ok": True}

    def vault_unlock(self, req):
        return {"token": self.s.vault.unlock(str(req.json().get("pin") or "")), "ttl": self.s.vault.TTL}

    def health(self, req):
        return {"ok": True, "ai": self.ai_name, "aiReachable": self.ai_health() if self.ai_health else True}

    def bootstrap(self, req):
        items = self.s.repo.list_items()
        return {"items": [self._item(i, req) for i in items], "jobs": [job_json(j) for j in self.s.jobs.list()],
                "links": self.s.library.links(items), "ai": self.ai_name, "categories": self.s.categories.list(), "study": self.s.study.get(), "vault": self.vault_get(req)}

    def approve_todos(self, req, item_id):
        r = self.s.todos.approve(item_id, req.json().get("approve") or [])
        return {"item": self._item(r["item"], req), "jobs": [job_json(j) for j in r["jobs"]]}

    def study_get(self, req):
        return self.s.study.get()

    def study_set(self, req):
        return self.s.study.set(req.json())

    def timetable_image(self, req):
        name = urllib.parse.unquote(req.headers.get("X-File-Name", "시간표.png"))
        return {"courses": self.s.study.courses_from_image(req.body(), name)}

    def study_overview(self, req):
        return self.s.study.overview()

    def exam_note(self, req):
        return self.s.study.exam_note(str(req.json().get("course") or ""))

    def list_categories(self, req):
        return self.s.categories.list()

    def add_category(self, req):
        return self.s.categories.add(str(req.json().get("name") or ""))

    def upload(self, req):
        name = urllib.parse.unquote(req.headers.get("X-File-Name", ""))
        memo = urllib.parse.unquote(req.headers.get("X-Memo", ""))
        return job_json(self.s.ingest.ingest_file(name, req.body(), memo=memo))

    def text(self, req):
        b = req.json()
        return job_json(self.s.ingest.ingest_text(str(b.get("title") or ""), str(b.get("text") or ""), str(b.get("memo") or "")))

    def link(self, req):
        b = req.json()
        return job_json(self.s.ingest.ingest_link(str(b.get("url") or ""), str(b.get("memo") or "")))

    def jobs(self, req):
        return [job_json(j) for j in self.s.jobs.list()]

    def keep(self, req, job_id):
        return job_json(self.s.jobs.keep(job_id))

    def dismiss(self, req, job_id):
        return job_json(self.s.jobs.dismiss(job_id))

    def retry(self, req, job_id):
        return job_json(self.s.jobs.retry(job_id))

    def get_item(self, req, item_id):
        return self._item(self.s.library.get(item_id), req)

    def patch_item(self, req, item_id):
        b = req.json()
        if not isinstance(b, dict):
            raise ValueError("JSON 객체가 필요해요")
        return self._item(self.s.library.update_item(item_id, b), req)

    def delete_item(self, req, item_id):
        self.s.library.delete_item(item_id)
        return {"ok": True}

    def put_blocks(self, req, item_id):
        return self._item(self.s.library.update_blocks(item_id, req.json().get("blocks") or []), req)

    def original(self, req, item_id):
        it = self.s.library.get(item_id)
        if self.s.vault.locked(it, self._token(req)):
            raise DmiError("잠긴 자료예요 · PIN을 넣어 주세요")
        return ("file", self.s.blobs.abs_path(it.blob_path), it.mime or "application/octet-stream", it.original_name)

    def add_note(self, req, item_id):
        return note_json(self.s.library.add_note(item_id, str(req.json().get("text") or "")))

    def patch_note(self, req, note_id):
        return note_json(self.s.library.update_note(note_id, str(req.json().get("text") or "")))

    def delete_note(self, req, note_id):
        self.s.library.delete_note(note_id)
        return {"ok": True}

    def search(self, req):
        q = urllib.parse.parse_qs(req.query).get("q", [""])[0]
        return self.search_view(q, self._token(req))

    def root_redirect(self, path):
        """첫 화면은 연못. 연못 파일이 없으면(테스트 등) 기존 화면을 그대로 보여 준다."""
        if path == "/" and os.path.isfile(os.path.join(self.web_dir, "pond", "pond-dot.html")):
            return "/pond/pond-dot.html"
        return None

    def static_path(self, path):
        rel = urllib.parse.unquote(path).lstrip("/") or "index.html"
        full = os.path.abspath(os.path.join(self.web_dir, rel))
        if os.path.commonpath([full, self.web_dir]) != self.web_dir or not os.path.isfile(full):
            return None
        return full


def make_handler(api: Api):
    class Handler(BaseHTTPRequestHandler):
        server_version = "DropMyInfo/1"

        def log_message(self, fmt, *args):
            if args and str(args[1] if len(args) > 1 else "").startswith("5"):
                super().log_message(fmt, *args)

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_UPLOAD + 1024:
                raise ValueError("파일이 너무 커요(최대 50MB)")
            return self.rfile.read(n) if n else b""

        def json(self):
            try:
                b = json.loads(self.body() or b"{}")
            except ValueError:
                raise ValueError("JSON 형식이 아니에요")
            if not isinstance(b, dict):
                raise ValueError("JSON 객체가 필요해요")
            return b

        def _send(self, code, payload, ctype="application/json; charset=utf-8", extra=None):
            data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _dispatch(self):
            parsed = urllib.parse.urlsplit(self.path)
            self.query = parsed.query
            path = parsed.path
            try:
                if path.startswith("/api/"):
                    for method, pattern, fn in api.routes:
                        m = re.fullmatch(pattern, path)
                        if m and method == self.command:
                            out = fn(self, *m.groups())
                            if isinstance(out, tuple) and out[0] == "file":
                                _, fpath, mime, fname = out
                                with open(fpath, "rb") as f:
                                    data = f.read()
                                disp = "inline; filename*=UTF-8''" + urllib.parse.quote(fname)
                                return self._send(200, data, mime, {"Content-Disposition": disp})
                            return self._send(200, out)
                    return self._send(404, {"error": "없는 주소예요"})
                if self.command not in ("GET", "HEAD"):
                    return self._send(405, {"error": "허용하지 않는 요청"})
                to = api.root_redirect(path)
                if to:
                    return self._send(302, b"", "text/plain", {"Location": to + (f"?{parsed.query}" if parsed.query else "")})
                full = api.static_path(path)
                if not full:
                    return self._send(404, {"error": "없는 파일"})
                with open(full, "rb") as f:
                    data = f.read()
                ext = os.path.splitext(full)[1].lower()
                return self._send(200, data, _TYPES.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream")
            except NotFound as e:
                return self._send(404, {"error": str(e)})
            except (ValueError, DmiError) as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:  # 서버는 죽지 않는다
                self.log_error("오류 %r", e)
                return self._send(500, {"error": f"서버 오류({type(e).__name__})"})

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = do_HEAD = _dispatch

    return Handler


def make_server(api: Api, host: str, port: int) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((host, port), make_handler(api))
    srv.daemon_threads = True
    return srv
