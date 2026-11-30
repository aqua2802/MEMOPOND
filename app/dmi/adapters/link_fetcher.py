"""LinkFetcher 포트의 HTTP 구현: 링크 주소로 제목·설명·본문 일부를 가져온다(표준 라이브러리만).

- 유튜브는 oEmbed(로그인·키 없이 영상 제목과 채널)를 쓴다.
- 실패해도 예외를 내지 않고 빈 dict를 돌려준다 → 링크는 주소만이라도 저장된다.
- 내가 넣은 링크만 가져온다. 쿠키·개인정보는 보내지 않는다(평범한 User-Agent만)."""
from __future__ import annotations

import html as _html
import json
import re
import shutil
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (DropMyInfo link preview)"
MAX_BYTES = 600_000


def youtube_id(url: str) -> str | None:
    u = urllib.parse.urlsplit(url)
    host = (u.hostname or "").lower()
    if host.endswith("youtu.be"):
        return u.path.strip("/").split("/")[0] or None
    if "youtube.com" in host:
        q = urllib.parse.parse_qs(u.query).get("v")
        if q:
            return q[0]
        m = re.match(r"/(?:shorts|embed|live)/([\w-]+)", u.path)
        return m.group(1) if m else None
    return None


def _meta(doc: str, *names) -> str:
    for n in names:
        m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']*)' % re.escape(n), doc, re.I) or \
            re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']%s["\']' % re.escape(n), doc, re.I)
        if m:
            return _html.unescape(m.group(1)).strip()
    return ""


def parse_html(doc: str) -> dict:
    m = re.search(r"<title[^>]*>(.*?)</title>", doc, re.I | re.S)
    title = _meta(doc, "og:title") or (_html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else "")
    body = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", doc, flags=re.I | re.S)
    body = re.sub(r"<head[^>]*>.*?</head>", " ", body, flags=re.I | re.S)
    text = _html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))).strip()
    return {"title": title[:120], "description": _meta(doc, "og:description", "description")[:300],
            "site": _meta(doc, "og:site_name")[:60], "text": text[:3000]}


def system_curl(url: str, timeout: float) -> bytes:
    """Windows 기본 curl.exe(시스템 인증서 저장소·중간 인증서 자동 확인)로 받기. 인증서 검증은 그대로 한다."""
    exe = shutil.which("curl") or shutil.which("curl.exe")
    if not exe:
        raise OSError("curl 없음")
    p = subprocess.run([exe, "-sSL", "--max-time", str(int(timeout)), "--max-filesize", str(MAX_BYTES), "-A", UA, url],
                       capture_output=True, timeout=timeout + 2)
    if p.returncode != 0:
        raise OSError(p.stderr.decode(errors="replace")[:120])
    return p.stdout[:MAX_BYTES]


class HttpLinkFetcher:
    def __init__(self, timeout: float = 6, urlopen=urllib.request.urlopen, curl=system_curl):
        self.timeout, self.urlopen, self.curl = timeout, urlopen, curl

    def _get(self, url: str) -> tuple[bytes, str]:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko,en;q=0.8"})
        try:
            with self.urlopen(req, timeout=self.timeout) as r:
                return r.read(MAX_BYTES), r.headers.get_content_charset() or "utf-8"
        except urllib.error.URLError as e:
            # 파이썬 인증서 묶음에 중간 인증서가 없는 PC가 있다 → 검증을 끄지 않고 시스템 curl로 다시
            if isinstance(getattr(e, "reason", None), ssl.SSLError):
                return self.curl(url, self.timeout), "utf-8"
            raise

    def fetch(self, url: str) -> dict:
        try:
            if youtube_id(url):
                raw, _ = self._get("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe=""))
                o = json.loads(raw)
                return {"title": str(o.get("title") or "")[:120], "description": f"유튜브 영상 · {o.get('author_name', '')}".strip(" ·"),
                        "site": "YouTube", "text": ""}
            raw, cs = self._get(url)
            return parse_html(raw.decode(cs, errors="replace"))
        except Exception:   # 인터넷이 없거나 막힌 사이트: 주소만 저장
            return {}
