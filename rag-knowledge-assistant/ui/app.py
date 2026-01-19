import os
from typing import Any, Dict, Optional

import requests
import streamlit as st

BACKEND_URL = os.getenv("UI_BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")

UI_CHAT_TIMEOUT_SEC = int(os.getenv("UI_CHAT_TIMEOUT_SEC", "600"))
UI_GET_TIMEOUT_SEC = int(os.getenv("UI_GET_TIMEOUT_SEC", "60"))

st.set_page_config(page_title="RAG Enterprise Document Assistant", layout="wide")


def _post_json(path: str, payload: dict) -> requests.Response:
    return requests.post(f"{BACKEND_URL}{path}", json=payload, timeout=UI_CHAT_TIMEOUT_SEC)


def _get(path: str) -> requests.Response:
    return requests.get(f"{BACKEND_URL}{path}", timeout=UI_GET_TIMEOUT_SEC)


st.title("RAG Enterprise Document Assistant")
st.caption("FastAPI + Streamlit + PostgreSQL pgvector + Ollama + SentenceTransformers")

try:
    hr = requests.get(f"{BACKEND_URL}/health", timeout=2)
    if hr.status_code == 200:
        st.success(f"Backend connected: {BACKEND_URL}")
    else:
        st.warning(f"Backend not healthy ({hr.status_code}). URL: {BACKEND_URL}")
except Exception as e:
    st.error(
        "Backend is not reachable. "
        f"UI_BACKEND_URL={BACKEND_URL}. "
        "Start the FastAPI backend on port 8000, then refresh the page. "
        f"Details: {e}"
    )

col_left, col_right = st.columns([1, 2], gap="large")

with col_left:
    st.subheader("Upload Documents")
    st.write("Upload PDF/DOCX and tag it with metadata.")

    group_name = st.text_input("group_name", value="Laser Tech Team")
    doc_type = st.selectbox("doc_type", options=["report", "policy", "paper"], index=0)
    up_file = st.file_uploader("Choose a PDF or DOCX", type=["pdf", "docx"])

    if st.button("Upload", type="primary", disabled=up_file is None):
        if up_file is None:
            st.error("Pick a file first")
        else:
            try:
                files = {"file": (up_file.name, up_file.getvalue())}
                data = {"group_name": group_name, "doc_type": doc_type}
                resp = requests.post(f"{BACKEND_URL}/upload", files=files, data=data, timeout=300)
                if resp.status_code != 200:
                    st.error(f"Upload failed: {resp.status_code} {resp.text}")
                else:
                    j = resp.json()
                    st.success(f"Uploaded. document_id={j['document_id']} chunks={j['chunks_created']}")
            except Exception as e:
                st.error(f"Upload error: {e}")

    st.divider()
    st.subheader("Documents")
    if st.button("Refresh list"):
        st.session_state["refresh_docs"] = True

    if st.session_state.get("refresh_docs") or "docs_cached" not in st.session_state:
        try:
            r = _get("/documents")
            if r.status_code == 200:
                st.session_state["docs_cached"] = r.json()
            else:
                st.session_state["docs_cached"] = []
                st.warning(f"Failed to list documents: {r.status_code} {r.text}")
        except Exception as e:
            st.session_state["docs_cached"] = []
            st.warning(f"Failed to list documents: {e}")
        st.session_state["refresh_docs"] = False

    docs = st.session_state.get("docs_cached", [])
    if not docs:
        st.info("No documents uploaded yet")
    else:
        st.dataframe(docs, use_container_width=True, hide_index=True)

with col_right:
    st.subheader("Chat")

    with st.expander("Filters", expanded=True):
        f_group = st.text_input("Filter: group_name (optional)", value="")
        f_type = st.text_input("Filter: doc_type (optional)", value="")
        top_k = st.slider("Top-K", min_value=1, max_value=10, value=5)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

            if m.get("sources"):
                st.markdown("**Sources**")
                st.dataframe(m["sources"], use_container_width=True, hide_index=True)

    prompt = st.chat_input("Ask a question about your documents...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    filters: dict[str, str] = {}
                    if f_group.strip():
                        filters["group_name"] = f_group.strip()
                    if f_type.strip():
                        filters["doc_type"] = f_type.strip()

                    payload: dict[str, Any] = {"question": prompt, "top_k": int(top_k)}
                    if filters:
                        payload["filters"] = filters

                    resp = _post_json("/chat", payload)
                    if resp.status_code != 200:
                        st.error(f"Chat failed: {resp.status_code} {resp.text}")
                        assistant_msg = {"role": "assistant", "content": "(error)"}
                    else:
                        data = resp.json()
                        answer = data.get("answer", "")
                        sources = data.get("sources", [])
                        st.markdown(answer)
                        if sources:
                            st.markdown("**Sources**")
                            st.dataframe(sources, use_container_width=True, hide_index=True)
                        assistant_msg = {"role": "assistant", "content": answer, "sources": sources}

                    st.session_state.messages.append(assistant_msg)

                except Exception as e:
                    st.error(f"Chat error: {e}")
                    st.session_state.messages.append({"role": "assistant", "content": f"Error: {e}"})
