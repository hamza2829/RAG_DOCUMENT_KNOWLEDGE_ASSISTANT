-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
  id UUID PRIMARY KEY,
  file_name TEXT NOT NULL,
  group_name TEXT NOT NULL,
  doc_type TEXT NOT NULL,
  uploaded_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chunks (
  id UUID PRIMARY KEY,
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index INT NOT NULL,
  chunk_text TEXT NOT NULL,
  embedding VECTOR(384) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  UNIQUE(document_id, chunk_index)
);

-- Helpful filters
CREATE INDEX IF NOT EXISTS idx_documents_group_name ON documents(group_name);
CREATE INDEX IF NOT EXISTS idx_documents_doc_type ON documents(doc_type);

-- Vector index (IVFFLAT) for cosine distance. Requires ANALYZE for best results.
-- Note: ivfflat index creation can be slower; for MVP it's fine.
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_ivfflat
  ON chunks USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);

-- Optional: quick join support
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
