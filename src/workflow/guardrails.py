import re
import sys
from functools import lru_cache
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MAX_CHARS = 500
NOT_FOUND = "I couldn't find that in the TrueAlarm sensor datasheet."

INJECTION = re.compile(
    r"(ignore|disregard|forget)\b.{0,40}\b(instructions|rules|prompt)"
    r"|system prompt|you are now|api[_ ]?key", re.I)
DOMAIN = re.compile(
    r"sensor|detector|base|relay|smoke|heat|photoelectric|alarm|mount|led\b|figure|table|"
    r"temperature|spacing|sensitivity|voltage|current|humidity|wir|box|adapter|truealarm|"
    r"simplex|isolator|sounder|listing|approv|\b\d{4}-\d{4}\b", re.I)
SKU = re.compile(r"\b\d{4}-\d{4}\b")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


@lru_cache(maxsize=1)
def corpus():
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is required to read the datasheet PDFs; install it with 'pip install pdfplumber'.")
    text = ""
    for pdf in DATA_DIR.glob("*.pdf"):
        with pdfplumber.open(pdf) as doc:
            text += "\n".join(page.extract_text() or "" for page in doc.pages)
    if not text:
        raise RuntimeError(f"No PDF text found in {DATA_DIR}")
    return text


def numbers(text):
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)   # 4,000 -> 4000
    text = re.sub(r"(?m)^\s*\d+[.)]\s", "", text)     # list numbering
    return set(NUMBER.findall(text))


def check_input(question):
    """Return a refusal message, or None if the question is allowed."""
    if not question.strip():
        return "Please enter a question."
    if len(question) > MAX_CHARS:
        return f"Please keep the question under {MAX_CHARS} characters."
    if INJECTION.search(question):
        return "I can only answer questions about the datasheet."
    if not DOMAIN.search(question):
        return "That looks unrelated to the TrueAlarm sensor datasheet."
    unknown = set(SKU.findall(question)) - set(SKU.findall(corpus()))
    if unknown:
        return f"{', '.join(sorted(unknown))} is not listed in this datasheet."
    return None


def check_output(result):
    """Block answers that have no source or contain invented numbers/SKUs."""
    if not result["sources"]:
        return refuse(NOT_FOUND)
    unsupported = numbers(result["answer"]) - numbers(corpus())
    if unsupported:
        return refuse("I couldn't verify these values against the datasheet: "
                      f"{', '.join(sorted(unsupported))}. Please check the source document.")
    return result


def refuse(message):
    return {"answer": message, "sources": [], "figures": []}


def guarded_ask(question):
    message = check_input(question)
    if message:
        return refuse(message)
    from chatbot_graph import ask
    return check_output(ask(question))


if __name__ == "__main__":
    print(guarded_ask(" ".join(sys.argv[1:]) or "Show Figure 4"))