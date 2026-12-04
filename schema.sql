-- Voting Management System Database Schema
PRAGMA foreign_keys = ON;

-- 1. Dedicated Admin Table
CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'admin',
    is_active INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 2. Dedicated Voters Table
CREATE TABLE IF NOT EXISTS voters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    voter_id TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_active INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 3. Core Users Table (Maintained for unified authentication & backward compatibility)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    voter_id TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'voter', -- 'admin' or 'voter'
    is_active INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 4. Elections Table
CREATE TABLE IF NOT EXISTS elections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    category TEXT DEFAULT 'General Election',
    start_date DATETIME NOT NULL,
    end_date DATETIME NOT NULL,
    status TEXT NOT NULL DEFAULT 'active', -- 'upcoming', 'active', 'closed'
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 5. Candidates Table
CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id TEXT UNIQUE,
    election_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    party TEXT NOT NULL,
    position TEXT DEFAULT 'Candidate',
    manifesto TEXT,
    color_accent TEXT DEFAULT '#2563eb',
    avatar_url TEXT DEFAULT '',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (election_id) REFERENCES elections(id) ON DELETE CASCADE
);

-- 6. Votes Table
CREATE TABLE IF NOT EXISTS votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    election_id INTEGER NOT NULL,
    voter_id INTEGER NOT NULL,
    candidate_id INTEGER NOT NULL,
    receipt_hash TEXT UNIQUE NOT NULL,
    cast_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (election_id) REFERENCES elections(id) ON DELETE CASCADE,
    FOREIGN KEY (voter_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE,
    UNIQUE(election_id, voter_id) -- Ensures strictly one vote per voter per election
);

-- 7. Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action TEXT NOT NULL,
    details TEXT,
    ip_address TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Indices for rapid querying and uniqueness
CREATE INDEX IF NOT EXISTS idx_votes_election ON votes(election_id);
CREATE INDEX IF NOT EXISTS idx_candidates_election ON candidates(election_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_candidates_candidate_id ON candidates(candidate_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_candidates_election_name ON candidates(election_id, name);
CREATE INDEX IF NOT EXISTS idx_elections_status ON elections(status);
CREATE INDEX IF NOT EXISTS idx_voters_voter_id ON voters(voter_id);
CREATE INDEX IF NOT EXISTS idx_admin_username ON admin(username);

-- Triggers for multi-table synchronization:
CREATE TRIGGER IF NOT EXISTS trg_sync_users_to_admin AFTER INSERT ON users
WHEN NEW.role = 'admin'
BEGIN
    INSERT OR REPLACE INTO admin (id, username, email, full_name, password_hash, role, is_active, created_at)
    VALUES (NEW.id, NEW.username, NEW.email, NEW.full_name, NEW.password_hash, 'admin', NEW.is_active, NEW.created_at);
END;

CREATE TRIGGER IF NOT EXISTS trg_sync_users_to_voters AFTER INSERT ON users
WHEN NEW.role = 'voter'
BEGIN
    INSERT OR REPLACE INTO voters (id, username, email, voter_id, full_name, password_hash, is_active, created_at)
    VALUES (NEW.id, NEW.username, NEW.email, NEW.voter_id, NEW.full_name, NEW.password_hash, NEW.is_active, NEW.created_at);
END;

CREATE TRIGGER IF NOT EXISTS trg_sync_voters_update AFTER UPDATE OF is_active ON users
BEGIN
    UPDATE voters SET is_active = NEW.is_active, full_name = NEW.full_name, email = NEW.email, password_hash = NEW.password_hash WHERE id = NEW.id;
    UPDATE admin SET is_active = NEW.is_active, full_name = NEW.full_name, email = NEW.email, password_hash = NEW.password_hash WHERE id = NEW.id;
END;
