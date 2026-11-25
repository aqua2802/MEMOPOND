"""Repository 포트의 SQLite 구현. 키워드 색인은 FTS5 trigram(한국어 부분 일치)."""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import fields

from dmi.domain import Item, Job, Note, STATE_RUN

_SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, kind TEXT, title TEXT, original_name TEXT, blob_path TEXT, sha256 TEXT, size INTEGER,
  created_at TEXT, source TEXT, mime TEXT, memo TEXT, summary TEXT, category TEXT, course TEXT, week INTEGER,
  tags TEXT, entities TEXT, deadlines TEXT, guard TEXT, edited TEXT, deleted_at TEXT);
CREATE INDEX IF NOT EXISTS items_sha ON items(sha256);
CREATE TABLE IF NOT EXISTS blocks (item_id TEXT, ord INTEGER, loc TEXT, text TEXT, PRIMARY KEY(item_id, ord));
CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, item_id TEXT, text TEXT, created_at TEXT, updated_at TEXT);
CREATE INDEX IF NOT EXISTS notes_item ON notes(item_id);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, item_id TEXT, name TEXT, kind TEXT, created_at TEXT, updated_at TEXT,
  stage INTEGER, state TEXT, error TEXT, tries INTEGER, dupe INTEGER);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS categories (key TEXT PRIMARY KEY, name TEXT, color TEXT, created_at TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5(item_id UNINDEXED, field UNINDEXED, loc UNINDEXED, text, tokenize='trigram');
"""
_JSON_FIELDS = {"summary", "tags", "entities", "deadlines", "guard", "edited", "todos", "keys"}
_ITEM_COLS = [f.name for f in fields(Item)]
_JOB_COLS = [f.name for f in fields(Job)]


def _like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SqliteRepository:
    def __init__(self, path: str):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.RLock()   # 웹 스레드와 워커 스레드가 같이 쓴다
        with self._lock:
            self._db.executescript(_SCHEMA)
            self._migrate()

    def _migrate(self):
        """예전 DB에 새 열을 더한다(데이터는 그대로)."""
        have = {r[1] for r in self._db.execute("PRAGMA table_info(items)")}
        for col, typ in (("bowl", "INTEGER DEFAULT 0"), ("todos", "TEXT"), ("private", "INTEGER DEFAULT 0"), ("keys", "TEXT"), ("role", "TEXT DEFAULT ''")):
            if col not in have:
                self._db.execute(f"ALTER TABLE items ADD COLUMN {col} {typ}")
        self._db.commit()

    def close(self):
        self._db.close()

    def _q(self, sql, args=()):
        with self._lock:
            cur = self._db.execute(sql, args)
            rows = cur.fetchall()
            self._db.commit()
            return rows, cur.rowcount

    # ---------- items ----------
    def _item_row(self, it: Item):
        return [json.dumps(getattr(it, c), ensure_ascii=False) if c in _JSON_FIELDS else getattr(it, c) for c in _ITEM_COLS]

    def _to_item(self, row) -> Item:
        d = {c: (json.loads(v) if c in _JSON_FIELDS and v is not None else v) for c, v in zip(_ITEM_COLS, row)}
        d["bowl"] = bool(d.get("bowl"))
        d["todos"] = d.get("todos") or []
        d["private"] = bool(d.get("private"))
        d["keys"] = d.get("keys") or []
        d["role"] = d.get("role") or ""
        return Item(**d)

    def add_item(self, it: Item):
        self._q(f"INSERT INTO items ({','.join(_ITEM_COLS)}) VALUES ({','.join('?' * len(_ITEM_COLS))})", self._item_row(it))

    def save_item(self, it: Item):
        sets = ",".join(f"{c}=?" for c in _ITEM_COLS[1:])
        self._q(f"UPDATE items SET {sets} WHERE id=?", self._item_row(it)[1:] + [it.id])

    def get_item(self, item_id: str) -> Item | None:
        rows, _ = self._q(f"SELECT {','.join(_ITEM_COLS)} FROM items WHERE id=?", (item_id,))
        return self._to_item(rows[0]) if rows else None

    def find_by_sha(self, sha: str) -> Item | None:
        rows, _ = self._q(f"SELECT {','.join(_ITEM_COLS)} FROM items WHERE sha256=? AND deleted_at IS NULL LIMIT 1", (sha,))
        return self._to_item(rows[0]) if rows else None

    def list_items(self) -> list[Item]:
        rows, _ = self._q(f"SELECT {','.join(_ITEM_COLS)} FROM items WHERE deleted_at IS NULL ORDER BY created_at")
        return [self._to_item(r) for r in rows]

    def soft_delete(self, item_id: str, at: str):
        self._q("UPDATE items SET deleted_at=? WHERE id=?", (at, item_id))

    # ---------- 설정(시간표 등) ----------
    def get_setting(self, key: str):
        rows, _ = self._q("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(rows[0][0]) if rows else None

    def set_setting(self, key: str, value):
        self._q("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)))

    # ---------- 사용자 카테고리(새 연못) ----------
    def list_categories(self) -> list[dict]:
        rows, _ = self._q("SELECT key, name, color FROM categories ORDER BY created_at, rowid")
        return [{"key": k, "name": n, "color": c} for k, n, c in rows]

    def add_category(self, key: str, name: str, color: str, at: str):
        self._q("INSERT INTO categories VALUES (?,?,?,?)", (key, name, color, at))

    # ---------- blocks ----------
    def replace_blocks(self, item_id: str, blocks):
        with self._lock:
            self._db.execute("DELETE FROM blocks WHERE item_id=?", (item_id,))
            self._db.executemany("INSERT INTO blocks VALUES (?,?,?,?)", [(item_id, i, loc, text) for i, (loc, text) in enumerate(blocks)])
            self._db.commit()

    def get_blocks(self, item_id: str):
        rows, _ = self._q("SELECT loc, text FROM blocks WHERE item_id=? ORDER BY ord", (item_id,))
        return [(a, b) for a, b in rows]

    # ---------- notes ----------
    def add_note(self, n: Note):
        self._q("INSERT INTO notes VALUES (?,?,?,?,?)", (n.id, n.item_id, n.text, n.created_at, n.updated_at))

    def get_note(self, note_id: str) -> Note | None:
        rows, _ = self._q("SELECT id, item_id, text, created_at, updated_at FROM notes WHERE id=?", (note_id,))
        return Note(*rows[0]) if rows else None

    def update_note(self, note_id: str, text: str, at: str) -> bool:
        return self._q("UPDATE notes SET text=?, updated_at=? WHERE id=?", (text, at, note_id))[1] > 0

    def delete_note(self, note_id: str) -> bool:
        return self._q("DELETE FROM notes WHERE id=?", (note_id,))[1] > 0

    def list_notes(self, item_id: str) -> list[Note]:
        rows, _ = self._q("SELECT id, item_id, text, created_at, updated_at FROM notes WHERE item_id=? ORDER BY created_at, rowid", (item_id,))
        return [Note(*r) for r in rows]

    # ---------- jobs ----------
    def _job_row(self, j: Job):
        return [int(j.dupe) if c == "dupe" else getattr(j, c) for c in _JOB_COLS]

    def add_job(self, j: Job):
        self._q(f"INSERT INTO jobs ({','.join(_JOB_COLS)}) VALUES ({','.join('?' * len(_JOB_COLS))})", self._job_row(j))

    def save_job(self, j: Job):
        sets = ",".join(f"{c}=?" for c in _JOB_COLS[1:])
        self._q(f"UPDATE jobs SET {sets} WHERE id=?", self._job_row(j)[1:] + [j.id])

    def _to_job(self, r) -> Job:
        d = dict(zip(_JOB_COLS, r))
        d["dupe"] = bool(d["dupe"])
        return Job(**d)

    def get_job(self, job_id: str) -> Job | None:
        rows, _ = self._q(f"SELECT {','.join(_JOB_COLS)} FROM jobs WHERE id=?", (job_id,))
        return self._to_job(rows[0]) if rows else None

    def list_jobs(self, limit: int = 200) -> list[Job]:
        rows, _ = self._q(f"SELECT {','.join(_JOB_COLS)} FROM jobs ORDER BY created_at, rowid LIMIT ?", (limit,))
        return [self._to_job(r) for r in rows]

    def jobs_to_resume(self) -> list[Job]:
        rows, _ = self._q(f"SELECT {','.join(_JOB_COLS)} FROM jobs WHERE state=? ORDER BY created_at, rowid", (STATE_RUN,))
        return [self._to_job(r) for r in rows]

    # ---------- ④ 키워드 색인 ----------
    def reindex(self, item_id: str, entries):
        with self._lock:
            self._db.execute("DELETE FROM search_fts WHERE item_id=?", (item_id,))
            self._db.executemany("INSERT INTO search_fts (item_id, field, loc, text) VALUES (?,?,?,?)",
                                 [(item_id, f, loc, t) for f, loc, t in entries if t])
            self._db.commit()

    def search(self, term: str):
        """term을 포함하는 색인 행 [(item_id, field, loc, text)]. 3글자 이상은 trigram 색인을 탄다."""
        if not term.strip():
            return []
        rows, _ = self._q(
            "SELECT item_id, field, loc, text FROM search_fts WHERE text LIKE ? ESCAPE '\\' "
            "AND item_id IN (SELECT id FROM items WHERE deleted_at IS NULL) LIMIT 2000",
            (f"%{_like_escape(term)}%",))
        return [tuple(r) for r in rows]
