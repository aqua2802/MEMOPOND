"""애플리케이션 서비스(유스케이스). 포트만 의존하고, 모든 의존성은 생성자로 주입받는다."""
from __future__ import annotations

import hashlib
import hmac
import mimetypes
import secrets
import time
from datetime import datetime
import re
import uuid

from dmi.domain import (AiError, semester_start, STATE_ASK, BOWL_MAX, check_link, COURSE_COLORS, MAX_WEEK, apply_study, parse_timetable, week_of, CATEGORIES, CATEGORY_INFO, EXTRA_COLORS, FIELD_WEIGHT, IMAGE_KINDS, STAGE_AI, STAGE_DONE, STAGE_EXTRACT, STAGE_INDEX,
                        STAGE_QUEUED, STATE_DONE, STATE_FAIL, STATE_RUN, DmiError, Item, Job, Note, NotFound,
                        find_ranges, guard, guess_kind, normalize_analysis, split_terms)

MAX_UPLOAD = 50 * 1024 * 1024
MAX_NOTE = 5000


def _id(prefix):
    return prefix + uuid.uuid4().hex[:12]


def _clean_name(name: str) -> str:
    name = re.sub(r"[\x00-\x1f/\\]", "_", (name or "").strip())
    return name[-120:]


def index_entries(it: Item, blocks, notes):
    out = [("title", "", it.title), ("summary", "요약", " ".join(it.summary)), ("tags", "태그", " ".join(it.tags)),
           ("memo", "저장 이유", it.memo), ("keys", "검색 단서", " ".join(it.keys))]
    out += [("note", "메모", n.text) for n in notes]
    out += [("block", loc, text) for loc, text in blocks]
    return out


class Processor:
    """작업 하나를 단계별로 처리한다: 대기 → 추출(+가드) → AI 정리 → 색인 → 완료/실패."""

    def __init__(self, repo, blobs, extractor, ai, clock, links=None):
        self.repo, self.blobs, self.extractor, self.ai, self.clock, self.links = repo, blobs, extractor, ai, clock, links

    def _link_blocks(self, it):
        """🔗 링크: 주소로 제목·설명·본문 일부를 가져와 블록으로(못 가져오면 주소만)."""
        url = self.blobs.read(it.blob_path).decode("utf-8", "replace").strip()
        info = (self.links.fetch(url) if self.links else {}) or {}
        blocks = [("제목", info["title"])] if info.get("title") else []
        blocks.append(("주소", url))
        if info.get("description"):
            blocks.append(("설명", info["description"]))
        text = info.get("text") or ""
        blocks += [(f"본문 {i + 1}", text[k:k + 400]) for i, k in enumerate(range(0, min(len(text), 2400), 400))]
        if info.get("title") and "title" not in it.edited:
            it.title = info["title"][:80]
        return blocks

    def _set(self, job, **kw):
        for k, v in kw.items():
            setattr(job, k, v)
        job.updated_at = self.clock.now()
        self.repo.save_job(job)

    def reindex(self, it: Item):
        self.repo.reindex(it.id, index_entries(it, self.repo.get_blocks(it.id), self.repo.list_notes(it.id)))

    def run_job(self, job_id: str):
        job = self.repo.get_job(job_id)
        if not job or job.state != STATE_RUN:
            return
        it = self.repo.get_item(job.item_id)
        try:
            if it is None:
                raise DmiError("자료가 지워졌어요")
            if job.stage <= STAGE_EXTRACT:
                self._set(job, stage=STAGE_EXTRACT)
                blocks = self._link_blocks(it) if it.source == "링크" else self.extractor.extract(self.blobs.abs_path(it.blob_path), it.kind)
                self.repo.replace_blocks(it.id, blocks)
                it.guard = guard("\n".join(t for _, t in blocks))[1]
                self.repo.save_item(it)
                self.reindex(it)          # AI가 실패해도 키워드 검색은 된다(NFR-04)
            if job.stage <= STAGE_AI:
                self._set(job, stage=STAGE_AI)
                self._analyze(it)
            self._set(job, stage=STAGE_INDEX)
            self.reindex(it)
            self._set(job, stage=STAGE_DONE, state=STATE_DONE, error="")
        except DmiError as e:
            self._set(job, state=STATE_FAIL, error=str(e))
        except Exception as e:  # 예상 못 한 오류도 작업 실패로 남기고 서버는 계속 돈다
            self._set(job, state=STATE_FAIL, error=f"알 수 없는 오류({type(e).__name__})")

    def _analyze(self, it: Item):
        blocks = self.repo.get_blocks(it.id)
        masked, _ = guard("\n".join(t for _, t in blocks))     # 🛡 가린 사본만 AI로
        image = self.blobs.read(it.blob_path) if it.kind in IMAGE_KINDS else None
        custom = [(c["key"], c["name"]) for c in self.repo.list_categories()]
        kw = {"extra_categories": custom} if custom else {}
        study = self.repo.get_setting("study")
        if study and study.get("courses"):
            kw["courses"] = [c["name"] for c in study["courses"]]
        raw = self.ai.analyze(name=it.original_name, text=masked, image=image, image_ext=it.blob_path.rsplit(".", 1)[-1], **kw)
        a = normalize_analysis(raw, fallback_title=it.title, categories=CATEGORIES + tuple(k for k, _ in custom))
        if image and a["text"] and not blocks:
            lines = [ln.strip() for ln in a["text"].splitlines() if ln.strip()]
            self.repo.replace_blocks(it.id, [(f"{i}줄", ln) for i, ln in enumerate(lines, 1)])
            it.guard = guard(a["text"])[1]
        keep = set(it.edited)   # 직접 고친 항목은 AI가 덮어쓰지 않는다(FR-LB-03)
        if "title" not in keep:
            it.title = a["title"]
        if "summary" not in keep and a["summary"]:
            it.summary = a["summary"]
        if "cat" not in keep:
            it.category = a["category"]
        if "tags" not in keep:
            it.tags = a["tags"]
        kept = [d for d in it.deadlines if d.get("status") == "approved"]   # 내가 확정한 기한은 남긴다
        it.entities = a["entities"]
        it.keys = a["keys"]
        it.deadlines = kept + [dict(d, status="suggested") for d in a["deadlines"] if d["at"] not in {k["at"] for k in kept}]
        if kept:   # 할 일 제안에서 만든 자료(기한 확정)는 또 제안하지 않는다
            it.todos = []
        elif all(t.get("status") == "suggested" for t in it.todos):   # 아직 고르지 않았을 때만 새 제안으로
            it.todos = [dict(t, status="suggested") for t in a["todos"]]
        apply_study(it, "\n".join(t for _, t in self.repo.get_blocks(it.id)), study, a["course"])   # 🎓
        self.repo.save_item(it)
        self._maybe_timetable(it, a, image)

    def _maybe_timetable(self, it, a, image):
        """🎓 시간표 사진이면(AI가 알아봄, 또는 파일 이름에 '시간표') 그 과목으로 학업 모드를 설정 → 기존 자료에 과목·주차."""
        study_svc = getattr(self, "study", None)
        if not (image and study_svc):
            return
        named = bool(re.search(r"시간표|timetable", it.original_name, re.I))
        if not (a["timetable"] or named):
            return
        names = a["timetable_courses"] if a["timetable"] and a["timetable_courses"] else parse_timetable(a["text"])
        if len(names) < 2:
            return
        it.role, it.course, it.week = "timetable", None, None
        if "course" not in it.edited:
            it.edited.append("course")      # 시간표 사진 자체에는 학사모를 씌우지 않음
        self.repo.save_item(it)
        cur = self.repo.get_setting("study") or {}
        study_svc.set({"semesterStart": cur.get("semesterStart") or semester_start(self.clock.now()), "courses": names})

    def reanalyze(self, item_id: str):
        it = self.repo.get_item(item_id)
        if not it:
            raise NotFound("없는 자료예요")
        self._analyze(it)
        self.reindex(it)


class IngestService:
    def __init__(self, repo, blobs, clock, worker, max_bytes=MAX_UPLOAD):
        self.repo, self.blobs, self.clock, self.worker, self.max_bytes = repo, blobs, clock, worker, max_bytes

    def ingest_file(self, name: str, data: bytes, memo: str = "", source: str = "파일", title: str | None = None,
                    deadlines=None, category=None, keep_title=False, ask_dupe=True, allow_dupe=False) -> Job:
        name = _clean_name(name)
        if not name:
            raise ValueError("파일 이름이 없어요")
        kind = guess_kind(name)
        if not kind:
            raise ValueError(f"지원하지 않는 형식이에요: {name}")
        if not data:
            raise ValueError("빈 파일이에요")
        if len(data) > self.max_bytes:
            raise ValueError(f"파일이 너무 커요(최대 {self.max_bytes // 1024 // 1024}MB)")
        now = self.clock.now()
        rel, sha = self.blobs.put(data, name.rsplit(".", 1)[-1])
        existing = None if allow_dupe else self.repo.find_by_sha(sha)
        if existing:   # 같은 자료(FR-IN-05): 새로 만들지 않고, 그래도 넣을지 물어본다(노션 다시 가져오기 등은 조용히 건너뜀)
            job = Job(id=_id("j"), item_id=existing.id, name=name, kind=existing.kind, created_at=now, updated_at=now,
                      stage=STAGE_DONE, state=STATE_ASK if ask_dupe else STATE_DONE, dupe=True)
            self.repo.add_job(job)
            return job
        it = Item(id=_id("i"), kind=kind, title=(title or name.rsplit(".", 1)[0])[:80], original_name=name, blob_path=rel,
                  sha256=sha, size=len(data), created_at=now, source=source, mime=mimetypes.guess_type(name)[0] or "",
                  memo=(memo or "").strip()[:300], deadlines=list(deadlines or []), category=category,
                  edited=(["cat"] if category else []) + (["title"] if keep_title else []))
        self.repo.add_item(it)
        job = Job(id=_id("j"), item_id=it.id, name=name, kind=kind, created_at=now, updated_at=now, stage=STAGE_QUEUED)
        self.repo.add_job(job)
        self.worker.submit(job.id)
        return job

    def ingest_link(self, url: str, memo: str = "") -> Job:
        url = check_link(url)
        return self.ingest_file(f"링크_{_host(url)}.md", url.encode("utf-8"), memo=memo, source="링크", title=url[:80])

    def ingest_text(self, title: str, text: str, memo: str = "", deadlines=None, category=None, source: str = "직접 작성",
                    keep_title=False, ask_dupe=True) -> Job:
        text = (text or "").strip()
        if not text:
            raise ValueError("본문을 써 주세요")
        title = (title or "").strip() or text.splitlines()[0].strip()[:40]
        safe = re.sub(r'[<>:"|?*]', "", title)[:60] or "메모"
        return self.ingest_file(f"{safe}.md", text.encode("utf-8"), memo=memo, source=source, title=title,
                                deadlines=deadlines, category=category, keep_title=keep_title,
                                ask_dupe=ask_dupe)


def _host(url):
    import urllib.parse
    return re.sub(r"[^\w.-]", "", urllib.parse.urlsplit(url).hostname or "link")[:40]


class NotionService:
    """📒 노션 가져오기: ① '내보내기(Markdown & CSV)' zip ② 노션 API. 페이지 하나 = 자료 하나(source='노션')."""
    MAX_FILES = 200

    def __init__(self, ingest):
        self.ingest = ingest

    @staticmethod
    def _title(path):
        base = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        return re.sub(r"\s+[0-9a-f]{32}$", "", base).strip() or "노션 페이지"   # 노션이 붙인 긴 id 떼기

    def import_zip(self, data: bytes) -> list:
        import io
        import zipfile
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ValueError("zip 파일이 아니에요 · 노션에서 '내보내기 → Markdown & CSV'로 받은 파일을 넣어 주세요")
        jobs = []
        names = [n for n in z.namelist() if not n.startswith("__MACOSX") and n.lower().endswith((".md", ".csv"))]
        for n in names[:self.MAX_FILES]:
            info = z.getinfo(n)
            if info.file_size > MAX_UPLOAD:
                continue
            raw, title = z.read(n), self._title(n)
            if n.lower().endswith(".md"):
                text = raw.decode("utf-8", "replace")
                if not text.strip():
                    continue
                jobs.append(self.ingest.ingest_text(title, text, source="노션", keep_title=True, ask_dupe=False))   # 노션에서 붙인 제목 유지
            elif raw.strip():
                jobs.append(self.ingest.ingest_file(f"{title}.csv", raw, source="노션", title=title, keep_title=True, ask_dupe=False))
        if not jobs:
            raise ValueError("zip 안에서 노션 페이지(.md·.csv)를 찾지 못했어요")
        return jobs

    def import_api(self, api) -> list:
        jobs = []
        for title, text, url in api.pages():
            body = (text or title) + (f"\n\n노션: {url}" if url else "")
            jobs.append(self.ingest.ingest_text(title, body, source="노션", keep_title=True, ask_dupe=False))
        return jobs


_DOW = "월화수목금토일"


def _kday(iso: str) -> str:
    d = datetime.fromisoformat(iso[:10])
    return f"{d.month}월 {d.day}일({_DOW[d.weekday()]})"


def doc_markdown(title: str, secs: list) -> str:
    return f"# {title}\n\n" + "\n\n".join(f"## {s['h']}\n" + "\n".join(f"- {l}" for l in s["lines"]) for s in secs) + "\n"


def _valid_doc(r) -> bool:
    return isinstance(r, dict) and isinstance(r.get("secs"), list) and r["secs"] and all(
        isinstance(x, dict) and isinstance(x.get("h"), str) and isinstance(x.get("lines"), list)
        and all(isinstance(l, str) for l in x["lines"]) for x in r["secs"])


class DocService:
    """📝 저장 자료로 새 문서: 고른 자료를 일자별(수업 자료가 많으면 주차, 아니면 기한일·넣은 날)로 묶은 정리 글.
    AI가 있으면 섹션·사실은 그대로 두고 글만 다듬게 하고, 실패하면 규칙으로 만든 초안을 쓴다."""

    def __init__(self, repo, ai=None, vault=None):
        self.repo, self.ai, self.vault = repo, ai, vault

    def _draft(self, items, title):
        weekly = sum(1 for it in items if it.week) * 2 >= len(items)
        groups = {}
        for it in items:
            if weekly and it.week:
                key, label = (0, it.week, ""), f"{it.week}주차"
            else:
                due = sorted(d["at"] for d in it.deadlines if d.get("status") != "dismissed")
                day = due[0][:10] if due else it.created_at[:10]
                key, label = (1, 0, day), _kday(day)
            groups.setdefault((key, label), []).append(it)
        secs = []
        for (key, label), its in sorted(groups.items(), key=lambda kv: kv[0][0]):
            lines = []
            for it in sorted(its, key=lambda x: x.created_at):
                lines.append(f"{it.title}: {(it.summary or [''])[0]}".rstrip(": "))
                lines += [f"  · {s}" for s in it.summary[1:3]]
                lines += [f"  · 기한 {_kday(d['at'])} {d['at'][11:16]}" for d in it.deadlines[:1] if d.get("status") != "dismissed"]
                lines += [f"  · 메모: {n.text}" for n in self.repo.list_notes(it.id)]
            secs.append({"h": label, "lines": lines})
        dues = sorted((d["at"], it.title) for it in items for d in it.deadlines if d.get("status") != "dismissed")
        head = [f"자료 {len(items)}개를 {'주차' if weekly else '날짜'} 순으로 묶었어요."]
        if dues:
            head.append(f"가장 가까운 기한: {dues[0][1]} ({_kday(dues[0][0])})")
        return [{"h": "한눈에", "lines": head}] + secs

    def compose(self, ids, title: str | None = None, use_ai: bool = True, token=None) -> dict:
        items = [it for it in (self.repo.get_item(i) for i in ids or []) if it and not it.deleted_at
                 and not (self.vault and self.vault.locked(it, token))]
        if not items:
            raise ValueError("정리할 자료를 골라 주세요")
        title = (title or "").strip()[:60] or f"자료 {len(items)}개 일자별 정리"
        secs, used = self._draft(items, title), False
        fn = getattr(self.ai, "compose", None) if use_ai else None
        if fn:
            try:
                r = fn(title, doc_markdown(title, secs))
                if _valid_doc(r):
                    secs = [{"h": x["h"][:60], "lines": [l[:300] for l in x["lines"]][:30]} for x in r["secs"]][:40]
                    title = str(r.get("title") or title)[:60]
                    used = True
            except AiError:
                pass
        return {"title": title, "secs": secs, "md": doc_markdown(title, secs), "count": len(items), "ai": used}


class TodoService:
    """💬 할 일 제안 중 고른 것만 할 일(기한이 확정된 자료)로 만든다. 나머지는 '안 함'."""

    def __init__(self, repo, ingest):
        self.repo, self.ingest = repo, ingest

    def approve(self, item_id: str, indexes) -> dict:
        src = self.repo.get_item(item_id)
        if not src or src.deleted_at:
            raise NotFound("없는 자료예요")
        if not any(t.get("status") == "suggested" for t in src.todos):
            raise ValueError("고를 할 일 제안이 없어요")
        pick = {int(i) for i in indexes or [] if str(i).lstrip("-").isdigit()}
        jobs = []
        for i, t in enumerate(src.todos):
            if t.get("status") != "suggested":
                continue
            if i in pick:
                job = self.ingest.ingest_text(title=t["title"], text=f"{t['title']}\n근거: {t['quote']}\n출처: {src.title}",
                                              deadlines=[{"kind": "due", "at": t["at"], "quote": t["quote"], "status": "approved"}],
                                              category=src.category)
                t["status"], t["itemId"] = "approved", job.item_id
                jobs.append(job)
            else:
                t["status"] = "dismissed"
        self.repo.save_item(src)
        return {"item": src, "jobs": jobs}


class JobService:
    def __init__(self, repo, worker, clock, ingest=None, blobs=None):
        self.repo, self.worker, self.clock, self.ingest, self.blobs = repo, worker, clock, ingest, blobs

    def _asked(self, job_id: str) -> Job:
        job = self.repo.get_job(job_id)
        if not job:
            raise NotFound("없는 작업이에요")
        if not (job.dupe and job.state == STATE_ASK):
            raise ValueError("확인을 기다리는 중복 자료가 아니에요")
        return job

    def keep(self, job_id: str) -> Job:
        """같은 자료지만 그래도 하나 더 넣기 → 새 자료로 처리."""
        job = self._asked(job_id)
        old = self.repo.get_item(job.item_id)
        if not old:
            raise NotFound("원래 자료가 없어요")
        job.state, job.updated_at = STATE_DONE, self.clock.now()
        self.repo.save_job(job)
        return self.ingest.ingest_file(job.name, self.blobs.read(old.blob_path), source=old.source, ask_dupe=False, allow_dupe=True)

    def dismiss(self, job_id: str) -> Job:
        """같은 자료라 넣지 않기."""
        job = self._asked(job_id)
        job.state, job.updated_at = STATE_DONE, self.clock.now()
        self.repo.save_job(job)
        return job

    def list(self):
        return self.repo.list_jobs()

    def retry(self, job_id: str) -> Job:
        job = self.repo.get_job(job_id)
        if not job:
            raise NotFound("없는 작업이에요")
        if job.state != STATE_FAIL:
            raise ValueError("실패한 작업만 다시 시도할 수 있어요")
        job.state, job.error, job.tries, job.updated_at = STATE_RUN, "", job.tries + 1, self.clock.now()
        self.repo.save_job(job)   # stage는 그대로 → 실패한 단계부터 다시
        self.worker.submit(job.id)
        return self.repo.get_job(job.id)


class CategoryService:
    """기본 6개 + 사용자가 4단계 빈 연못에서 만든 카테고리."""

    def __init__(self, repo, clock):
        self.repo, self.clock = repo, clock

    def list(self) -> list[dict]:
        base = [{"key": k, "name": n, "color": c, "custom": False} for k, (n, c) in CATEGORY_INFO.items()]
        return base + [dict(c, custom=True) for c in self.repo.list_categories()]

    def keys(self) -> set:
        return {c["key"] for c in self.list()}

    def add(self, name: str) -> dict:
        name = re.sub(r"\s+", " ", str(name or "")).strip()[:20]
        if not name:
            raise ValueError("연못 이름을 써 주세요")
        if name in {c["name"] for c in self.list()}:
            raise ValueError("같은 이름의 연못이 이미 있어요")
        custom = self.repo.list_categories()
        used = {c["color"] for c in custom}
        color = next((c for c in EXTRA_COLORS if c not in used), EXTRA_COLORS[len(custom) % len(EXTRA_COLORS)])
        key = _id("c")
        self.repo.add_category(key, name, color, self.clock.now())
        return {"key": key, "name": name, "color": color, "custom": True}


class StudyService:
    """🎓 학업 모드: 시간표(과목·개강일) → 자료에 과목·주차, 빈 주차, 시험 대비 요약."""

    def __init__(self, repo, clock, ai=None):
        self.repo, self.clock, self.ai = repo, clock, ai

    def courses_from_image(self, data: bytes, name: str) -> list[str]:
        """시간표 사진 → AI가 읽은 글자 → 과목 이름(요일·시간·강의실·교수 버림). 저장은 사용자가 확인한 뒤에."""
        if not data:
            raise ValueError("사진이 비어 있어요")
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else "png"
        r = (self.ai.analyze(name or "시간표.png", "", data, ext) if self.ai else {}) or {}
        names = parse_timetable(r.get("text") or "")
        if not names:
            raise ValueError("시간표 사진을 읽지 못했어요 · AI가 켜져 있어야 해요(과목을 글로 붙여 넣어도 돼요)")
        return names

    def _raw(self):
        return self.repo.get_setting("study") or {"semesterStart": None, "courses": []}

    def now_week(self, st=None):
        st = st or self._raw()
        return week_of("", self.clock.now(), st.get("semesterStart")) if st.get("semesterStart") else None

    def get(self) -> dict:
        st = self._raw()
        return dict(st, nowWeek=self.now_week(st))

    def set(self, body: dict) -> dict:
        start = str(body.get("semesterStart") or "").strip()[:10]
        try:
            datetime.fromisoformat(start)
        except ValueError:
            raise ValueError("개강일을 YYYY-MM-DD로 써 주세요")
        names = body.get("courses")
        if isinstance(names, str):
            names = parse_timetable(names)
        if not isinstance(names, list):
            raise ValueError("과목 목록이 필요해요")
        names = [n for n in dict.fromkeys(str(x.get("name") if isinstance(x, dict) else x).strip()[:30] for x in names) if n][:20]
        st = {"semesterStart": start, "courses": [{"name": n, "color": COURSE_COLORS[i % len(COURSE_COLORS)]} for i, n in enumerate(names)]}
        self.repo.set_setting("study", st)
        for it in self.repo.list_items():   # 이미 넣은 자료도 다시 분류
            if apply_study(it, "\n".join(t for _, t in self.repo.get_blocks(it.id)), st):
                self.repo.save_item(it)
        return self.get()

    def overview(self) -> dict:
        st, now = self._raw(), self.now_week()
        items = self.repo.list_items()
        out = []
        for c in st["courses"]:
            mine = [it for it in items if it.course == c["name"]]
            weeks = {}
            for it in mine:
                if it.week:
                    weeks.setdefault(str(it.week), []).append(it.id)
            last = min(now or MAX_WEEK, MAX_WEEK)
            out.append(dict(c, count=len(mine), weeks=weeks, missing=[w for w in range(1, last + 1) if str(w) not in weeks]))
        return {"nowWeek": now, "semesterStart": st.get("semesterStart"), "courses": out}

    def exam_note(self, course: str) -> dict:
        st = self._raw()
        if course not in [c["name"] for c in st["courses"]]:
            raise ValueError("시간표에 없는 과목이에요")
        items = sorted((it for it in self.repo.list_items() if it.course == course), key=lambda it: (it.week or 99, it.created_at))
        has = sorted({it.week for it in items if it.week})
        ov = next(c for c in self.overview()["courses"] if c["name"] == course)
        secs = [{"h": "한눈에", "lines": [f"{course} 자료 {len(items)}개" + (f" · {', '.join(map(str, has))}주차" if has else ""),
                                         f"지금 {self.now_week() or '?'}주차 · 시험 전에 다시 볼 순서(주차 순)로 정리했어요"]}]
        for it in items:
            lines = list(it.summary[:3]) or [it.title]
            lines += ["메모: " + n.text for n in self.repo.list_notes(it.id)]
            secs.append({"h": f"{it.week or '?'}주차 · {it.title}", "lines": lines})
        miss = ov["missing"]
        secs.append({"h": "빈 주차", "lines": [f"{', '.join(map(str, miss))}주차 자료가 없어요", "강의 자료나 필기를 넣어 두면 요약이 더 정확해져요"]
                     if miss else ["빠진 주차가 없어요"]})
        kws = list(dict.fromkeys(t for it in items for t in it.tags))[:10]
        secs.append({"h": "시험 전 확인할 키워드", "lines": [" · ".join(kws) or "—"]})
        title = f"{course} 시험 대비 요약"
        md = f"# {title}\n\n" + "\n\n".join(f"## {s['h']}\n" + "\n".join(f"- {l}" for l in s["lines"]) for s in secs) + "\n"
        return {"title": title, "secs": secs, "count": len(items), "md": md}


class VaultService:
    """🛡 잠금 보관함 PIN. PIN은 소금+PBKDF2 해시로만 저장하고, 풀면 10분짜리 열쇠(토큰)를 준다(메모리에만)."""
    TTL = 600

    def __init__(self, repo, now=time.monotonic):
        self.repo, self.now, self._tokens = repo, now, {}

    def has_pin(self) -> bool:
        return bool(self.repo.get_setting("vault"))

    @staticmethod
    def _hash(pin: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 120_000).hex()

    def _check(self, pin: str) -> bool:
        v = self.repo.get_setting("vault")
        return bool(v) and hmac.compare_digest(self._hash(str(pin or ""), v["salt"]), v["hash"])

    def set_pin(self, old: str, new: str):
        if self.has_pin() and not self._check(old):
            raise ValueError("지금 PIN이 맞지 않아요")
        new = str(new or "")
        if not re.fullmatch(r"\d{4,8}", new):
            raise ValueError("PIN은 숫자 4~8자리로 정해 주세요")
        salt = secrets.token_hex(16)
        self.repo.set_setting("vault", {"salt": salt, "hash": self._hash(new, salt)})
        self._tokens.clear()

    def unlock(self, pin: str) -> str:
        if not self._check(pin):
            raise ValueError("PIN이 맞지 않아요")
        tok = secrets.token_hex(16)
        self._tokens[tok] = self.now() + self.TTL
        return tok

    def is_open(self, token) -> bool:
        exp = self._tokens.get(token or "")
        return bool(exp and exp > self.now())

    def locked(self, it, token) -> bool:
        return bool(it.private) and self.has_pin() and not self.is_open(token)


class LibraryService:
    EDITABLE = {"title", "summary", "cat", "course", "memo", "tags", "bowl", "private"}

    def __init__(self, repo, processor, clock, categories=None):
        self.repo, self.processor, self.clock = repo, processor, clock
        self.categories = categories or CategoryService(repo, clock)

    def get(self, item_id: str) -> Item:
        it = self.repo.get_item(item_id)
        if not it or it.deleted_at:
            raise NotFound("없는 자료예요")
        return it

    def update_item(self, item_id: str, patch: dict) -> Item:
        it = self.get(item_id)
        for key, val in patch.items():
            if key not in self.EDITABLE:
                continue
            if key == "private":   # 🛡 잠금 보관함에 넣기/빼기(정리 정보가 아니라 '직접 수정' 표시 안 함)
                it.private = bool(val)
                continue
            if key == "bowl":   # 어항: 자리 고정. 정리 정보가 아니라서 '직접 수정' 표시는 안 한다
                val = bool(val)
                if val and not it.bowl and sum(1 for x in self.repo.list_items() if x.bowl) >= BOWL_MAX:
                    raise ValueError(f"어항이 가득 찼어요(최대 {BOWL_MAX}개)")
                it.bowl = val
                continue
            if key == "title":
                val = str(val or "").strip()[:80]
                if not val:
                    raise ValueError("제목을 비울 수 없어요")
                cur = it.title
            elif key in ("summary", "tags"):
                if not isinstance(val, list):
                    raise ValueError(f"{key}는 목록이어야 해요")
                val = [str(x).strip() for x in val if str(x).strip()][:20]
                cur = getattr(it, key)
            elif key == "cat":
                if val not in (None, "") and val not in self.categories.keys():
                    raise ValueError("없는 주제예요")
                val, cur = val or None, it.category
            elif key == "course":
                val, cur = (str(val).strip() or None) if val else None, it.course
            else:  # memo
                val, cur = str(val or "").strip()[:300], it.memo
            if val != cur:
                setattr(it, "category" if key == "cat" else key, val)
                if key not in it.edited:
                    it.edited.append(key)
        self.repo.save_item(it)
        self.processor.reindex(it)
        return it

    def update_blocks(self, item_id: str, blocks) -> Item:
        it = self.get(item_id)
        clean = [(str(b[0]), str(b[1]).strip()) for b in blocks if isinstance(b, (list, tuple)) and len(b) == 2 and str(b[1]).strip()]
        self.repo.replace_blocks(item_id, clean)
        self.processor.reindex(it)
        return it

    def delete_item(self, item_id: str):
        self.get(item_id)
        self.repo.soft_delete(item_id, self.clock.now())

    def _note_text(self, text):
        text = (text or "").strip()
        if not text:
            raise ValueError("메모가 비어 있어요")
        if len(text) > MAX_NOTE:
            raise ValueError("메모가 너무 길어요")
        return text

    def add_note(self, item_id: str, text: str) -> Note:
        it = self.get(item_id)
        n = Note(id=_id("m"), item_id=item_id, text=self._note_text(text), created_at=self.clock.now())
        self.repo.add_note(n)
        self.processor.reindex(it)
        return n

    def update_note(self, note_id: str, text: str) -> Note:
        n = self.repo.get_note(note_id)
        if not n:
            raise NotFound("없는 메모예요")
        self.repo.update_note(note_id, self._note_text(text), self.clock.now())
        self.processor.reindex(self.get(n.item_id))
        return self.repo.get_note(note_id)

    def delete_note(self, note_id: str):
        n = self.repo.get_note(note_id)
        if not n:
            raise NotFound("없는 메모예요")
        self.repo.delete_note(note_id)
        self.processor.reindex(self.get(n.item_id))

    def links(self, items):
        """공간(3D)용 연결: 공통 태그. 자료마다 최대 4개."""
        out, deg = [], {}
        by_tag = {}
        for it in items:
            for t in it.tags:
                by_tag.setdefault(t.lower(), []).append(it)
        seen = set()
        for tag, group in by_tag.items():
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    key = tuple(sorted((a.id, b.id)))
                    if key in seen or deg.get(a.id, 0) >= 4 or deg.get(b.id, 0) >= 4:
                        continue
                    seen.add(key)
                    deg[a.id], deg[b.id] = deg.get(a.id, 0) + 1, deg.get(b.id, 0) + 1
                    out.append([a.id, b.id, f"#{group[0].tags[[t.lower() for t in group[0].tags].index(tag)]}"])
        return out


class SearchService:
    def __init__(self, repo):
        self.repo = repo

    def search(self, q: str) -> dict:
        terms = split_terms(q)
        hits: dict[str, dict] = {}
        for term in terms:
            for item_id, fld, loc, text in self.repo.search(term):
                h = hits.setdefault(item_id, {"score": 0, "terms": [], "blocks": {}})
                if term not in h["terms"]:
                    h["terms"].append(term)
                n = len(find_ranges(text, term))
                h["score"] += FIELD_WEIGHT.get(fld, 1) * min(n, 3)
                b = h["blocks"].setdefault((fld, loc, text), set())
                b.add(term)
        out = {}
        for item_id, h in hits.items():
            h["score"] += 15 * (len(h["terms"]) - 1)   # 여러 단어가 다 맞으면 위로
            blocks = sorted(h["blocks"].items(), key=lambda kv: (-len(kv[1]), kv[0][0] not in ("block", "note", "memo")))
            out[item_id] = {"score": h["score"], "terms": h["terms"], "blocks": [
                {"field": f, "loc": loc, "text": text,
                 "ranges": sorted(r for t in ts for r in find_ranges(text, t))} for (f, loc, text), ts in blocks[:5]]}
        return {"key": " ".join(terms), "hits": out}


class Services:
    """조립된 유스케이스 묶음. 어댑터는 밖(main.py, 테스트)에서 주입한다."""

    def __init__(self, repo, blobs, extractor, ai, clock, worker, links=None):
        self.repo, self.blobs, self.ai, self.clock = repo, blobs, ai, clock
        self.processor = Processor(repo, blobs, extractor, ai, clock, links)
        self.ingest = IngestService(repo, blobs, clock, worker)
        self.jobs = JobService(repo, worker, clock, self.ingest, blobs)
        self.categories = CategoryService(repo, clock)
        self.study = StudyService(repo, clock, ai)
        self.processor.study = self.study
        self.todos = TodoService(repo, self.ingest)
        self.notion = NotionService(self.ingest)
        self.docs = DocService(repo, ai, None)
        self.vault = VaultService(repo)
        self.docs.vault = self.vault
        self.library = LibraryService(repo, self.processor, clock, self.categories)
        self.search = SearchService(repo)
