"""조립 지점(composition root): 환경 변수로 어댑터를 고르고 서비스에 주입한다.

로컬 실행:   python -m dmi.main            (AI: Claude Code CLI 직접 호출, 없으면 가짜 AI)
Docker:      DMI_AI=bridge, DMI_BRIDGE_URL=http://host.docker.internal:8790
"""
from __future__ import annotations

import os
import sys
import threading
from datetime import datetime

from dmi.adapters.ai_claude import ClaudeBridgeAi, ClaudeCliAi, default_model, find_claude_bin
from dmi.adapters.ai_fake import FakeAi
from dmi.adapters.ai_fallback import FallbackAi
from dmi.adapters.blob_store import FileBlobStore
from dmi.adapters.extractors import DefaultExtractor
from dmi.adapters.http_api import Api, make_server
from dmi.adapters.link_fetcher import HttpLinkFetcher
from dmi.adapters.notion import NotionApi
from dmi.adapters.sqlite_repo import SqliteRepository
from dmi.adapters.worker import ThreadWorker
from dmi.services import Services

HERE = os.path.dirname(os.path.abspath(__file__))


class SystemClock:
    def now(self):
        return datetime.now().isoformat(timespec="seconds")


class App:
    def __init__(self, services, worker, server, ai):
        self.services, self.worker, self.server, self.ai = services, worker, server, ai
        self.port = server.server_address[1]
        self._t = None

    def start(self):
        resume = [j.id for j in self.services.repo.jobs_to_resume()]
        self.worker.start(self.services.processor, resume)
        self._t = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._t.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.stop()
        self.services.repo.close()


def load_env_file(path):
    """app/.env의 KEY=VALUE를 읽어 아직 없는 환경 변수만 채운다(노션 토큰 등을 한 곳에). 값은 출력하지 않는다."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = (x.strip() for x in line.split("=", 1))
                os.environ.setdefault(k, v.strip("'\""))
    except FileNotFoundError:
        pass


def choose_ai():
    """진짜 AI는 FallbackAi로 감싼다: 실패하면 규칙 정리로 대신(시연이 끊기지 않게). DMI_AI_FALLBACK=0이면 끔."""
    ai = _choose_ai()
    if isinstance(ai, FakeAi) or os.environ.get("DMI_AI_FALLBACK", "1") == "0":
        return ai
    return FallbackAi(ai, FakeAi())


def _choose_ai():
    mode = os.environ.get("DMI_AI", "auto").lower()
    url = os.environ.get("DMI_BRIDGE_URL")
    if mode == "fake":
        return FakeAi()
    if mode == "bridge" or (mode == "auto" and url):
        return ClaudeBridgeAi(url or "http://host.docker.internal:8790", os.environ.get("DMI_BRIDGE_TOKEN", ""))
    bin_ = find_claude_bin()
    if bin_:
        return ClaudeCliAi(bin_, model=default_model())
    if mode == "cli":
        sys.exit("Claude Code CLI(claude)를 찾지 못했어요. DMI_CLAUDE_BIN으로 경로를 알려 주세요.")
    print("! Claude CLI를 찾지 못해 가짜 AI(FakeAi)로 실행해요.")
    return FakeAi()


def build_app(data_dir, web_dir, ai, host="127.0.0.1", port=8780) -> App:
    os.makedirs(data_dir, exist_ok=True)
    repo = SqliteRepository(os.path.join(data_dir, "dmi.sqlite3"))
    worker = ThreadWorker()
    services = Services(repo=repo, blobs=FileBlobStore(os.path.join(data_dir, "originals")), extractor=DefaultExtractor(),
                        ai=ai, clock=SystemClock(), worker=worker, links=HttpLinkFetcher())
    health = ai.health if hasattr(ai, "health") else None
    notion = NotionApi(token=os.environ.get("DMI_NOTION_TOKEN", "").strip() or None)   # 토큰은 사용자가 .env에
    api = Api(services, web_dir, ai_name=getattr(ai, "name", "ai"), ai_health=health, notion=notion)
    return App(services, worker, make_server(api, host, port), ai)


def main():
    load_env_file(os.path.join(os.path.dirname(HERE), ".env"))
    data = os.environ.get("DMI_DATA") or os.path.join(os.path.dirname(HERE), "data")
    web = os.environ.get("DMI_WEB") or os.path.join(os.path.dirname(HERE), "web")
    host, port = os.environ.get("DMI_HOST", "127.0.0.1"), int(os.environ.get("DMI_PORT", "8780"))
    ai = choose_ai()
    app = build_app(data, web, ai, host, port)
    app.start()
    print(f"Drop My Info 실행 중 → http://127.0.0.1:{app.port}   (AI: {ai.name}, 데이터: {os.path.abspath(data)})")
    print("끄려면 Ctrl+C")
    try:
        app._t.join()
    except KeyboardInterrupt:
        app.stop()


if __name__ == "__main__":
    main()
