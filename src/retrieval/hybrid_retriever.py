"""Milestone 8: route a question to product, table, graph, vector and figure retrieval."""
import json, logging, os, re, sys
from functools import lru_cache
from getpass import getpass
from pathlib import Path

logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)
OUT = Path(__file__).resolve().parents[2] / "processed"
SKU = re.compile(r"(?<!\d)(?:2098|4098)-\d{4}")
STOP = {"what", "which", "with", "range", "rating", "sensor", "base", "show", "this", "that",
        "does", "from", "supply", "4098", "2098", "heat", "smoke", "alarm", "relay"}

def load(rel):
    path = OUT / rel
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

def words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower())
            if len(w) > 3 and w not in STOP and not w.isdigit()}

@lru_cache
def connection():
    return {"url": os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687"),
            "username": os.getenv("NEO4J_USER", "neo4j"),
            "password": os.getenv("NEO4J_PASSWORD") or getpass("Neo4j password: ")}

def graph(skus):
    from neo4j import GraphDatabase
    c = connection()
    with GraphDatabase.driver(c["url"], auth=(c["username"], c["password"])) as driver:
        records = driver.execute_query(
            "MATCH (a:Product)-[r:COMPATIBLE_WITH|SUPPORTS|VARIANT_OF]->(b:Product) "
            "WHERE a.sku IN $skus OR b.sku IN $skus "
            "RETURN a.sku AS source, type(r) AS relation, b.sku AS target, r.evidence AS evidence",
            skus=skus).records
    return [r.data() for r in records]

@lru_cache
def store():
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_neo4j import Neo4jVector
    emb = HuggingFaceEmbeddings(model_name="BAAI/bge-small-en-v1.5",
                                encode_kwargs={"normalize_embeddings": True})
    return Neo4jVector.from_existing_index(emb, index_name="chunk_embeddings",
                                           node_label="Chunk", **connection())

def vector(question, k=4):
    return [{"text": d.page_content, "page": d.metadata.get("page"), "score": round(s, 3)}
            for d, s in store().similarity_search_with_score(question, k=k)]

def related_figures(q, skus):
    """One diagram per product in the question (at most two), even if none was asked for."""
    figures = load("images/figures_metadata.json")
    for pattern, sku in (("smoke|photoelectric", "4098-9714"), ("high temperature", "4098-9734"),
                         ("led (alarm )?indicator", "2098-9808")):
        if not skus and re.search(pattern, q):
            skus = [sku]
    picked = {}
    for sku in skus:
        matches = [f for f in figures if sku in SKU.findall(f["caption"])
                   or (sku == "2098-9808" and f["figure_number"] == 2)]
        if matches:
            f = max(matches, key=lambda f: f["figure_number"])  # prefer the dimensioned drawing
            picked[f["figure_id"]] = f
    if "mount" in q:
        picked.update({f["figure_id"]: f for f in figures if f["figure_number"] == 3})
    return list(picked.values())[:2]

def retrieve(question):
    q = question.lower()
    skus = list(dict.fromkeys(SKU.findall(question)))
    products = {p["sku"]: p for p in load("products/products.json")}
    ev = {"question": question, "unknown_skus": [s for s in skus if s not in products],
          "products": [products[s] for s in skus if s in products]}

    specs = load("products/specifications.json")
    if skus:
        specs = [s for s in specs if not s["applies_to"] or set(s["applies_to"]) & set(skus)]
    matched = [s for s in specs if words(s["name"]) & words(question)]
    if not matched and re.search(r"spec|rating|current|voltage", q):
        matched = [s for s in specs if set(s["applies_to"]) & set(skus)]
    ev["specifications"] = matched
    ev["tables"] = [t for t in load("tables/tables_normalized.json")
                    if (t["table"] == 2 and "spacing" in q) or f"table {t['table']}" in q]

    known = [s for s in skus if s in products]
    relational = re.search(r"compatib|support|relay|base|accessor|compare|difference|colou?r", q)
    ev["relationships"] = graph(known) if known and relational else []

    numbers = [int(n) for n in re.findall(r"fig(?:ure|\.)?\s*(\d+)", q)]
    wants = re.search(r"figure|diagram|picture|image|drawing", q)
    ev["figures"] = [f for f in load("images/figures_metadata.json")
                     if f["figure_number"] in numbers
                     or (wants and not numbers and set(SKU.findall(f["caption"])) & set(skus))]

    structured = any(ev[k] for k in ("products", "specifications", "tables",
                                     "relationships", "figures"))
    explain = re.search(r"\b(how|why|explain|happens|can)\b", q)
    missing = ev["unknown_skus"] or numbers
    ev["passages"] = vector(question) if explain or (not structured and not missing) else []
    # Added after the passage decision, so an automatic diagram never suppresses text search.
    if not ev["figures"] and not numbers and not ev["unknown_skus"]:
        ev["figures"] = related_figures(q, skus)
    return ev

if __name__ == "__main__":
    ev = retrieve(" ".join(sys.argv[1:]) or "Show Figure 4")
    print("Unknown SKUs:", ev["unknown_skus"])
    for p in ev["products"]:
        print("Product:", p["sku"], p["name"], p["restrictions"])
    for s in ev["specifications"]:
        print("Spec:", s["name"], "=", s["value"], f"(Table {s['table']}, page {s['page']})")
    for r in ev["relationships"]:
        print("Link:", r["source"], r["relation"], r["target"])
    for t in ev["tables"]:
        print("Table:", t["table"], [r["cells"] for r in t["rows"]])
    for f in ev["figures"]:
        print("Figure:", f["figure_number"], f["image_path"])
    for p in ev["passages"]:
        print("Passage:", p["score"], "page", p["page"], repr(p["text"][:90]))