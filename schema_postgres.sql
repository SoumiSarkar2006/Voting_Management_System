-- =============================================================================
-- PostgreSQL Schema for Voting Management System
-- Compatible with Render PostgreSQL & cloud production hosting
-- =============================================================================

-- 1. Dedicated Admin Table
CREATE TABLE IF NOT EXISTS admin (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'admin',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Dedicated Voters Table
CREATE TABLE IF NOT EXISTS voters (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    voter_id VARCHAR(50) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Core Users Table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    voter_id VARCHAR(50) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'voter',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Elections Table
CREATE TABLE IF NOT EXISTS elections (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100) DEFAULT 'General Election',
    start_date VARCHAR(50) NOT NULL,
    end_date VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Candidates Table
CREATE TABLE IF NOT EXISTS candidates (
    id SERIAL PRIMARY KEY,
    candidate_id VARCHAR(50) UNIQUE,
    election_id INTEGER NOT NULL REFERENCES elections(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    party VARCHAR(150) NOT NULL,
    position VARCHAR(100) DEFAULT 'Candidate',
    manifesto TEXT,
    color_accent VARCHAR(30) DEFAULT '#2563eb',
    avatar_url TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Votes Table (Server-side duplicate vote prevention)
CREATE TABLE IF NOT EXISTS votes (
    id SERIAL PRIMARY KEY,
    election_id INTEGER NOT NULL REFERENCES elections(id) ON DELETE CASCADE,
    voter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    receipt_hash VARCHAR(64) UNIQUE NOT NULL,
    cast_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_pg_election_voter UNIQUE (election_id, voter_id)
);

-- 7. Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    action VARCHAR(100) NOT NULL,
    details TEXT,
    ip_address VARCHAR(50),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indices for rapid querying and uniqueness
CREATE INDEX IF NOT EXISTS idx_pg_votes_election ON votes(election_id);
CREATE INDEX IF NOT EXISTS idx_pg_candidates_election ON candidates(election_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_pg_candidates_candidate_id ON candidates(candidate_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_pg_candidates_election_name ON candidates(election_id, name);
CREATE INDEX IF NOT EXISTS idx_pg_elections_status ON elections(status);
CREATE INDEX IF NOT EXISTS idx_pg_voters_voter_id ON voters(voter_id);
CREATE INDEX IF NOT EXISTS idx_pg_admin_username ON admin(username);

-- User Synchronization Trigger Function
CREATE OR REPLACE FUNCTION sync_users_to_admin_voters() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.role = 'admin' THEN
        INSERT INTO admin (id, username, email, full_name, password_hash, role, is_active, created_at)
        VALUES (NEW.id, NEW.username, NEW.email, NEW.full_name, NEW.password_hash, 'admin', NEW.is_active, NEW.created_at)
        ON CONFLICT (id) DO UPDATE SET
            username = EXCLUDED.username,
            email = EXCLUDED.email,
            full_name = EXCLUDED.full_name,
            password_hash = EXCLUDED.password_hash,
            is_active = EXCLUDED.is_active;
    ELSIF NEW.role = 'voter' THEN
        INSERT INTO voters (id, username, email, voter_id, full_name, password_hash, is_active, created_at)
        VALUES (NEW.id, NEW.username, NEW.email, NEW.voter_id, NEW.full_name, NEW.password_hash, NEW.is_active, NEW.created_at)
        ON CONFLICT (id) DO UPDATE SET
            username = EXCLUDED.username,
            email = EXCLUDED.email,
            voter_id = EXCLUDED.voter_id,
            full_name = EXCLUDED.full_name,
            password_hash = EXCLUDED.password_hash,
            is_active = EXCLUDED.is_active;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_users_insert_update ON users;
CREATE TRIGGER trg_sync_users_insert_update
AFTER INSERT OR UPDATE ON users
FOR EACH ROW EXECUTE FUNCTION sync_users_to_admin_voters();
