"""도메인: 순수 로직(I/O 없음). 자료·작업 모델, 프라이버시 가드, AI 결과 정규화, 검색 도우미."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime

CATEGORIES = ("study", "team", "work", "design", "life", "travel")
CATEGORY_INFO = {"study": ("수업·학습", "#4f7fc4"), "team": ("팀플·동아리", "#e8742c"), "work": ("일·알바", "#d6a234"),
                 "design": ("디자인", "#e98a8a"), "life": ("생활·돈", "#6fae86"), "travel": ("여행·취미", "#4fb3c3")}
EXTRA_COLORS = ("#c98b5a", "#8fa65b", "#5aa89a", "#b9b16a", "#6c93a8", "#d1876e")   # 새 연못 색(보라 제외)
BOWL_MAX = 5
DEADLINE_KINDS = ("due", "expire", "renew", "warranty", "valid", "return", "exam", "event")
ENTITY_KEYS = ("사람", "기관", "날짜")
IMAGE_KINDS = ("photo", "shot", "kakao", "insta")

# 처리 단계: 대기 → 추출 → AI 정리 → 색인 → 완료/실패
STAGE_QUEUED, STAGE_EXTRACT, STAGE_AI, STAGE_INDEX, STAGE_DONE = 0, 1, 2, 3, 4
STATE_RUN, STATE_DONE, STATE_FAIL = "run", "done", "fail"
STATE_ASK = "ask"   # 같은 자료: 그래도 넣을지 물어보는 중


class DmiError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 한국어 메시지를 가진 오류."""


class ExtractionError(DmiError):
    pass


class AiError(DmiError):
    pass


class NotFound(DmiError):
    pass


@dataclass
class Item:
    id: str
    kind: str
    title: str
    original_name: str
    blob_path: str
    sha256: str
    size: int
    created_at: str
    source: str = "파일"
    mime: str = ""
    memo: str = ""
    summary: list = field(default_factory=list)
    category: str | None = None
    course: str | None = None
    week: int | None = None
    tags: list = field(default_factory=list)
    entities: dict = field(default_factory=dict)
    deadlines: list = field(default_factory=list)
    guard: dict = field(default_factory=dict)
    edited: list = field(default_factory=list)
    deleted_at: str | None = None
    bowl: bool = False
    todos: list = field(default_factory=list)   # 💬 할 일 제안 {title, at, quote, status, itemId?}
    private: bool = False                         # 🛡 잠금 보관함(PIN을 정하면 내용을 숨김)
    role: str = ""                                # "timetable" = 시간표 사진(학업 모드를 설정한 자료)
    keys: list = field(default_factory=list)      # 🔎 검색 단서: 본문에 없는 비슷한 말·상위 개념·영어(4번째 보관 형태)


@dataclass
class Job:
    id: str
    item_id: str
    name: str
    kind: str
    created_at: str
    updated_at: str
    stage: int = STAGE_QUEUED
    state: str = STATE_RUN
    error: str = ""
    tries: int = 1
    dupe: bool = False


@dataclass
class Note:
    id: str
    item_id: str
    text: str
    created_at: str
    updated_at: str | None = None


# ---------- 형식 ----------
_EXT_KIND = {"pdf": "pdf", "docx": "docx", "xlsx": "xlsx", "csv": "csv", "txt": "text", "md": "text",
             "markdown": "text", "jpg": "photo", "jpeg": "photo", "heic": "photo"}


def guess_kind(name: str) -> str | None:
    if "." not in name:
        return None
    ext = name.rsplit(".", 1)[1].lower()
    if ext in ("png", "webp", "gif"):
        if re.search(r"카톡|kakao|단톡", name, re.I):
            return "kakao"
        if re.search(r"insta|인스타", name, re.I):
            return "insta"
        return "shot"
    return _EXT_KIND.get(ext)


# ---------- 🛡 프라이버시 가드 ----------
def _digits_at_least(n):
    return lambda m: sum(ch.isdigit() for ch in m.group(0)) >= n


_GUARD_RULES = [
    ("주민등록번호", re.compile(r"(?<!\d)\d{6}\s?-\s?[1-4]\d{6}(?!\d)"), None),
    ("전화번호", re.compile(r"(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)"), None),
    # 일반전화(02, 031~064 지역번호, 070) · 괄호 지역번호 · 대표번호(15xx~19xx-xxxx)
    ("전화번호", re.compile(r"(?<!\d)\(?(?:02|0[3-6][1-5]|070)\)?[-\s.)]?\d{3,4}[-\s.]\d{4}(?!\d)"), None),
    ("전화번호", re.compile(r"(?<!\d)1[5-9]\d{2}[-.]\d{4}(?!\d)"), None),
    ("이메일", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    ("계좌번호", re.compile(r"(?<!\d)\d{2,6}-\d{2,6}-\d{2,8}(?:-\d{1,4})?(?!\d)"), _digits_at_least(10)),
    ("학번", re.compile(r"(?<!\d)20\d{8}(?!\d)"), None),
]


def guard(text: str) -> tuple[str, dict]:
    """민감정보를 [종류]로 가린 사본과 {종류: 개수}를 돌려준다. AI로는 가린 사본만 보낸다."""
    found: dict[str, int] = {}
    for kind, rx, check in _GUARD_RULES:
        def sub(m, kind=kind, check=check):
            if check and not check(m):
                return m.group(0)
            found[kind] = found.get(kind, 0) + 1
            return f"[{kind}]"
        text = rx.sub(sub, text)
    return text, found


# ---------- AI 결과 ----------
def extract_json(text: str) -> dict:
    """AI 답에서 첫 번째 JSON 객체를 꺼낸다(코드 울타리·앞뒤 설명 허용)."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text or ""):
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    raise AiError("AI 답에서 JSON을 찾지 못했어요")


def _str_list(v, limit):
    if isinstance(v, str):
        v = v.splitlines()
    if not isinstance(v, list):
        return []
    out = []
    for x in v:
        if isinstance(x, (str, int, float)):
            s = str(x).strip()
            if s:
                out.append(s)
    return out[:limit]


def _valid_dt(s) -> bool:
    if not isinstance(s, str):
        return False
    try:
        datetime.fromisoformat(s)
        return True
    except ValueError:
        return False


def normalize_analysis(raw: dict, fallback_title: str, categories=CATEGORIES) -> dict:
    """AI가 준 값을 믿지 않고 형식을 맞춘다. 이상한 값은 버리거나 기본값으로."""
    raw = raw if isinstance(raw, dict) else {}
    title = raw.get("title") if isinstance(raw.get("title"), str) else ""
    title = title.strip()[:80] or fallback_title[:80]
    tags, seen = [], set()
    for t in _str_list(raw.get("tags"), 20) if isinstance(raw.get("tags"), list) else []:
        t = t.lstrip("#").strip()[:30]
        if t and t.lower() not in seen:
            seen.add(t.lower())
            tags.append(t)
    ents = {}
    if isinstance(raw.get("entities"), dict):
        for k in ENTITY_KEYS:
            vals = raw["entities"].get(k)
            if isinstance(vals, list):
                vals = _str_list(vals, 10)
                if vals:
                    ents[k] = vals
    dls = []
    for d in raw.get("deadlines") or []:
        if isinstance(d, dict) and d.get("kind") in DEADLINE_KINDS and _valid_dt(d.get("at")):
            dls.append({"kind": d["kind"], "at": d["at"], "quote": str(d.get("quote") or "")[:200]})
    cat = raw.get("category")
    todos = []
    for t in raw.get("todos") or []:
        if isinstance(t, dict) and isinstance(t.get("title"), str) and t["title"].strip() and _valid_dt(t.get("at")):
            todos.append({"title": t["title"].strip()[:60], "at": t["at"], "quote": str(t.get("quote") or "")[:200]})
    keys, seenk = [], set()
    for k in raw.get("keys") or [] if isinstance(raw.get("keys"), list) else []:
        if isinstance(k, str) and k.strip() and k.strip().lower() not in seenk:
            seenk.add(k.strip().lower())
            k = k.strip().lstrip("#")
            if len(k) > 30:   # 너무 길면 단어 단위로 자름(영어 표현이 중간에 끊기지 않게)
                k = (k[:30].rsplit(" ", 1)[0] if " " in k[:30] else k[:30]).strip()
            keys.append(k)
    tt_courses = raw.get("timetable_courses")
    tt_courses = parse_timetable("\n".join(str(x) for x in tt_courses if isinstance(x, (str, int)))) if isinstance(tt_courses, list) else []
    return {
        "timetable": raw.get("timetable") is True,
        "timetable_courses": tt_courses,
        "keys": keys[:12],
        "course": raw.get("course").strip()[:30] if isinstance(raw.get("course"), str) and raw.get("course").strip() else None,
        "todos": todos[:8],
        "title": title,
        "summary": _str_list(raw.get("summary"), 3),
        "category": cat if cat in categories else None,
        "tags": tags[:8],
        "entities": ents,
        "deadlines": dls[:10],
        "text": raw.get("text").strip() if isinstance(raw.get("text"), str) else "",
    }


# ---------- 검색 ----------
def split_terms(q: str) -> list[str]:
    out = []
    for t in (q or "").split():
        if t not in out:
            out.append(t)
    return out[:8]


def find_ranges(text: str, term: str) -> list[tuple[int, int]]:
    if not term:
        return []
    low, t = text.lower(), term.lower()
    out, i = [], low.find(t)
    while i >= 0:
        out.append((i, i + len(t)))
        i = low.find(t, i + len(t))
    return out


# ---------- 🔎 검색 단서(규칙): AI가 없을 때도 '비슷한 뜻' 검색이 되게 ----------
RELATED = {   # 상위 개념: 이 말들이 본문에 있으면 그 개념을 단서로
    "시험": ["기말", "중간고사", "퀴즈", "시험 범위", "범위 안내", "exam"],
    "과제": ["제출", "보고서", "레포트", "리포트", "실습"],
    "공부": ["강의", "강의노트", "주차", "수업"],
    "돈": ["급여", "관리비", "회비", "영수증", "장학금", "납부", "입금", "원,"],
    "여행": ["숙소", "항공", "기차", "체크인", "호텔", "오사카"],
    "발표": ["리허설", "캡스톤", "시연", "ppt"],
    "회의": ["회의록", "역할 분담", "팀플"],
    "마감": ["까지", "기한", "D-"],
    "모집": ["지원", "모집기간", "수습"],
}


def related_keys(text: str) -> list[str]:
    t = (text or "").lower()
    return [k for k, words in RELATED.items() if k not in t and any(w.lower() in t for w in words)]


# ---------- 🔗 링크 ----------
def check_link(url: str) -> str:
    """http(s) 주소만. 내 PC·사설망 주소는 가져오지 않는다(서버가 엉뚱한 내부 주소를 부르지 않게)."""
    import ipaddress
    import urllib.parse
    url = (url or "").strip()
    if url.lower().startswith("www."):
        url = "https://" + url
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("http:// 또는 https:// 로 시작하는 링크만 넣을 수 있어요")
    host = u.hostname.lower()
    if host == "localhost" or host.endswith(".local"):
        raise ValueError("내 PC 안쪽 주소는 링크로 넣을 수 없어요")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            raise ValueError("내 PC 안쪽 주소는 링크로 넣을 수 없어요")
    except ValueError as e:
        if "내 PC" in str(e):
            raise
    return url[:2000]


# ---------- ⏰ 기한 규칙 추출 (AI가 없거나 실패해도 동작) ----------
_MD = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일|(?<![\d./])(\d{1,2})/(\d{1,2})(?![\d/])")
_HM = re.compile(r"(\d{1,2}):(\d{2})|(오전|오후)?\s*(\d{1,2})\s*시(?!간)")
_REL = {"오늘": 0, "내일": 1, "모레": 2}


def _dl_kind(line):
    if re.search(r"시험|퀴즈|중간고사|기말고사|기말 시험", line):
        return "exam"
    if re.search(r"반납|환불", line):
        return "return"
    if re.search(r"만료|유효기간", line):
        return "expire"
    return "due"


def find_deadlines(text: str, today: str) -> list[dict]:
    """한 줄에 기한 하나: ‘12월 6일’, ‘12/3 18:00’, ‘오늘·내일·모레’, ‘D-3’. 시간이 없으면 23:59."""
    from datetime import timedelta
    base = datetime.fromisoformat(today[:10])
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        day = None
        m = _MD.search(line)
        if m:
            mo, d = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(3)), int(m.group(4)))
            try:
                day = datetime(base.year, mo, d)
                if day < base - timedelta(days=30):   # 한참 지난 날짜면 내년
                    day = datetime(base.year + 1, mo, d)
            except ValueError:
                day = None
        if day is None:
            m2 = re.search(r"D-(\d{1,3})", line, re.I)
            rel = next((v for k, v in _REL.items() if k in line), None)
            if m2:
                day = base + timedelta(days=int(m2.group(1)))
            elif rel is not None and re.search(r"까지|마감|제출|반납|시험", line):
                day = base + timedelta(days=rel)
        if day is None:
            continue
        hh, mm = 23, 59
        t = _HM.search(line[m.end():] if m else line) if m else _HM.search(line)
        if t:
            if t.group(1):
                hh, mm = int(t.group(1)), int(t.group(2))
            else:
                hh, mm = int(t.group(4)), 0
                if t.group(3) == "오후" and hh < 12:
                    hh += 12
        if not (0 <= hh < 24 and 0 <= mm < 60):
            hh, mm = 23, 59
        out.append({"kind": _dl_kind(line), "at": f"{day:%Y-%m-%d}T{hh:02d}:{mm:02d}", "quote": line[:200]})
    return out[:10]


_DATE_PHRASE = re.compile(r"\s*(\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}/\d{1,2}|오늘|내일|모레|D-\d{1,3})"
                          r"(\s*(\d{1,2}:\d{2}|(오전|오후)?\s*\d{1,2}\s*시))?\s*(까지|마감)?", re.I)


def todo_title(line: str) -> str:
    """‘최종 보고서 12월 6일까지 제출’ → ‘최종 보고서 제출’ (날짜·까지를 빼고 할 일만)."""
    t = _DATE_PHRASE.sub(" ", re.sub(r"^\s*[\[(][^\])]*[\])]\s*", "", line))
    return re.sub(r"\s+", " ", t).strip(" -·:,")[:60]


def suggest_todos(name: str, text: str, deadlines: list) -> list:
    """공지·단톡·카톡처럼 할 일이 여러 개 적힌 글이면 기한마다 할 일 제안."""
    if len(deadlines) < 2 and not re.search(r"공지|단톡|카톡|kakao", f"{name} {text}", re.I):
        return []
    out = []
    for d in deadlines:
        t = todo_title(d["quote"])
        if t:
            out.append({"title": t, "at": d["at"], "quote": d["quote"]})
    return out


# ---------- 🎓 학업 모드 ----------
COURSE_COLORS = ("#ffb84a", "#e98a8a", "#7fd18a", "#4fb3c3", "#efe3c6", "#c98b5a", "#8fa65b", "#6c93a8")   # 학사모 술 색
MAX_WEEK = 16
_ROOM = re.compile(r"(동|호|관|실|강의실)$")
_DAY = re.compile(r"^[월화수목금토일](요일)?$")
_PROF = re.compile(r"(교수|교수님|강사|조교)$")
_HEAD = {"시간표", "시간", "교시", "요일", "과목", "과목명", "강의실", "장소", "비고", "학기", "수업", "강의", "담당", "학점", "이름", "시간표입니다"}   # 표 머리글


def parse_timetable(text: str) -> list[str]:
    """시간표 글(복사한 표, 한 줄에 한 수업, 쉼표 목록)에서 과목 이름만 뽑는다. 요일·시간·강의실은 버린다."""
    out = []
    for seg in re.split(r"[\n,;/|]+", text or ""):
        seg = re.sub(r"\(.*?\)|\[.*?\]", " ", seg)
        seg = re.sub(r"[가-힣A-Za-z]{2,4}\s*(교수님|교수|강사|조교)(?![가-힣])", " ", seg)   # '김민수 교수' 통째로
        seg = re.sub(r"\d{1,2}:\d{2}(\s*[-~]\s*\d{1,2}:\d{2})?", " ", seg)
        toks = [t.strip(":：·-•*") for t in seg.split()]   # '요일:'처럼 붙은 문장부호 떼기
        toks = [t for t in toks if t and not _DAY.match(t) and not re.search(r"\d", t) and not _ROOM.search(t) and not _PROF.search(t) and t not in _HEAD
                and re.search(r"[가-힣A-Za-z]{2,}", t)]
        name = " ".join(toks).strip()[:30]
        if name and name not in out:
            out.append(name)
    return out[:20]


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s or "").lower()


def course_of(text: str, courses) -> str | None:
    """글에 나오는 과목(띄어쓰기 무시). 여러 개면 가장 긴 이름(‘컴퓨터네트워크’ > ‘네트워크’)."""
    t = _squash(text)
    for c in sorted(courses, key=lambda c: -len(_squash(c))):
        if _squash(c) and _squash(c) in t:
            return c
    return None


def week_of(text: str, created_at: str, semester_start: str | None) -> int | None:
    """본문의 ‘N주차’가 먼저, 없으면 넣은 날짜와 개강일로 계산(1~16주)."""
    m = re.search(r"(\d{1,2})\s*주\s*차", text or "")
    if m and 1 <= int(m.group(1)) <= MAX_WEEK:
        return int(m.group(1))
    if not semester_start:
        return None
    try:
        d = (datetime.fromisoformat(created_at[:10]) - datetime.fromisoformat(semester_start[:10])).days
    except ValueError:
        return None
    w = d // 7 + 1
    return w if 1 <= w <= MAX_WEEK else None


def semester_start(today: str) -> str:
    """지금 학기의 개강일 어림값: 8~12월 → 9/1(2학기), 1~2월 → 작년 9/1, 3~7월 → 3/2(1학기)."""
    d = datetime.fromisoformat(today[:10])
    if d.month >= 8:
        return f"{d.year}-09-01"
    if d.month <= 2:
        return f"{d.year - 1}-09-01"
    return f"{d.year}-03-02"


def apply_study(it: "Item", text: str, study: dict | None, ai_course: str | None = None) -> bool:
    """시간표가 있으면 과목·주차를 붙인다. 직접 고친 과목은 그대로 둔다. 바뀌면 True."""
    if not study or not study.get("courses"):
        return False
    before = (it.course, it.week, it.category)
    names = [c["name"] for c in study["courses"]]
    hay = f"{it.title}\n{text}"
    if "course" not in it.edited:   # 수업 자료가 아니면 제목에 과목이 있을 때만(본문에 '운영체제 교재'만 나오는 반납 메모 등)
        first = (text or "").strip().split("\n", 1)[0]   # 본문 첫 줄 = 보통 내가 쓴 원래 제목
        it.course = course_of(hay if it.category in ("study", None) else f"{it.title}\n{first}", names)
        if not it.course and ai_course in names and it.category in ("study", None):   # 이름이 안 나와도 AI가 시간표 과목 중에서 고름
            it.course = ai_course
    it.week = week_of(hay, it.created_at, study.get("semesterStart")) if it.course else None
    if it.course and not it.category:
        it.category = "study"
    return before != (it.course, it.week, it.category)


FIELD_WEIGHT = {"title": 10, "tags": 8, "summary": 6, "memo": 6, "note": 6, "keys": 4, "block": 3}
