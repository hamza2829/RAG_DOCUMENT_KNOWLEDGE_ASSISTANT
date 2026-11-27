# RAG Document Knowledge Assistant

A retrieval-augmented document assistant for uploading PDF and DOCX files, searching their contents, and answering questions with document-grounded responses and source references.

## How it works

1. Upload a document with group and document-type metadata.
2. The FastAPI backend extracts and chunks its text, generates embeddings, and stores them in PostgreSQL with pgvector.
3. For a question, the backend retrieves relevant chunks and asks the configured language model to answer only from that context. Responses include source details; when the answer is not in the documents, the assistant is instructed to reply `Not found in documents.`
4. A Streamlit interface provides document upload and chat.

## Technology

- FastAPI and Uvicorn backend
- PostgreSQL with pgvector for vector storage and retrieval
- SentenceTransformers `all-MiniLM-L6-v2` embeddings (384 dimensions)
- Ollama local models or an OpenAI-compatible hosted API
- Streamlit UI

## Setup and usage

See the [detailed project README](rag-knowledge-assistant/README.md) for prerequisites, Windows setup, environment variables, API endpoints, Docker Compose, and troubleshooting.

The repository includes an optional Docker Compose setup. Hosted model providers require your own API key; keep credentials in a local `.env` file and do not commit them.

## Evaluation

The `rag-knowledge-assistant/evaluation` directory contains the retrieval evaluation questions and runner. The existing guide explains how to run it and interpret Top-1 and Top-5 retrieval accuracy.