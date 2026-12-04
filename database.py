"""
=============================================================================
Voting Management System - Persistent SQLite Database Layer (database.py)
=============================================================================
Handles:
1. Persistent SQLite connection management via DATABASE_PATH.
2. Production Render persistent disk (/var/data/voting.db) and local development.
3. WAL journal mode and busy timeout for concurrent multi-device access.
4. Idempotent initialization that never overwrites existing candidate or voter data.
5. Cryptographic SHA-256 receipt generation for cast ballots.
=============================================================================
"""

import os
import sqlite3
import hashlib
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'schema.sql')


def get_db_path():
    """
    Resolves the SQLite database path:
    - Production (Render): Reads DATABASE_PATH (e.g. /var/data/voting.db)
    - Local Development: Defaults to voting_system.db in project folder
    Automatically creates parent directory if needed.
    """
    path = os.environ.get('DATABASE_PATH')
    if not path:
        path = os.path.join(os.path.dirname(__file__), 'voting_system.db')
    
    dir_name = os.path.dirname(path)
    if dir_name:
        try:
            os.makedirs(dir_name, exist_ok=True)
        except Exception:
            pass
    return path


DB_PATH = get_db_path()


def get_db():
    """
    Get SQLite database connection with row factory, foreign key enforcement,
    and WAL journal mode for multi-device concurrent access.
    """
    current_path = get_db_path()
    conn = sqlite3.connect(current_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
    except Exception:
        pass
    return conn


def init_db():
    """
    Initialize database schema safely.
    Uses CREATE TABLE IF NOT EXISTS - never deletes or alters existing data.
    """
    with get_db() as conn:
        with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
            conn.executescript(f.read())
        conn.commit()


def generate_receipt_token(voter_id, election_id, candidate_id, timestamp_str):
    """Generate a verifiable SHA-256 digital receipt for voter verification."""
    data = f"{voter_id}:{election_id}:{candidate_id}:{timestamp_str}:voting_system_salt_2026"
    return "RCT-" + hashlib.sha256(data.encode('utf-8')).hexdigest()[:16].upper()


def seed_sample_data():
    """
    Safely seeds initial default data ONLY if the database is brand new and completely empty.
    If ANY users or candidates exist, it terminates immediately to preserve existing records.
    """
    with get_db() as conn:
        cursor = conn.cursor()

        # Check if users already exist
        try:
            cursor.execute("SELECT COUNT(*) FROM users")
            if cursor.fetchone()[0] > 0:
                return  # Preserves all existing registered users and candidates
        except Exception:
            pass

        # Check if candidates already exist
        try:
            cursor.execute("SELECT COUNT(*) FROM candidates")
            if cursor.fetchone()[0] > 0:
                return  # Existing candidate records must remain permanent and unchanged
        except Exception:
            pass

        print("Seeding initial starter dataset for newly initialized database...")

        # 1. Default Administrator Account
        admin_pass = generate_password_hash("admin123")
        cursor.execute("""
            INSERT INTO users (username, email, voter_id, full_name, password_hash, role)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("admin", "admin@voting.system", "VOT-ADM-001", "System Administrator", admin_pass, "admin"))

        # 2. Starter Voters
        voter_pass = generate_password_hash("voter123")
        voters_data = [
            ("sarah_connor", "sarah@example.com", "VOT-2026-101", "Sarah Connor", voter_pass, "voter"),
            ("john_doe", "john.doe@example.com", "VOT-2026-102", "Johnathan Doe", voter_pass, "voter"),
            ("emily_blunt", "emily.b@example.com", "VOT-2026-103", "Emily Blunt", voter_pass, "voter"),
            ("michael_chen", "mchen@example.com", "VOT-2026-104", "Michael Chen", voter_pass, "voter"),
            ("priya_sharma", "priya@example.com", "VOT-2026-105", "Priya Sharma", voter_pass, "voter"),
            ("alex_rivera", "alex.r@example.com", "VOT-2026-106", "Alex Rivera", voter_pass, "voter"),
            ("david_kim", "dkim@example.com", "VOT-2026-107", "David Kim", voter_pass, "voter"),
            ("fatima_zahra", "fzahra@example.com", "VOT-2026-108", "Fatima Zahra", voter_pass, "voter"),
        ]
        cursor.executemany("""
            INSERT INTO users (username, email, voter_id, full_name, password_hash, role)
            VALUES (?, ?, ?, ?, ?, ?)
        """, voters_data)

        # 3. Sample Elections
        now = datetime.now()
        one_week_ago = (now - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        next_week = (now + timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        two_weeks_ahead = (now + timedelta(days=14)).strftime('%Y-%m-%d %H:%M:%S')
        yesterday = (now - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')

        elections_data = [
            (
                "2026 University Student Body Presidential Election",
                "Annual election for the University Student Government Association President. Cast your ballot to shape campus policies, sustainability projects, and student welfare.",
                "Campus Election",
                one_week_ago,
                next_week,
                "active"
            ),
            (
                "Metropolitan Civic Innovation & Tech Board Council",
                "Electing community council representatives to champion smart city infrastructure, public digital accessibility, and green transport.",
                "Civic Governance",
                one_week_ago,
                two_weeks_ahead,
                "active"
            ),
            (
                "National Clean Energy Initiative & Sustainability Referendum",
                "Community ballot on authorizing a 10-year transition fund dedicated to municipal solar and clean battery storage.",
                "Policy Referendum",
                (now - timedelta(days=14)).strftime('%Y-%m-%d %H:%M:%S'),
                yesterday,
                "closed"
            )
        ]

        for el in elections_data:
            cursor.execute("""
                INSERT INTO elections (title, description, category, start_date, end_date, status)
                VALUES (?, ?, ?, ?, ?, ?)
            """, el)

        # 4. Candidates for Election 1 (Tisha Samanta C001 & Satabdi Maikaup C002)
        candidates_el1 = [
            ("C001", 1, "Tisha Samanta", "Progressive Student Alliance", "President", 
             "Championing campus sustainability, expanded digital academic resources, affordable dining options, and transparent student representation.",
             "#2563eb", "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?w=150&auto=format&fit=crop&q=80"),
            ("C002", 1, "Satabdi Maikaup", "United Youth Coalition", "President",
             "Advancing innovative campus infrastructure, student career mentorship, modern tech lab access, and comprehensive health support.",
             "#10b981", "https://images.unsplash.com/photo-1580489944761-15a19d654956?w=150&auto=format&fit=crop&q=80"),
        ]
        cursor.executemany("""
            INSERT INTO candidates (candidate_id, election_id, name, party, position, manifesto, color_accent, avatar_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, candidates_el1)

        # Candidates for Election 2
        candidates_el2 = [
            ("CND-2026-201", 2, "Marcus Vance", "Civic Digital Forward", "Council Lead",
             "Deploying free municipal fiber internet to underserved neighborhoods and establishing open-data civic dashboards.",
             "#0284c7", "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80"),
            ("CND-2026-202", 2, "Elena Rostova", "Urban Mobility & Green Transit", "Council Lead",
             "Expanding electric micro-transit routes, building protected bike highway networks, and pedestrian-first city center zones.",
             "#16a34a", "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80"),
        ]
        cursor.executemany("""
            INSERT INTO candidates (candidate_id, election_id, name, party, position, manifesto, color_accent, avatar_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, candidates_el2)

        # Candidates for Election 3
        candidates_el3 = [
            ("CND-2026-301", 3, "YES - Support 10-Yr Transition Fund", "Clean Energy Coalition", "Referendum Option",
             "Authorizes municipal allocation towards solar energy grants, battery storage facilities, and public school electrification.",
             "#059669", "https://images.unsplash.com/photo-1497435334941-8c899ee9e8e9?w=150&auto=format&fit=crop&q=80"),
            ("CND-2026-302", 3, "NO - Oppose Transition Fund", "Fiscal Responsibility Committee", "Referendum Option",
             "Proposes maintaining existing municipal utility reserves without additional long-term bond issuances.",
             "#dc2626", "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=150&auto=format&fit=crop&q=80")
        ]
        cursor.executemany("""
            INSERT INTO candidates (candidate_id, election_id, name, party, position, manifesto, color_accent, avatar_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, candidates_el3)

        # 5. Initial Votes for Election 1
        cursor.execute("SELECT id FROM users WHERE role = 'voter' ORDER BY id ASC")
        voter_records = cursor.fetchall()
        if voter_records and len(voter_records) >= 6:
            initial_votes_e1 = [
                (1, voter_records[0]['id'], 1),
                (1, voter_records[1]['id'], 1),
                (1, voter_records[2]['id'], 2),
                (1, voter_records[3]['id'], 2),
                (1, voter_records[4]['id'], 1),
                (1, voter_records[5]['id'], 2),
            ]
            for el_id, u_id, c_id in initial_votes_e1:
                cast_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                token = generate_receipt_token(u_id, el_id, c_id, cast_time)
                cursor.execute("""
                    INSERT INTO votes (election_id, voter_id, candidate_id, receipt_hash, cast_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (el_id, u_id, c_id, token, cast_time))

        conn.commit()
        print("Database initialized successfully.")


if __name__ == '__main__':
    init_db()
    seed_sample_data()
    print("Database check complete.")
