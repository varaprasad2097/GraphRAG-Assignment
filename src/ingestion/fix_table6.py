"""Rebuild Table 6 (pages 4-5) as two columns from the PDF's own text."""
import json, re
import pandas as pd
import pymupdf
from common import PDF, OUT, save

def clean(v):
    return re.sub(r"\s+", " ", v or "").strip()

rows = []
with pymupdf.open(PDF) as pdf:
    for page_no in (4, 5):
        found = sorted(pdf[page_no - 1].find_tables().tables, key=lambda t: t.bbox[1])
        table = found[-1] if page_no == 4 else found[0]  # bottom of p4, top of p5
        for raw in table.extract():
            cells = [clean(c) for c in raw if clean(c)]
            if len(cells) < 2 or cells[0] == "Specification":
                continue  # title and header rows
            spec, rating = " ".join(cells[:-1]), cells[-1]
            if "with 4098-" in spec:
                sensor = spec[spec.index("with 4098-"):]
                spec = f"Operating temperature range {sensor}"
            rows.append({"page": page_no, "cells": [spec, rating]})

entry = {"table": 6, "title": "Table 6: General operating specifications", "pages": [4, 5],
         "columns": ["Specification", "Rating"], "rows": rows, "issues": [],
         "method": "pymupdf find_tables", "status": "needs_manual_check"}
save("tables/table_6.json", entry)
pd.DataFrame([r["cells"] for r in rows], columns=entry["columns"]).to_csv(
    OUT / "tables" / "table_6.csv", index=False, encoding="utf-8-sig")
allfile = OUT / "tables" / "tables_normalized.json"
if allfile.exists():
    tables = json.loads(allfile.read_text(encoding="utf-8"))
    save("tables/tables_normalized.json", [entry if t["table"] == 6 else t for t in tables])
print(len(rows), "rows")
for r in rows:
    print(r["page"], r["cells"])