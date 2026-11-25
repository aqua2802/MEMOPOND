"""Extractor 포트: 파일 → 블록 [(위치, 글)]. Word·Excel은 표준 라이브러리(zip+XML), PDF는 pypdf."""
from __future__ import annotations

import csv
import io
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET

from dmi.domain import ExtractionError, IMAGE_KINDS

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MAX_BLOCKS = 5000


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp949", "utf-16"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


class DefaultExtractor:
    def extract(self, path: str, kind: str):
        if kind in IMAGE_KINDS:
            return []   # 이미지 글자는 AI 정리 단계에서 Claude가 읽는다(로컬 OCR은 다음 단계)
        with open(path, "rb") as f:
            data = f.read()
        try:
            fn = {"text": self._text, "csv": self._csv, "docx": self._docx, "xlsx": self._xlsx, "pdf": self._pdf}[kind]
        except KeyError:
            raise ExtractionError(f"이 형식({kind})은 아직 읽을 수 없어요")
        try:
            return fn(data)[:MAX_BLOCKS]
        except ExtractionError:
            raise
        except Exception as e:  # 깨진 파일 등
            raise ExtractionError(f"파일을 읽지 못했어요({kind}): 파일이 손상됐거나 형식이 달라요") from e

    def _text(self, data):
        lines = _decode(data).splitlines()
        return [(f"{i}줄", ln.strip()) for i, ln in enumerate(lines, 1) if ln.strip()]

    def _csv(self, data):
        rows = csv.reader(io.StringIO(_decode(data)))
        return [(f"{i}행", " | ".join(c.strip() for c in r)) for i, r in enumerate(rows, 1) if any(c.strip() for c in r)]

    def _docx(self, data):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            root = ET.fromstring(z.read("word/document.xml"))
        out = []
        for i, p in enumerate(root.iter(f"{_W}p"), 1):
            t = "".join(x.text or "" for x in p.iter(f"{_W}t")).strip()
            if t:
                out.append((f"{i}문단", t))
        return out

    def _xlsx(self, data):
        out = []
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            shared = []
            if "xl/sharedStrings.xml" in names:
                for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{_S}si"):
                    shared.append("".join(t.text or "" for t in si.iter(f"{_S}t")))
            rels = {}
            if "xl/_rels/workbook.xml.rels" in names:
                for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(f"{_PR}Relationship"):
                    rels[r.get("Id")] = r.get("Target")
            for sh in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{_S}sheet"):
                target = rels.get(sh.get(f"{_R}id"), "")
                path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
                if path not in names:
                    continue
                for row in ET.fromstring(z.read(path)).iter(f"{_S}row"):
                    vals = []
                    for c in row.iter(f"{_S}c"):
                        v = c.find(f"{_S}v")
                        if c.get("t") == "s" and v is not None:
                            vals.append(shared[int(v.text)])
                        elif c.get("t") == "inlineStr":
                            vals.append("".join(t.text or "" for t in c.iter(f"{_S}t")))
                        elif v is not None and v.text is not None:
                            vals.append(v.text)
                    if any(x.strip() for x in vals):
                        out.append((f"{sh.get('name')}!{row.get('r')}행", " | ".join(x.strip() for x in vals)))
        return out

    def _pdf(self, data):
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ExtractionError("PDF를 읽으려면 pypdf가 필요해요(pip install -r requirements.txt)")
        reader = PdfReader(io.BytesIO(data))
        out = []
        for i, page in enumerate(reader.pages, 1):
            t = re.sub(r"[ \t]+", " ", page.extract_text() or "").strip()
            for j, para in enumerate([p.strip() for p in re.split(r"\n\s*\n|\n", t) if p.strip()]):
                out.append((f"p.{i}", para))
        if not out:
            raise ExtractionError("PDF에서 글자를 찾지 못했어요(스캔본이면 이미지로 넣어 주세요)")
        return out
