"""Milestone 4: crop original figures (caption sits ABOVE each one), then OCR them."""
import re, sys
import pymupdf
from common import PDF, OUT, save

use_ocr = "--no-ocr" not in sys.argv
if use_ocr:
    from paddleocr import PaddleOCR
    ocr = PaddleOCR(lang="en", enable_mkldnn=False, use_doc_orientation_classify=False,
                    use_doc_unwarping=False, use_textline_orientation=False)
(OUT / "images").mkdir(parents=True, exist_ok=True)
meta = []
with pymupdf.open(PDF) as doc:
    for page in doc:
        images = [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
        for b in page.get_text("blocks"):
            m = re.match(r"Figure (\d+):", b[4])
            if not m:
                continue
            cap, n = pymupdf.Rect(b[:4]), int(m[1])
            mid = page.rect.width / 2
            below = [r for r in images if r.y0 >= cap.y1 - 3 and r.height > 40
                     and (r.x0 + r.x1 > 2 * mid) == (cap.x0 + cap.x1 > 2 * mid)]
            if not below:
                print("Figure", n, "needs manual crop")
                continue
            clip = (min(below, key=lambda r: r.y0) + (-4, -2, 4, 0)) & page.rect
            path = OUT / "images" / f"figure_{n}.png"
            page.get_pixmap(clip=clip, dpi=250).save(path)
            words = []
            if use_ocr:
                for res in ocr.predict(str(path)):
                    words += [t for t, s in zip(res["rec_texts"], res["rec_scores"]) if s > 0.6]
            meta.append({"figure_id": f"figure_{n}", "figure_number": n,
                         "caption": " ".join(b[4].split()), "page": page.number + 1,
                         "bbox": list(clip), "image_path": f"processed/images/figure_{n}.png",
                         "ocr_text": words, "source": "original_pdf"})
save("images/figures_metadata.json", sorted(meta, key=lambda f: f["figure_number"]))
print(len(meta), "figures saved")

