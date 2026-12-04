"""
=============================================================================
Voting Management System - Application Entry Point (app.py)
=============================================================================
Connects with main.py for full backward compatibility, test execution,
and modular imports. All core routes, database connections, and business logic
functions are defined in main.py.
=============================================================================
"""

import sys
from main import (
    app,
    get_db,
    close_db,
    log_audit,
    login_required,
    admin_required,
    add_no_cache_headers,
    inject_global_data,
    register_voter,
    authenticate_user,
    login_user_session,
    logout_user_session,
    get_all_candidates,
    get_candidate_by_id,
    check_duplicate_candidate,
    add_candidate,
    update_candidate,
    delete_candidate,
    has_voter_voted,
    cast_vote,
    calculate_election_results,
    main
)

# Export all symbols
__all__ = [
    'app',
    'get_db',
    'close_db',
    'log_audit',
    'login_required',
    'admin_required',
    'add_no_cache_headers',
    'inject_global_data',
    'register_voter',
    'authenticate_user',
    'login_user_session',
    'logout_user_session',
    'get_all_candidates',
    'get_candidate_by_id',
    'check_duplicate_candidate',
    'add_candidate',
    'update_candidate',
    'delete_candidate',
    'has_voter_voted',
    'cast_vote',
    'calculate_election_results',
    'main'
]

if __name__ == '__main__':
    main()
