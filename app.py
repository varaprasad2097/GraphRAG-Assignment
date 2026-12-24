"""Milestone 11: Streamlit chat interface. Needs the FastAPI server running."""
import os, re
import pandas as pd
import requests
import streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000")
st.set_page_config(page_title="TrueAlarm GraphRAG Assistant")
st.title("TrueAlarm GraphRAG Assistant")

@st.cache_data(show_spinner=False)
def fetch_figure(url):
    r = requests.get(API + url, timeout=30)
    r.raise_for_status()
    return r.content

def show_table(number):
    r = requests.get(f"{API}/tables/{number}", timeout=30)
    if not r.ok:
        return
    t = r.json()
    rows = [row["cells"] for row in t["rows"]]
    width = max(map(len, rows))
    cols = t.get("columns", [])
    if len(cols) != width or len(set(cols)) != width or all(str(c).isdigit() for c in cols):
        cols = [f"Column {i}" for i in range(1, width + 1)]
    rows = [row + [""] * (width - len(row)) for row in rows]
    with st.expander(t["title"]):
        st.dataframe(pd.DataFrame(rows, columns=cols), hide_index=True)

def show(message):
    st.markdown(message["content"])
    for f in message.get("figures", []):
        try:
            st.image(fetch_figure(f["image_url"]), caption=f["caption"])
        except requests.RequestException:
            st.warning(f"Could not load {f['figure_id']}")
    sources = message.get("sources", [])
    if sources:
        st.caption("Sources: " + " · ".join(sources))
        for n in sorted({int(n) for s in sources for n in re.findall(r"Table (\d+)", s)}):
            show_table(n)

history = st.session_state.setdefault("history", [])
with st.sidebar:
    try:
        requests.get(f"{API}/health", timeout=3).raise_for_status()
        st.success("Connected")
    except requests.RequestException:
        st.error("API not running")
    if st.button("Clear chat"):
        history.clear()

for message in history:
    with st.chat_message(message["role"]):
        show(message)

if question := st.chat_input("Ask a question about the datasheet...", max_chars=1000):
    history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching the datasheet..."):
                r = requests.post(f"{API}/chat", json={"question": question}, timeout=120)
                r.raise_for_status()
            data = r.json()
            reply = {"role": "assistant", "content": data["answer"],
                     "sources": data["sources"], "figures": data["figures"]}
        except requests.RequestException:
            reply = {"role": "assistant", "content": "The request failed. Check the API server log."}
        show(reply)
        history.append(reply)