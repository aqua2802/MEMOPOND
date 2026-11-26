"""AiAnalyzer 포트의 Claude 구현.
- ClaudeCliAi   : 같은 PC에서 Claude Code CLI(`claude -p`, 내 구독 로그인)를 직접 부른다(로컬 실행, 호스트 브리지 내부).
- ClaudeBridgeAi: Docker 컨테이너 → 호스트 AI 브리지(HTTP)로 부탁한다. 컨테이너에는 구독 토큰이 없다.
API 키·호출당 과금 없음."""
from __future__ import annotations

import base64
import glob
import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import date

from dmi.domain import AiError, extract_json

MAX_TEXT = 12000

PROMPT = """너는 개인 자료 정리 도우미다. 아래 자료를 읽고 JSON 객체 하나만 출력해. 설명이나 다른 말은 쓰지 마.
스키마:
{{"title": "자료를 다시 찾기 쉬운 한국어 제목(40자 이내)",
 "summary": ["핵심 3줄 요약", "...", "..."],
 "category": "study | team | work | design | life | travel 중 하나",
 "tags": ["검색에 쓸 짧은 태그, 최대 6개"],
 "entities": {{"사람": [], "기관": [], "날짜": []}},
 "deadlines": [{{"kind": "due|expire|renew|warranty|valid|return|exam|event", "at": "YYYY-MM-DDTHH:MM", "quote": "근거 문장"}}],
 "todos": [{{"title": "내가 해야 할 일(짧게, 날짜 빼고)", "at": "YYYY-MM-DDTHH:MM", "quote": "근거 문장"}}],
 "timetable": "이미지가 수업 시간표면 true, 아니면 false",
 "timetable_courses": ["시간표일 때만: 과목 이름만(요일·시간·강의실·교수 빼고, 같은 과목은 한 번)"],
 "keys": ["나중에 이 자료를 찾을 때 떠올릴 만한데 본문에는 없는 말: 비슷한 말, 상위 개념, 영어 표현 (최대 10개, 각 15자 이내)"],
 "text": "이미지일 때만 이미지 속 글자를 전부 옮겨 적기, 아니면 빈 문자열"}}
카테고리 뜻: study 수업·학습, team 팀플·동아리, work 일·알바, design 디자인 레퍼런스, life 생활·돈, travel 여행·취미.
{extra}[전화번호] 같은 대괄호 표시는 개인정보를 가린 것이니 추측하지 마. 기한이 없으면 deadlines는 빈 배열. todos는 단톡방 공지·카톡처럼 내가 할 일이 적힌 자료일 때만 채우고, 아니면 빈 배열.
오늘 날짜: {today}
파일 이름: {name}
{body}"""


def build_prompt(name: str, text: str, today: str, image_path: str | None, extra_categories=None, courses=None) -> str:
    if image_path:
        body = f"이미지 파일: {image_path}\nRead 도구로 이 파일 하나만 열어서 읽어."
    else:
        body = f"--- 자료 시작 ---\n{(text or '')[:MAX_TEXT]}\n--- 자료 끝 ---"
    extra = ""
    if extra_categories:   # 사용자가 만든 연못도 category 값으로 고를 수 있다
        extra = "사용자가 만든 카테고리도 쓸 수 있어(더 잘 맞으면 이걸 골라): " + ", ".join(f"{k} {n}" for k, n in extra_categories) + "\n"
    if courses:   # 🎓 시간표 과목 중에서 고르게(본문에 과목 이름이 없어도)
        extra += ("내 시간표 과목: " + ", ".join(courses) + ". 수업 자료면 JSON에 \"course\": 이 중 하나를 그대로 적고, "
                  "아니면 \"course\": \"\"\n")
    return PROMPT.format(today=today, name=name, body=body, extra=extra)


COMPOSE_PROMPT = """너는 내 자료 정리 도우미다. 아래는 내가 고른 자료들을 날짜(또는 주차) 순으로 묶은 정리 글 초안이다.
읽기 좋은 정리 문서로 다듬어 JSON 객체 하나만 출력해. 설명이나 다른 말은 쓰지 마.
규칙: 섹션 제목(##)과 순서는 그대로 둔다. 각 섹션은 2~5줄의 짧은 한국어 문장으로. 초안에 없는 사실·날짜·숫자는 지어내지 않는다.
첫 섹션 '한눈에'에는 전체를 2~3줄로 요약한다.
스키마: {{"title": "문서 제목(30자 이내)", "secs": [{{"h": "섹션 제목", "lines": ["문장", "..."]}}]}}
--- 초안 시작 ---
{draft}
--- 초안 끝 ---"""


def parse_cli_output(stdout: str) -> dict:
    try:
        outer = json.loads(stdout)
    except ValueError:
        raise AiError("Claude CLI 출력이 JSON이 아니에요")
    if not isinstance(outer, dict) or outer.get("is_error"):
        raise AiError(f"Claude가 오류를 냈어요: {str(outer.get('result') if isinstance(outer, dict) else outer)[:120]}")
    return extract_json(str(outer.get("result", "")))


def _subprocess_runner(args, stdin, timeout, cwd):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def default_model() -> str | None:
    """연동 AI 모델: 기본은 가장 저렴한 haiku(분류·요약·이미지 읽기에 충분, 구독 한도를 아낌).
    DMI_CLAUDE_MODEL=sonnet 처럼 바꿀 수 있고, default면 Claude Code 기본 모델."""
    m = (os.environ.get("DMI_CLAUDE_MODEL") or "haiku").strip()
    return None if m.lower() == "default" else m


def find_claude_bin() -> str | None:
    """DMI_CLAUDE_BIN → PATH의 claude → (Windows) Claude 데스크톱 앱에 들어 있는 Claude Code."""
    env = os.environ.get("DMI_CLAUDE_BIN")
    if env and os.path.isfile(env):   # 없는 파일을 가리키면 자동 탐색으로 넘어간다(앱 업데이트로 경로가 바뀌는 경우)
        return env
    found = shutil.which("claude")
    if found:
        return found
    la = os.environ.get("LOCALAPPDATA")
    if la:
        cands = glob.glob(os.path.join(la, "Claude-Data", "*", "claude-code", "*", "*", "claude.exe")) + \
            glob.glob(os.path.join(la, "AnthropicClaude", "**", "claude.exe"), recursive=True)
        if cands:
            return max(cands, key=os.path.getmtime)
    return None


class ClaudeCliAi:
    name = "claude-cli"

    def __init__(self, claude_bin: str, runner=_subprocess_runner, model: str | None = None, timeout: int = 180,
                 today=lambda: date.today().isoformat(), exists=None, finder=None):
        self.bin, self.runner, self.model, self.timeout, self.today = claude_bin, runner, model, timeout, today
        self.exists = exists or (lambda p: bool(p) and (os.path.isfile(p) or bool(shutil.which(p))))
        self.finder = finder or find_claude_bin

    def _resolve_bin(self):
        """호출할 때마다 확인: 실행 파일이 사라졌으면(Claude 앱 업데이트로 버전 폴더가 바뀜) 다시 찾는다."""
        if self.exists(self.bin):
            return
        found = self.finder()
        if not found or not self.exists(found):
            raise AiError("Claude Code CLI를 찾지 못했어요(설치·업데이트 상태를 확인해 주세요)")
        self.bin = found

    def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
        self._resolve_bin()
        with tempfile.TemporaryDirectory(prefix="dmi-ai-") as work:
            image_path = None
            if image:
                image_path = os.path.join(work, f"input.{image_ext or 'png'}")
                with open(image_path, "wb") as f:
                    f.write(image)
            args = [self.bin, "-p", "--output-format", "json"]
            if image_path:
                args += ["--allowedTools", "Read"]
            if self.model:
                args += ["--model", self.model]
            prompt = build_prompt(name=name, text=text, today=self.today(), image_path=image_path, extra_categories=extra_categories, courses=courses)
            try:
                code, out, err = self.runner(args, prompt, self.timeout, work)
            except subprocess.TimeoutExpired:
                raise AiError("Claude 응답이 너무 오래 걸려요(시간 초과)")
            except OSError as e:
                raise AiError(f"Claude CLI를 실행하지 못했어요: {e}")
            if code != 0:
                msg = (err or out or "").strip()
                try:
                    msg = str(json.loads(out).get("result") or msg)
                except (ValueError, AttributeError):
                    pass
                if "logged in" in msg.lower() or "/login" in msg:
                    raise AiError("Claude Code에 로그인되어 있지 않아요. 터미널에서 `claude` 실행 → /login 후 다시 시도")
                raise AiError(f"Claude CLI 실패(코드 {code}): {msg[:160]}")
            return parse_cli_output(out)


def _cli_compose(self, title, draft):
    """ClaudeCliAi.compose: 정리 글 초안을 AI가 다듬는다(사실은 그대로)."""
    self._resolve_bin()
    args = [self.bin, "-p", "--output-format", "json"] + (["--model", self.model] if self.model else [])
    with tempfile.TemporaryDirectory(prefix="dmi-ai-") as work:
        try:
            code, out, err = self.runner(args, COMPOSE_PROMPT.format(draft=draft[:MAX_TEXT]), self.timeout, work)
        except subprocess.TimeoutExpired:
            raise AiError("Claude 응답이 너무 오래 걸려요(시간 초과)")
        except OSError as e:
            raise AiError(f"Claude CLI를 실행하지 못했어요: {e}")
    if code != 0:
        raise AiError(f"Claude CLI 실패(코드 {code})")
    return parse_cli_output(out)


ClaudeCliAi.compose = _cli_compose


class ClaudeBridgeAi:
    name = "claude-bridge"

    def __init__(self, url: str, token: str, timeout: int = 200):
        self.url, self.token, self.timeout = url.rstrip("/"), token, timeout

    def analyze(self, name, text, image, image_ext, extra_categories=None, courses=None):
        body = json.dumps({"name": name, "text": text, "image_ext": image_ext, "extra_categories": extra_categories or [], "courses": courses or [],
                           "image_b64": base64.b64encode(image).decode() if image else None}).encode()
        req = urllib.request.Request(self.url + "/analyze", data=body, method="POST",
                                     headers={"Content-Type": "application/json", "X-DMI-Token": self.token})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                res = json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error", "")
            except ValueError:
                msg = ""
            raise AiError(f"AI 브리지 오류({e.code}) {msg}".strip())
        except (urllib.error.URLError, OSError, ValueError):
            raise AiError("AI 브리지에 연결할 수 없어요(호스트에서 브리지를 켜 주세요)")
        if not res.get("ok"):
            raise AiError(res.get("error") or "AI 브리지 오류")
        return res["data"]

    def compose(self, title, draft):
        req = urllib.request.Request(self.url + "/compose", data=json.dumps({"title": title, "draft": draft}).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-DMI-Token": self.token})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                res = json.loads(r.read())
        except (urllib.error.URLError, OSError, ValueError):
            raise AiError("AI 브리지에 연결할 수 없어요")
        if not res.get("ok"):
            raise AiError(res.get("error") or "AI 브리지 오류")
        return res["data"]

    def health(self) -> bool:
        try:
            with urllib.request.urlopen(self.url + "/health", timeout=3) as r:
                return r.status == 200
        except OSError:
            return False
