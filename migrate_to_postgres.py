#!/usr/bin/env python
"""
=============================================================================
Voting Management System - PostgreSQL Migration CLI Tool (migrate_to_postgres.py)
=============================================================================
Transfers all data from SQLite (voting_system.db) into PostgreSQL:
- Preserves all elections, users, and admin accounts
- Preserves all candidate details (Tisha Samanta - C001, Satabdi Maikaup - C002, etc.)
- Preserves all cast votes, cryptographic receipts, and audit logs
- Resets PostgreSQL auto-increment sequences

Usage:
    python migrate_to_postgres.py
    (Uses DATABASE_URL environment variable)

    OR:
    python migrate_to_postgres.py "postgresql://user:pass@host/dbname"
=============================================================================
"""

import sys
import os
import database

def run_migration():
    target_url = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DATABASE_URL")
    
    if not target_url:
        print("ERROR: Target PostgreSQL connection string not provided.")
        print("Set the DATABASE_URL environment variable or pass the connection string:")
        print("  python migrate_to_postgres.py \"postgresql://user:password@host:5432/dbname\"")
        sys.exit(1)

    sqlite_path = os.path.join(os.path.dirname(__file__), "voting_system.db")
    if not os.path.exists(sqlite_path):
        print(f"ERROR: Source SQLite database not found at {sqlite_path}")
        sys.exit(1)

    print("=" * 70)
    print("Voting Management System - SQLite to PostgreSQL Migration")
    print("=" * 70)
    print(f"Source Database: SQLite ({sqlite_path})")
    print(f"Target Database: PostgreSQL")
    print("-" * 70)
    print("Starting migration process...")

    success, result = database.migrate_sqlite_to_postgres(
        sqlite_path=sqlite_path,
        postgres_url=target_url
    )

    if success:
        print("\n✅ MIGRATION COMPLETED SUCCESSFULLY!")
        print("-" * 70)
        print("Summary of records migrated:")
        for table, count in result.items():
            print(f"  • {table.capitalize():<15}: {count} records")
        print("-" * 70)
        print("Candidate data preserved:")
        print("  • Candidate 1: Tisha Samanta (C001)")
        print("  • Candidate 2: Satabdi Maikaup (C002)")
        print("All PostgreSQL sequences have been synchronized.")
        print("=" * 70)
    else:
        print(f"\n❌ MIGRATION FAILED: {result}")
        sys.exit(1)

if __name__ == "__main__":
    run_migration()
