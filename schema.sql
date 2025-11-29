-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Table 1: File Metadata
CREATE TABLE IF NOT EXISTS file_metadata (
    id SERIAL PRIMARY KEY,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    user_id BIGINT,
    processed BOOLEAN DEFAULT FALSE
);

-- Table 2: Structured Data Records
-- Stores rows from CSV/Excel files as JSONB for flexibility
CREATE TABLE IF NOT EXISTS structured_records (
    id SERIAL PRIMARY KEY,
    file_id INTEGER REFERENCES file_metadata(id) ON DELETE CASCADE,
    row_index INTEGER,
    data JSONB
);

-- Table 3: Document Embeddings
-- Stores vector embeddings for unstructured text
CREATE TABLE IF NOT EXISTS document_embeddings (
    id SERIAL PRIMARY KEY,
    file_id INTEGER REFERENCES file_metadata(id) ON DELETE CASCADE,
    content_chunk TEXT,
    embedding vector(1536) -- Matches OpenAI text-embedding-3-small dimension
);

-- Index for faster vector similarity search
CREATE INDEX IF NOT EXISTS embedding_idx ON document_embeddings USING hnsw (embedding vector_cosine_ops);

-- Table 4: File Schemas
-- Stores column definitions for structured files
CREATE TABLE IF NOT EXISTS file_schemas (
    id SERIAL PRIMARY KEY,
    file_id INTEGER REFERENCES file_metadata(id) ON DELETE CASCADE,
    column_name TEXT,
    data_type TEXT
);

-- Indexes for structured data performance
CREATE INDEX IF NOT EXISTS idx_structured_file_id ON structured_records(file_id);
CREATE INDEX IF NOT EXISTS idx_structured_data_gin ON structured_records USING GIN (data);
