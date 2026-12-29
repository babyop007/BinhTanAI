"""Trích xuất bản ghi {title, body, page} từ PDF, DOCX, XLSX, TXT."""

import io
import zipfile

MAX_FILE = 6 * 1024 * 1024
MAX_EXPANDED = 35 * 1024 * 1024
MAX_RESULTS = 100
MAX_CHARS = 6000
FORBIDDEN = ("vbaproject", "externallink", "external_link", "connections.xml", "querytable")
BAD_PDF = (b"/JavaScript", b"/Launch", b"/GoToR", b"/EmbeddedFile")

def _first_line(text: str) -> str:
    return next((s.strip()[:200] for s in text.splitlines() if s.strip()), "")

def _record(title: str, body: str, page: str) -> dict | None:
    title, body = title.strip(), body.strip()
    if not body:
        return None
    if len(title) > MAX_CHARS or len(body) > MAX_CHARS:
        raise ValueError("Nội dung vượt quá giới hạn 6000 ký tự.")
    return {"title": title, "body": body, "page": page}

def _check_zip(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        if sum(i.file_size for i in zf.infolist()) > MAX_EXPANDED:
            raise ValueError("Tệp nén vượt quá giới hạn 35MB khi giải nén.")
        for info in zf.infolist():
            name = info.filename.lower()
            if any(k in name for k in FORBIDDEN) or (name.endswith(".rels") and b"External" in zf.read(info)):
                raise ValueError("Tệp chứa macro hoặc liên kết ngoài không được phép.")

def _pdf(data: bytes) -> list[dict]:
    from pypdf import PdfReader
    if any(t in data for t in BAD_PDF):
        raise ValueError("Tệp PDF chứa mã hoặc tải ngoài không được phép.")
    if b"%PDF-" not in data[:1024]:raise ValueError("Tệp PDF không hợp lệ.")
    pages=PdfReader(io.BytesIO(data)).pages
    if len(pages)>100:raise ValueError("Tối đa 100 trang mỗi lần nhập.")
    out=[]
    for n,p in enumerate(pages,1):
        text=p.extract_text() or ""
        label=str(n)
        if not text.strip() and "/XObject" in (p.get("/Resources") or {}):
            from ocr_local import recognize
            text=recognize(data,n)
            label+=" (OCR, cần rà soát)"
        rec=_record(_first_line(text),text,label)
        if rec:out.append(rec)
    return out

def _docx(data: bytes) -> list[dict]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    _check_zip(data)
    doc = Document(io.BytesIO(data))
    parts = []
    for el in doc.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p": parts.append(Paragraph(el, doc).text)
        elif tag == "tbl": parts += ["\t".join(c.text.replace("\n", " ") for c in r.cells) for r in Table(el, doc).rows]
    text = "\n".join(p for p in parts if p.strip())
    rec = _record(_first_line(text), text, "1")
    return [rec] if rec else []

def _xlsx(data: bytes) -> list[dict]:
    from openpyxl import load_workbook
    _check_zip(data)
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        head = next(rows := ws.iter_rows(values_only=True), ())
        if [str(c or "").strip().lower() for c in head[:2]] != ["title", "body"]:
            raise ValueError("Tệp XLSX phải có dòng tiêu đề title,body.")
        return [r for row in rows
                if (r := _record("" if not row or row[0] is None else str(row[0]),
                                 "" if not row or len(row) < 2 or row[1] is None else str(row[1]),
                                 ws.title))]
    finally:
        wb.close()

def _txt(data: bytes) -> list[dict]:
    text = data.decode("utf-8-sig")
    rec = _record(_first_line(text), text, "1")
    return [rec] if rec else []

HANDLERS = {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx, ".txt": _txt}

def extract(name: str, data: bytes) -> list[dict]:
    if not isinstance(name, str) or not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError("Tham số đầu vào không hợp lệ hoặc tệp rỗng.")
    data = bytes(data)
    if len(data) > MAX_FILE:
        raise ValueError("Tệp vượt quá giới hạn 6MB.")
    if (ext := "." + name.rsplit(".", 1)[-1].lower() if "." in name else "") not in HANDLERS:
        raise ValueError("Định dạng tệp không được hỗ trợ.")
    try:
        out = HANDLERS[ext](data)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("Tệp không hợp lệ hoặc không đọc được.") from e
    if not out or len(out) > MAX_RESULTS:
        raise ValueError("Không tìm thấy nội dung văn bản." if not out else "Vượt quá giới hạn 100 kết quả.")
    return out