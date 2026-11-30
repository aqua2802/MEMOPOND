"""노션 API 어댑터: 내 통합(Integration)에 '연결'해 둔 페이지를 읽어 글로 바꾼다.

토큰은 사용자가 직접 `.env`(또는 환경 변수) `DMI_NOTION_TOKEN`에 넣는다. 코드·화면·로그에 토큰을 남기지 않는다.
API 키·호출당 과금 없음(노션 무료 플랜에서도 동작)."""
from __future__ import annotations

import json
import shutil
import ssl
import subprocess
import urllib.error
import urllib.request

BASE = "https://api.notion.com"
VERSION = "2022-06-28"
TEXT_TYPES = ("paragraph", "heading_1", "heading_2", "heading_3", "bulleted_list_item", "numbered_list_item",
              "to_do", "toggle", "quote", "callout", "code")


def _plain(rich) -> str:
    return "".join(r.get("plain_text", "") for r in rich or [])


def page_title(page: dict) -> str:
    for prop in (page.get("properties") or {}).values():
        if isinstance(prop, dict) and prop.get("type") == "title":
            return _plain(prop.get("title")).strip()
    return ""


def blocks_to_text(blocks) -> str:
    out = []
    for b in blocks:
        t = b.get("type")
        if t not in TEXT_TYPES:
            continue
        body = b.get(t) or {}
        s = _plain(body.get("rich_text")).strip()
        if not s:
            continue
        if t.startswith("heading_"):
            s = "#" * int(t[-1]) + " " + s
        elif t in ("bulleted_list_item", "numbered_list_item"):
            s = "- " + s
        elif t == "to_do":
            s = ("☑ " if body.get("checked") else "☐ ") + s
        elif t == "quote":
            s = "> " + s
        out.append(s)
    return "\n".join(out)


class HttpNotionClient:
    def __init__(self, token: str, timeout: float = 15):
        self.token, self.timeout = token, timeout

    def request(self, method: str, path: str, body=None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.token}", "Notion-Version": VERSION, "Content-Type": "application/json"}
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise ValueError("노션 토큰이 맞지 않아요 · .env의 DMI_NOTION_TOKEN을 확인해 주세요")
            raise ValueError(f"노션 API 오류({e.code})")
        except urllib.error.URLError as e:
            if isinstance(getattr(e, "reason", None), ssl.SSLError):   # 이 PC 파이썬 인증서 문제 → 검증은 켠 채 curl로
                return self._curl(method, path, data, headers)
            raise ValueError("노션에 연결하지 못했어요(인터넷 확인)")

    def _curl(self, method, path, data, headers):
        exe = shutil.which("curl") or shutil.which("curl.exe")
        if not exe:
            raise ValueError("노션에 연결하지 못했어요")
        # 토큰이 명령줄(프로세스 목록)에 보이지 않게 설정을 표준 입력으로 넘긴다
        cfg = "".join(f'header = "{k}: {v}"\n' for k, v in headers.items())
        cfg += f'request = "{method}"\nurl = "{BASE}{path}"\nsilent\nshow-error\nmax-time = {int(self.timeout)}\n'
        if data is not None:
            cfg += 'data-binary = "@-"\n'
            # data는 config 다음 표준 입력으로 줄 수 없으니 임시로 문자열 그대로
            cfg = cfg.replace('data-binary = "@-"\n', "data-binary = " + json.dumps(data.decode()) + "\n")
        p = subprocess.run([exe, "--config", "-"], input=cfg.encode(), capture_output=True, timeout=self.timeout + 5)
        if p.returncode != 0:
            raise ValueError("노션에 연결하지 못했어요")
        out = json.loads(p.stdout or b"{}")
        if out.get("object") == "error":
            raise ValueError("노션 토큰이 맞지 않아요" if out.get("status") == 401 else f"노션 API 오류({out.get('status')})")
        return out


class NotionApi:
    def __init__(self, token: str | None = None, client=None, max_pages: int = 30):
        self.client = client or (HttpNotionClient(token) if token else None)
        self.max_pages = max_pages

    @property
    def configured(self) -> bool:
        return self.client is not None

    def pages(self) -> list[tuple[str, str, str]]:
        """통합에 연결된 페이지들 → [(제목, 본문 글, 주소)]"""
        if not self.client:
            raise ValueError("노션 토큰이 없어요 · .env에 DMI_NOTION_TOKEN을 넣고 서버를 다시 켜 주세요")
        res = self.client.request("POST", "/v1/search", {"filter": {"property": "object", "value": "page"}, "page_size": self.max_pages})
        out = []
        for page in res.get("results") or []:
            blocks, cursor = [], None
            for _ in range(5):   # 페이지당 최대 500블록
                q = f"/v1/blocks/{page['id']}/children?page_size=100" + (f"&start_cursor={cursor}" if cursor else "")
                r = self.client.request("GET", q)
                blocks += r.get("results") or []
                if not r.get("has_more"):
                    break
                cursor = r.get("next_cursor")
            out.append((page_title(page) or "제목 없는 노션 페이지", blocks_to_text(blocks), page.get("url") or ""))
        return out
