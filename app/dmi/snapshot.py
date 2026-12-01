"""시연용 샘플 연못 저장·복원.

한 번 만든 시연 연못(AI 정리까지 끝난 상태)을 저장해 두고, 켤 때마다 복사본을 꺼내 쓴다 → AI를 다시 부르지 않고 바로 켜진다.
꺼낼 때 저장한 날과 오늘의 차이만큼 기한·할 일·넣은 날짜와 본문 속 날짜 글자('12월 5일', '12/3')를 함께 민다
→ 언제 시연해도 '기한 임박'·D-day가 저장할 때와 똑같이 보인다."""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
from datetime import date, datetime, timedelta

from dmi.adapters.sqlite_repo import SqliteRepository
from dmi.services import index_entries

DB = "dmi.sqlite3"
_KO = re.compile(r"(\d{1,2})월\s*(\d{1,2})일")
_SLASH = re.compile(r"(?<![\d./])(\d{1,2})/(\d{1,2})(?![\d/])")


def shift_text(text: str, days: int, year: int) -> str:
    if not days or not text:
        return text

    def move(m, fmt):
        try:
            d = date(year, int(m.group(1)), int(m.group(2))) + timedelta(days=days)
        except ValueError:
            return m.group(0)
        return fmt.format(d.month, d.day)
    text = _KO.sub(lambda m: move(m, "{}월 {}일"), text)
    return _SLASH.sub(lambda m: move(m, "{}/{}"), text)


def _shift_iso(s: str | None, days: int) -> str | None:
    if not s:
        return s
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return s
    out = (dt + timedelta(days=days)).isoformat()
    return out[:len(s)] if len(s) >= 16 else out


def save(src: str, dst: str, today: str | None = None):
    """src(시연 연못 폴더)를 dst에 저장. 서버가 켜져 있어도 DB는 sqlite 백업으로 안전하게 복사.
    새 폴더에 먼저 다 쓴 뒤 바꿔치기한다 → 옛 저장본을 지우다 막혀도(Windows가 폴더를 잡고 있음) 새 저장본은 온전하다."""
    new = dst + ".new"
    if os.path.exists(new):
        shutil.rmtree(new, ignore_errors=True)
    _write(src, new, today)
    if not os.path.exists(dst):
        os.replace(new, dst)
        return
    # 폴더째 바꾸면 Windows가 폴더를 잡고 있을 때 막힌다 → 파일 하나씩 덮어쓰고, 새 저장본에 없는 원본 파일은 지운다
    keep = set()
    for root, _, files in os.walk(new):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), new)
            keep.add(os.path.normcase(rel))
            os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
            os.replace(os.path.join(new, rel), os.path.join(dst, rel))
    for root, _, files in os.walk(dst):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), dst)
            if os.path.normcase(rel) not in keep:
                os.remove(os.path.join(dst, rel))
    shutil.rmtree(new, ignore_errors=True)
    shutil.rmtree(dst + ".old", ignore_errors=True)   # 예전 방식이 남긴 찌꺼기


def _write(src: str, dst: str, today: str | None):
    os.makedirs(dst, exist_ok=True)   # 지우다 남은 빈 폴더가 있어도 그 위에 쓴다
    a, b = sqlite3.connect(os.path.join(src, DB)), sqlite3.connect(os.path.join(dst, DB))
    try:   # with 문은 연결을 닫지 않는다(파일이 잠김) → 직접 닫기
        a.backup(b)
    finally:
        a.close()
        b.close()
    if os.path.isdir(os.path.join(src, "originals")):
        shutil.copytree(os.path.join(src, "originals"), os.path.join(dst, "originals"), dirs_exist_ok=True)
    with open(os.path.join(dst, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"date": today or date.today().isoformat()}, f)


def restore(snap: str, dst: str, today: str | None = None) -> int:
    """저장본을 dst에 꺼내고 날짜를 오늘에 맞춘다. 민 날 수를 돌려준다."""
    if not os.path.isfile(os.path.join(snap, DB)):
        raise FileNotFoundError("저장해 둔 샘플 연못이 없어요")
    if os.path.exists(dst):
        shutil.rmtree(dst, ignore_errors=True)   # Windows가 잡고 있는 빈 폴더는 남을 수 있음 → 그 위에 덮어씀
    os.makedirs(dst, exist_ok=True)
    for fn in ("dmi.sqlite3-wal", "dmi.sqlite3-shm"):
        if os.path.exists(os.path.join(dst, fn)):
            os.remove(os.path.join(dst, fn))
    shutil.copyfile(os.path.join(snap, DB), os.path.join(dst, DB))
    if os.path.isdir(os.path.join(snap, "originals")):
        shutil.copytree(os.path.join(snap, "originals"), os.path.join(dst, "originals"), dirs_exist_ok=True)
    with open(os.path.join(snap, "meta.json"), encoding="utf-8") as f:
        saved = date.fromisoformat(json.load(f)["date"])
    days = (date.fromisoformat(today) if today else date.today()) - saved
    days = days.days
    if days:
        _shift_all(os.path.join(dst, DB), days, saved.year)
    return days


def _shift_all(db: str, days: int, year: int):
    repo = SqliteRepository(db)
    try:
        for it in repo.list_items():
            it.created_at = _shift_iso(it.created_at, days)
            it.title = shift_text(it.title, days, year)
            it.summary = [shift_text(x, days, year) for x in it.summary]
            it.memo = shift_text(it.memo, days, year)
            it.deadlines = [dict(d, at=_shift_iso(d["at"], days), quote=shift_text(d.get("quote", ""), days, year)) for d in it.deadlines]
            it.todos = [dict(t, at=_shift_iso(t["at"], days), title=shift_text(t["title"], days, year),
                             quote=shift_text(t.get("quote", ""), days, year)) for t in it.todos]
            repo.save_item(it)
            blocks = [(loc, shift_text(t, days, year)) for loc, t in repo.get_blocks(it.id)]
            repo.replace_blocks(it.id, blocks)
            repo.reindex(it.id, index_entries(it, blocks, repo.list_notes(it.id)))
        for j in repo.list_jobs(10_000):
            j.created_at, j.updated_at = _shift_iso(j.created_at, days), _shift_iso(j.updated_at, days)
            repo.save_job(j)
    finally:
        repo.close()
