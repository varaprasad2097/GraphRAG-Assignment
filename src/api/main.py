"""Milestone 10: FastAPI backend."""
import logging, sys
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src/workflow"), str(ROOT / "src/retrieval")]
from chatbot_graph import ask
from hybrid_retriever import load

app = FastAPI(title="TrueAlarm GraphRAG API")

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)

def find(items, key, value):
    for item in items:
        if item[key] == value:
            return item
    raise HTTPException(404, f"{value} not found")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/chat")
def chat(request: ChatRequest):
    try:
        result = ask(request.question)
    except Exception as e:
        logging.exception("Chat failed")
        raise HTTPException(503, f"{type(e).__name__}: {e}")
    result["figures"] = [{"figure_id": f["figure_id"], "caption": f["caption"], "page": f["page"],
                          "image_url": f"/figures/{f['figure_id']}"} for f in result["figures"]]
    return result

@app.get("/products/{sku}")
def product(sku: str):
    record = find(load("products/products.json"), "sku", sku)
    return {**record,
            "specifications": [s for s in load("products/specifications.json")
                               if sku in s["applies_to"]],
            "compatibility": [c for c in load("products/compatibility.json")
                              if sku in (c["source"], c["target"])]}

@app.get("/tables/{table_id}")
def table(table_id: int):
    return find(load("tables/tables_normalized.json"), "table", table_id)

@app.get("/figures/{figure_id}")
def figure(figure_id: str):
    record = find(load("images/figures_metadata.json"), "figure_id", figure_id)
    path = ROOT / record["image_path"]
    if not path.exists():
        raise HTTPException(404, "Image file is missing")
    return FileResponse(path, media_type="image/png")
