import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "data" / "1-S4098-0019.pdf"
OUT = ROOT / "processed"
DOC_ID = "S4098-0019"
SKU = re.compile(r"\b(?:2098|4098)-\d{4}(?:-?IND)?\b")

def save(rel, data):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def docling_document():
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
    opts = PdfPipelineOptions(do_ocr=False, do_table_structure=True)  # text layer exists
    opts.table_structure_options.mode = TableFormerMode.ACCURATE
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    return conv.convert(PDF).document
