-- Medical Knowledge Graph - PostgreSQL Initialization Script
-- This script is run automatically on first container start

-- Create extension for UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm"; -- For text search

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    query_count INTEGER DEFAULT 0,
    job_count INTEGER DEFAULT 0
);

-- Create index on email for login lookups
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- Sessions table (query history)
CREATE TABLE IF NOT EXISTS sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    query TEXT NOT NULL,
    response JSONB,
    citations JSONB DEFAULT '[]'::jsonb,
    entities_count INTEGER DEFAULT 0,
    relationships_count INTEGER DEFAULT 0,
    duration_ms FLOAT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create index on user_id for session retrieval
CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_created_at ON sessions(created_at DESC);

-- Ingestion jobs table
CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    status VARCHAR(50) DEFAULT 'pending',
    query TEXT, -- PubMed search query if used
    pmids TEXT[], -- List of PMIDs to process
    total_count INTEGER DEFAULT 0,
    completed_count INTEGER DEFAULT 0,
    failed_count INTEGER DEFAULT 0,
    skipped_count INTEGER DEFAULT 0,
    entities_created INTEGER DEFAULT 0,
    relationships_created INTEGER DEFAULT 0,
    error_log JSONB DEFAULT '[]'::jsonb,
    callback_url TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE
);

-- Create indexes for job queries
CREATE INDEX IF NOT EXISTS idx_jobs_status ON ingestion_jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_user_id ON ingestion_jobs(user_id);
CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON ingestion_jobs(created_at DESC);

-- Papers metadata table (for fast lookups)
CREATE TABLE IF NOT EXISTS papers (
    pmid VARCHAR(20) PRIMARY KEY,
    title TEXT NOT NULL,
    abstract TEXT,
    abstract_hash VARCHAR(64) UNIQUE NOT NULL,
    authors TEXT[],
    journal VARCHAR(500),
    publication_date DATE,
    doi VARCHAR(255),
    mesh_terms TEXT[],
    keywords TEXT[],
    entity_count INTEGER DEFAULT 0,
    relationship_count INTEGER DEFAULT 0,
    processed BOOLEAN DEFAULT FALSE,
    ingested_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create index on abstract hash for idempotency checks
CREATE INDEX IF NOT EXISTS idx_papers_abstract_hash ON papers(abstract_hash);
CREATE INDEX IF NOT EXISTS idx_papers_processed ON papers(processed);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Trigger for users table
DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert default admin user (password: 'admin' - change in production!)
INSERT INTO users (email, name, password_hash)
VALUES (
    'admin@medgraph.local',
    'Admin User',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.P8vOoYQTbE2Gmu'
)
ON CONFLICT (email) DO NOTHING;
