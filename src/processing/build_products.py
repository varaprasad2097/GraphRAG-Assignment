"""Milestone 5: validated tables -> products, specifications, compatibility (JSON + SQLite)."""
import json, re, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingestion"))
from common import OUT, save

SKU = re.compile(r"(?:2098|4098)-\d{4}")
T = {t["table"]: t for t in json.loads((OUT / "tables/tables_normalized.json").read_text(encoding="utf-8"))}
products, links, specs, footnotes = {}, {}, [], []

# Table 5: one merged mounting cell covers both relays, but extraction split it in two.
relay = {r["cells"][0]: r["cells"] for r in T[5]["rows"]}
a, b = relay["2098-9737"], relay["4098-9860"]
if a[3] != b[3]:
    a[3] = b[3] = f"{a[3]} {b[3]}".strip()

def link(source, relation, target, table, page):
    item = links.setdefault((source, relation, target),
                            {"source": source, "relation": relation, "target": target, "evidence": []})
    item["evidence"].append({"table": table, "page": page})

for num, kind in ((3, "SensorBase"), (4, "Sensor"), (5, "Accessory")):
    white = None
    for row in T[num]["rows"]:
        cells, page = row["cells"], row["page"]
        sku = SKU.search(cells[0])[0]
        p = {"sku": sku, "type": kind, "document_id": "S4098-0019", "source_page": page,
             "source_table": f"Table {num}", "restrictions": [],
             "aliases": [x for x in re.findall(r"\d{4}-\d{4}-?IND", cells[0])]}
        if num in (3, 4):
            p.update(color=cells[1], name=cells[2], mounting=cells[4])
            if cells[1] == "White":
                white = sku
            elif white:
                p["variant_of"] = white
            if "NOT compatible" in cells[0]:
                p["restrictions"].append("Not compatible with the 2120 CDT")
        else:
            p.update(name=cells[1], mounting=cells[3])
        products[sku] = p
        compat = cells[3] if num != 5 else cells[2]
        for other in SKU.findall(compat):
            if num == 4:
                link(sku, "COMPATIBLE_WITH", other, num, page)
            elif num == 3:
                link(sku, "SUPPORTS", other, num, page)
            else:
                link(other, "SUPPORTS", sku, num, page)

products["4098-9734"]["restrictions"].append(
    "Only compatible with IDNet on the 4100ES, 4010ES, and 4007ES")

for num, applies in ((6, []), (7, ["4098-9791", "2098-9737"]), (8, ["4098-9780", "4098-9860"]),
                     (9, ["4098-9822"])):
    for row in T[num]["rows"]:
        name, value = row["cells"][0], row["cells"][-1]
        if name == "Specification":
            continue
        if name.startswith("Note:"):
            footnotes.append({"table": num, "text": name})
            continue
        specs.append({"name": name, "value": value, "applies_to": applies or SKU.findall(name),
                      "table": num, "page": row["page"]})

issues = [{"page": 2, "issue": "Table 1 prints 2098-9739; elsewhere the relay is 2098-9737. Confirm."}]
for name, data in (("products", list(products.values())), ("compatibility", list(links.values())),
                   ("specifications", specs), ("footnotes", footnotes), ("source_issues", issues)):
    save(f"products/{name}.json", data)

db = sqlite3.connect(OUT / "products/truealarm.db")
for name, data in (("products", list(products.values())), ("compatibility", list(links.values())),
                   ("specifications", specs)):
    cols = list(dict.fromkeys(k for d in data for k in d))
    db.execute(f"DROP TABLE IF EXISTS {name}")
    db.execute(f"CREATE TABLE {name} ({','.join(f'"{c}"' for c in cols)})")
    db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' * len(cols))})",
                   [[json.dumps(v) if isinstance(v, (list, dict)) else v
                     for v in (d.get(c) for c in cols)] for d in data])
db.commit()
db.close()
print(len(products), "products,", len(links), "relationships,", len(specs), "specifications")
