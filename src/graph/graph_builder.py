"""Milestone 6: load the validated records into Neo4j."""
import json, os, sys
from getpass import getpass
from pathlib import Path
from neo4j import GraphDatabase

OUT = Path(__file__).resolve().parents[2] / "processed"

def load(rel):
    return json.loads((OUT / rel).read_text(encoding="utf-8"))

products = load("products/products.json")
links = load("products/compatibility.json")
specs = load("products/specifications.json")
figs = OUT / "images/figures_metadata.json"
figures = load("images/figures_metadata.json") if figs.exists() else []

password = os.getenv("NEO4J_PASSWORD") or getpass("Neo4j password: ")
driver = GraphDatabase.driver(os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687"),
                              auth=(os.getenv("NEO4J_USER", "neo4j"), password))
driver.verify_connectivity()

def run(query, **params):
    return driver.execute_query(query, **params).records

run("CREATE CONSTRAINT product_sku IF NOT EXISTS FOR (p:Product) REQUIRE p.sku IS UNIQUE")
# Rebuild only the labels this project owns.
run("MATCH (n) WHERE n:Product OR n:Specification OR n:Figure OR n:DocumentPage DETACH DELETE n")

for p in products:
    props = {k: v for k, v in p.items() if k != "variant_of"}
    run(f"MERGE (n:Product {{sku: $sku}}) SET n += $props, n:{p['type']}", sku=p["sku"], props=props)
for p in products:
    if p.get("variant_of"):
        run("MATCH (a:Product {sku:$a}), (b:Product {sku:$b}) MERGE (a)-[:VARIANT_OF]->(b)",
            a=p["sku"], b=p["variant_of"])
for l in links:
    evidence = [f"Table {e['table']}, page {e['page']}" for e in l["evidence"]]
    run(f"MATCH (a:Product {{sku:$a}}), (b:Product {{sku:$b}}) "
        f"MERGE (a)-[r:{l['relation']}]->(b) SET r.evidence = $evidence",
        a=l["source"], b=l["target"], evidence=evidence)
for i, s in enumerate(specs):
    run("CREATE (:Specification {id:$id, name:$name, value:$value, table:$table, page:$page})",
        id=i, **{k: s[k] for k in ("name", "value", "table", "page")})
    run("MATCH (p:Product), (s:Specification {id:$id}) WHERE p.sku IN $skus "
        "MERGE (p)-[:HAS_SPECIFICATION]->(s)", id=i, skus=s["applies_to"])
for f in figures:
    run("MERGE (d:DocumentPage {page:$page}) "
        "MERGE (g:Figure {figure_id:$id}) SET g.caption=$caption, g.image_path=$path "
        "MERGE (g)-[:APPEARS_ON]->(d)",
        page=f["page"], id=f["figure_id"], caption=f["caption"], path=f["image_path"])

print("Figures loaded:", len(figures))
for r in run("MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n ORDER BY t"):
    print(r["t"], r["n"])
print("Accessories for 4098-9791:", [r["s"] for r in run(
    "MATCH (:Product {sku:'4098-9791'})-[:SUPPORTS]->(a) RETURN a.sku AS s ORDER BY s")])
driver.close()