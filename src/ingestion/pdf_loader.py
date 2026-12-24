"""Milestone 1: inspect pages and render previews."""
import pymupdf
from common import PDF, OUT, save

report = []
with pymupdf.open(PDF) as doc:
    for page in doc:
        n, text = page.number + 1, page.get_text(sort=True)
        (OUT / "pages").mkdir(parents=True, exist_ok=True)
        page.get_pixmap(dpi=150).save(OUT / "pages" / f"page_{n}.png")
        save(f"pages/page_{n}.json", {"page": n, "text": text})
        report.append({"page": n, "chars": len(text), "images": len(page.get_images()),
                       "drawings": len(page.get_drawings()), "needs_ocr": len(text.strip()) < 50})
save("validation/inspection_report.json", report)
print(*report, sep="\n")
