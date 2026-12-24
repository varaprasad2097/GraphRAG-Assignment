"""Milestone 2: Docling layout -> section-aware LangChain chunks."""
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from common import DOC_ID, docling_document, save

doc = docling_document()
blocks, sections, current = [], {}, "Introduction"
for item, _ in doc.iterate_items():
    text = getattr(item, "text", "").strip()
    if not text or not item.prov:
        continue
    label, page = str(item.label.value), item.prov[0].page_no
    if label == "section_header":
        current = text
    blocks.append({"page": page, "label": label, "section": current, "text": text})
    if label not in ("page_header", "page_footer"):
        sections.setdefault((page, current), []).append(text)

docs = [Document(page_content="\n".join(t),
                 metadata={"document_id": DOC_ID, "page": p, "section": s})
        for (p, s), t in sections.items()]
chunks = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100).split_documents(docs)
save("layout/document_layout.json", blocks)
save("chunks/chunks.json", [{"chunk_id": f"chunk_{i:03}", "text": c.page_content, **c.metadata}
                            for i, c in enumerate(chunks, 1)])
print(len(blocks), "blocks,", len(chunks), "chunks")
