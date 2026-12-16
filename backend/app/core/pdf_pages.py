"""extract.py's child, one process per PDF: PATH FIRST LAST BUDGET prints {"total", "pages"} as JSON (BUDGET 0: no
limit); --keep N PATH writes pages 1..N as a PDF, or nothing when there are no more; --render OUTDIR PATH PAGE...
writes OUTDIR/<page>.jpg; --toc PATH prints [[level, page, title], ...]; --covered PATH PAGE... prints {page: share
of the page its largest image covers}."""

import io
import json
import sys

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c


def text(path: str, first: int, last: int, budget: int) -> None:
    doc = pdfium.PdfDocument(path)
    try:
        total, pages, used = len(doc), [], 0
        for i in range(first - 1, min(last, total)):
            pages.append(doc[i].get_textpage().get_text_range())
            used += len(pages[-1])
            if budget and used > budget:
                break
    finally:
        doc.close()
    json.dump({"total": total, "pages": pages}, sys.stdout)


def keep(path: str, n: int) -> None:
    doc = pdfium.PdfDocument(path)
    try:
        if len(doc) > n:
            cut, out = pdfium.PdfDocument.new(), io.BytesIO()
            cut.import_pages(doc, list(range(n)))
            cut.save(out)
            cut.close()
            sys.stdout.buffer.write(out.getvalue())
    finally:
        doc.close()


def render(outdir: str, path: str, pages: list[int]) -> None:
    doc = pdfium.PdfDocument(path)
    try:
        for n in pages:
            page = doc[n - 1]
            scale = min(150 / 72, 2000 / max(page.get_size()))  # 150 dpi, the long side capped for the model's API
            page.render(scale=scale, grayscale=True).to_pil().save(f"{outdir}/{n}.jpg", "JPEG", quality=85)
    finally:
        doc.close()


def covered(path: str, pages: list[int]) -> None:
    doc = pdfium.PdfDocument(path)
    try:
        out = {}
        for n in pages:
            page = doc[n - 1]
            x0, y0, x1, y1 = page.get_mediabox()
            w, h = x1 - x0, y1 - y0
            share = 0.0
            # Top level only, in page space: a scanner's image wrapped in a form is measured by the form's bounds.
            kinds = (pdfium_c.FPDF_PAGEOBJ_IMAGE, pdfium_c.FPDF_PAGEOBJ_FORM)
            for obj in page.get_objects(filter=kinds, max_depth=1):
                left, bottom, right, top = obj.get_bounds()
                area = max(0, min(right, x1) - max(left, x0)) * max(0, min(top, y1) - max(bottom, y0))
                share = max(share, area / (w * h) if w and h else 0.0)
            out[n] = round(share, 3)
    finally:
        doc.close()
    json.dump(out, sys.stdout)


def toc(path: str) -> None:
    doc = pdfium.PdfDocument(path)
    try:
        items = []
        for mark in doc.get_toc():
            dest = mark.get_dest()
            index = dest.get_index() if dest else None
            if index is not None:
                items.append([mark.level, index + 1, mark.get_title()])
    finally:
        doc.close()
    json.dump(items, sys.stdout)


if __name__ == "__main__":
    if sys.argv[1] == "--keep":
        keep(sys.argv[3], int(sys.argv[2]))
    elif sys.argv[1] == "--render":
        render(sys.argv[2], sys.argv[3], [int(a) for a in sys.argv[4:]])
    elif sys.argv[1] == "--covered":
        covered(sys.argv[2], [int(a) for a in sys.argv[3:]])
    elif sys.argv[1] == "--toc":
        toc(sys.argv[2])
    else:
        text(sys.argv[1], *(int(a) for a in sys.argv[2:5]))
