"""테스트용 파일 만들기(docx, xlsx, pdf를 외부 도구 없이 직접 만든다)와 조립 도우미."""
import atexit
import io
import shutil
import tempfile
import zipfile

from dmi.adapters.ai_fake import FakeAi
from dmi.adapters.blob_store import FileBlobStore
from dmi.adapters.extractors import DefaultExtractor
from dmi.adapters.sqlite_repo import SqliteRepository
from dmi.services import Services


class FixedClock:
    def __init__(self, now="2026-11-25T09:00:00"):
        self.value = now

    def now(self):
        return self.value


class InlineWorker:
    """테스트용: 작업을 넣으면 바로(같은 스레드에서) 처리한다."""
    def __init__(self):
        self.processor = None
        self.submitted = []

    def submit(self, job_id):
        self.submitted.append(job_id)
        if self.processor:
            self.processor.run_job(job_id)


def make_services(ai=None, inline=True):
    tmp = tempfile.mkdtemp(prefix="dmi-test-")
    atexit.register(shutil.rmtree, tmp, True)
    repo = SqliteRepository(":memory:")
    worker = InlineWorker() if inline else None
    s = Services(repo=repo, blobs=FileBlobStore(tmp), extractor=DefaultExtractor(),
                 ai=ai or FakeAi(), clock=FixedClock(), worker=worker)
    if worker:
        worker.processor = s.processor
    return s


def make_docx(paragraphs):
    body = "".join(f'<w:p><w:r><w:t xml:space="preserve">{p}</w:t></w:r></w:p>' for p in paragraphs)
    xml = ('<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           f'<w:body>{body}</w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def make_xlsx(rows, sheet_name="역할분담"):
    shared, cells_xml = [], []
    for r, row in enumerate(rows, 1):
        cs = []
        for c, val in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if isinstance(val, (int, float)):
                cs.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                shared.append(val)
                cs.append(f'<c r="{ref}" t="s"><v>{len(shared) - 1}</v></c>')
        cells_xml.append(f'<row r="{r}">{"".join(cs)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="{sheet_name}" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in shared) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{"".join(cells_xml)}</sheetData></worksheet>')
    return buf.getvalue()


def make_pdf(pages):
    """ASCII 글자만 담은 최소 PDF(여러 쪽)."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream.decode()}\nendstream")
        content_id = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>")
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n{o}\nendobj\n".encode())
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()
