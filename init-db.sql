-- Initialize CocoIndex database with pgvector extension
-- This script runs automatically when the PostgreSQL container starts

-- Create the vector extension (required for CocoIndex)
CREATE EXTENSION IF NOT EXISTS vector;

-- Verify the extension was created
SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';