"""Milestone 3: Docling tables, merged by table number, checked against the PDF text."""
import re
import pandas as pd
import pymupdf
from common import PDF, SKU, docling_document, save

def clean(v):
    return re.sub(r"\s+", " ", str(v)).strip()

pdf = pymupdf.open(PDF)
doc = docling_document()
tables = {}
for t in doc.tables:
    page_no = t.prov[0].page_no
    page = pdf[page_no - 1]
    box = t.prov[0].bbox.to_top_left_origin(page.rect.height)
    rect = pymupdf.Rect(box.l, box.t, box.r, box.b)
    caps = [(b[3], b[4]) for b in page.get_text("blocks")
            if re.match(r"Table \d+:", b[4]) and b[1] <= rect.y0 + 15]
    if not caps:
        print("WARNING: table without caption on page", page_no)
        continue
    cap = clean(max(caps)[1])
    num = int(re.match(r"Table (\d+)", cap)[1])
    df = t.export_to_dataframe(doc=doc).fillna("")
    cols = [clean(c) for c in df.columns]
    rows = [[clean(v) for v in r] for r in df.values.tolist()]
    entry = tables.setdefault(num, {"table": num, "title": cap, "pages": [], "columns": cols,
                                    "rows": [], "issues": [], "bboxes": []})
    if len(cols) != len(entry["columns"]):
        entry["issues"].append(f"column count changes on page {page_no}")
    entry["pages"].append(page_no)
    entry["bboxes"].append({"page": page_no, "bbox": list(rect)})
    entry["rows"] += [{"page": page_no, "cells": r} for r in rows]
    # Every SKU printed inside the table area must survive extraction.
    found = set(SKU.findall(" ".join(cols + sum(rows, []))))
    missing = set(SKU.findall(page.get_text(clip=rect + (-3, -3, 3, 3)))) - found
    if missing:
        entry["issues"].append(f"page {page_no}: missing SKUs {sorted(missing)}")

for num in range(1, 10):
    e = tables.get(num)
    if not e:
        print(f"Table {num}: NOT FOUND")
        continue
    if any(not c for r in e["rows"] for c in r["cells"]):
        e["issues"].append("empty cells: check merged cells against page image")
    seen = [tuple(r["cells"]) for r in e["rows"]]
    if len(seen) != len(set(seen)):
        e["issues"].append("duplicate rows")
    e["status"] = "needs_review" if e["issues"] else "auto_checks_passed"
    save(f"tables/table_{num}.json", e)
    pd.DataFrame(seen).to_csv(f"{__import__('common').OUT}/tables/table_{num}.csv", index=False)
    print(f"Table {num}: {len(seen)} rows, {e['status']} {e['issues']}")
save("tables/tables_normalized.json", [tables[n] for n in sorted(tables)])
