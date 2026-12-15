"""Small PDFs written byte by byte, so tests need no PDF library of their own."""

from __future__ import annotations


def pdf(text: str | list[str | None] | None = "", modified: str = "D:20260101000000Z", pages: int = 1,
        size: tuple[int, int] = (300, 200)) -> bytes:
    """One page per string (None or "" is a blank page), or `pages` blank pages; Helvetica text, ModDate set."""
    texts = [text] if isinstance(text, str) or text is None else text
    texts = texts * pages if len(texts) == 1 else texts
    kids = [3 + 2 * i for i in range(len(texts))]
    info = 3 + 2 * len(texts)
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{k} 0 R" for k in kids).encode(), len(kids))]
    for page_text in texts:
        escaped = (page_text or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 20 100 Td ({escaped}) Tj ET".encode() if page_text else b""
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R /Resources "
                       b"<< /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>"
                       % (*size, len(objects) + 2))
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
    objects.append(b"<< /ModDate (%s) >>" % modified.encode())
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, info, xref)
    return bytes(out)
