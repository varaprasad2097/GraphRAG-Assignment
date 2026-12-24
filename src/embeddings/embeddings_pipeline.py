"""Milestone 7: embed chunks into a Neo4j vector index, then test semantic search.
Run with no arguments to build and test, or pass a question to search only."""
import json, logging, os, sys
from getpass import getpass
from pathlib import Path
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_neo4j import Neo4jVector

# Hide the harmless Neo4j deprecation notice raised inside langchain-neo4j.
logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parents[2]
embeddings = HuggingFaceEmbeddings(model_name="BAAI/bge-small-en-v1.5",
                                   encode_kwargs={"normalize_embeddings": True})
conn = {"url": os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687"),
        "username": os.getenv("NEO4J_USER", "neo4j"),
        "password": os.getenv("NEO4J_PASSWORD") or getpass("Neo4j password: ")}
names = {"index_name": "chunk_embeddings", "node_label": "Chunk"}

if len(sys.argv) == 1:
    chunks = json.loads((ROOT / "processed/chunks/chunks.json").read_text(encoding="utf-8"))
    # Drop heading-only chunks, and give every other chunk its heading for context.
    chunks = [c for c in chunks if c["text"].strip() != c["section"].strip()]
    docs = []
    for c in chunks:
        text = c["text"]
        if not text.startswith(c["section"]):
            text = f"{c['section']}\n{text}"
        docs.append(Document(page_content=text,
                             metadata={k: v for k, v in c.items() if k != "text"}))
    store = Neo4jVector.from_documents(
        docs, embeddings, ids=[c["chunk_id"] for c in chunks],
        pre_delete_collection=True, **conn, **names)
    print("Indexed", len(docs), "chunks")
    questions = ["How does the system reduce false alarms?",
                 "Can a heat sensor be used to warn about freezing?"]
else:
    store = Neo4jVector.from_existing_index(embeddings, **conn, **names)
    questions = [" ".join(sys.argv[1:])]

for q in questions:
    print("\nQ:", q)
    for doc, score in store.similarity_search_with_score(q, k=3):
        m = doc.metadata
        print(f"  {score:.3f} page {m.get('page')} [{m.get('section')}] {doc.page_content[:100]!r}")