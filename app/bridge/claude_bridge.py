"""호스트 AI 브리지: Docker 컨테이너가 호스트 PC의 Claude 구독(Claude Code CLI 로그인)을 쓰게 해 주는 작은 서버.

실행(호스트에서):  python -m bridge.claude_bridge
- 기본 127.0.0.1:8790. 공유 토큰(X-DMI-Token)이 맞아야만 처리한다.
- 요청은 한 번에 하나씩(구독 한도 보호). 구독 로그인 토큰은 호스트의 Claude Code에만 있고 밖으로 나가지 않는다.
"""
from __future__ import annotations

import base64
import hmac
import json
import os
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dmi.domain import DmiError  # noqa: E402

MAX_BODY = 70 * 1024 * 1024


def make_server(host: str, port: int, token: str, ai) -> ThreadingHTTPServer:
    lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, obj):
            data = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                return self._send(200, {"ok": True, "ai": getattr(ai, "name", "ai")})
            self._send(404, {"ok": False, "error": "없는 주소"})

        def do_POST(self):
            if self.path == "/compose":
                return self._compose()
            if self.path != "/analyze":
                return self._send(404, {"ok": False, "error": "없는 주소"})
            if not hmac.compare_digest(self.headers.get("X-DMI-Token", ""), token):
                return self._send(403, {"ok": False, "error": "토큰이 맞지 않아요"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._send(413, {"ok": False, "error": "너무 커요"})
            try:
                b = json.loads(self.rfile.read(n))
                image = base64.b64decode(b["image_b64"]) if b.get("image_b64") else None
                extra = [tuple(x) for x in b.get("extra_categories") or [] if isinstance(x, list) and len(x) == 2]
                kw = {"extra_categories": extra} if extra else {}
                courses = [str(c) for c in b.get("courses") or [] if isinstance(c, str)][:20]
                if courses:
                    kw["courses"] = courses
                with lock:   # 구독 AI는 한 번에 하나씩
                    data = ai.analyze(name=str(b.get("name") or ""), text=str(b.get("text") or ""), image=image, image_ext=b.get("image_ext"), **kw)
                self._send(200, {"ok": True, "data": data})
            except DmiError as e:
                self._send(200, {"ok": False, "error": str(e)})
            except Exception as e:
                self._send(400, {"ok": False, "error": f"잘못된 요청({type(e).__name__})"})

    def _compose(self):
        if not hmac.compare_digest(self.headers.get("X-DMI-Token", ""), token):
            return self._send(403, {"ok": False, "error": "토큰이 맞지 않아요"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send(413, {"ok": False, "error": "너무 커요"})
        try:
            b = json.loads(self.rfile.read(n))
            with lock:
                data = ai.compose(str(b.get("title") or ""), str(b.get("draft") or ""))
            self._send(200, {"ok": True, "data": data})
        except DmiError as e:
            self._send(200, {"ok": False, "error": str(e)})
        except Exception as e:
            self._send(400, {"ok": False, "error": f"잘못된 요청({type(e).__name__})"})

    H._compose = _compose
    srv = ThreadingHTTPServer((host, port), H)
    srv.daemon_threads = True
    return srv


def main():
    from dmi.adapters.ai_claude import ClaudeCliAi, default_model, find_claude_bin
    bin_ = find_claude_bin()
    if not bin_:
        sys.exit("Claude Code CLI를 찾지 못했어요. 설치 후 `claude` 로그인, 또는 DMI_CLAUDE_BIN 지정.")
    token = os.environ.get("DMI_BRIDGE_TOKEN")
    if not token:
        token = secrets.token_urlsafe(24)
        print(f"DMI_BRIDGE_TOKEN={token}   ← .env에 같은 값을 넣어 주세요")
    host, port = os.environ.get("DMI_BRIDGE_HOST", "127.0.0.1"), int(os.environ.get("DMI_BRIDGE_PORT", "8790"))
    srv = make_server(host, port, token, ClaudeCliAi(bin_, model=default_model()))
    print(f"AI 브리지 실행 중 → http://{host}:{port}  (Claude CLI: {bin_})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()
