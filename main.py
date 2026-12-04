"""
=============================================================================
Voting Management System - Main Python Program (main.py)
=============================================================================
A modern, secure, and professional online voting system built with Python Flask 
and SQLite database.

Core Capabilities:
- Connects SQLite database with 4 core tables: Admin, Voters, Candidates, Votes.
- Uses separate HTML templates and CSS styling (modern blue and white theme).
- Dedicated Python functions for:
    1. Voter Registration (with duplicate prevention and secure password hashing)
    2. User and Administrator Authentication & Secure Logout
    3. Candidate Management (Add, Edit, Delete, Duplicate ID/Name prevention)
    4. Secure Ballot Casting (One-vote guarantee & SHA-256 digital receipts)
    5. Automatic Vote Counting and Result Calculation (Tie detection & charts)
- Connects all web pages with clean Python Flask routes.
=============================================================================
"""

import os
import io
import csv
import random
from functools import wraps
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    session, jsonify, g, Response, make_response, has_request_context
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import database

# ---------------------------------------------------------------------------
# Flask Application Initialization
# ---------------------------------------------------------------------------
import secrets

def _resolve_secret_key():
    """Resolves SECRET_KEY from environment or a local gitignored secret file."""
    env_key = os.environ.get('SECRET_KEY')
    if env_key:
        return env_key
    secret_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.secret_key')
    try:
        if os.path.exists(secret_file):
            with open(secret_file, 'r', encoding='utf-8') as f:
                stored = f.read().strip()
                if stored:
                    return stored
        generated = secrets.token_hex(32)
        with open(secret_file, 'w', encoding='utf-8') as f:
            f.write(generated)
        return generated
    except OSError:
        return secrets.token_hex(32)


app = Flask(
    __name__,
    template_folder='templates',
    static_folder='static'
)
app.config['SECRET_KEY'] = _resolve_secret_key()
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
if os.environ.get('RENDER') or os.environ.get('FLASK_ENV') == 'production':
    app.config['SESSION_COOKIE_SECURE'] = True

# Automatically verify database schema and initial data on WSGI startup (e.g. Gunicorn / Render)
with app.app_context():
    try:
        database.init_db()
        database.seed_sample_data()
    except Exception as _startup_err:
        app.logger.warning(f"Startup DB verification notice: {_startup_err}")


# ---------------------------------------------------------------------------
# CSRF Security & Protection
# ---------------------------------------------------------------------------
def generate_csrf_token():
    """Generates and persists a cryptographically secure CSRF token in the session."""
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


@app.before_request
def validate_csrf():
    """Validates CSRF token on modifying HTTP methods unless testing is active."""
    if request.method in ('POST', 'PUT', 'DELETE', 'PATCH'):
        if not app.config.get('TESTING') and app.config.get('WTF_CSRF_ENABLED', True):
            # Allow migration endpoint when migration flag is enabled
            if request.path.startswith('/admin/system/'):
                return
            submitted_token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken')
            expected_token = session.get('_csrf_token')
            if not submitted_token or submitted_token != expected_token:
                flash("Security validation error: Missing or expired session token. Please try again.", "danger")
                return redirect(request.referrer or url_for('index'))


# ===========================================================================
# 1. DATABASE CONNECTION MANAGEMENT
# ===========================================================================
def get_db():
    """
    Connects to the SQLite database and ensures foreign key enforcement.
    Returns the thread-local sqlite3 connection object with sqlite3.Row factory.
    """
    if 'db' not in g:
        g.db = database.get_db()
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    """Closes the SQLite database connection after each request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def log_audit(action, details=""):
    """
    Records security and operational events into the SQLite audit_logs table.
    Gracefully handles both active HTTP request contexts and script executions.
    """
    try:
        db = get_db()
        user_id = session.get('user_id') if has_request_context() else None
        ip_addr = request.remote_addr if has_request_context() and request.remote_addr else "127.0.0.1"
        db.execute(
            "INSERT INTO audit_logs (user_id, action, details, ip_address) VALUES (?, ?, ?, ?)",
            (user_id, action, details, ip_addr)
        )
        db.commit()
    except Exception as e:
        app.logger.error(f"Audit log failure: {e}")


# ===========================================================================
# 2. AUTHENTICATION & ACCESS CONTROL DECORATORS
# ===========================================================================
def login_required(f):
    """Enforces authentication for voter and user-protected routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Enforces administrator role authorization for control center routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please sign in as administrator.", "warning")
            return redirect(url_for('admin_login', next=request.url))
        if session.get('role') != 'admin':
            flash("Administrator privileges required to view that page.", "danger")
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


def add_no_cache_headers(response):
    """Adds HTTP headers to prevent browser caching of authenticated pages."""
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


# ===========================================================================
# 3. CONTEXT PROCESSOR (Injects user & current year to all templates)
# ===========================================================================
@app.context_processor
def inject_global_data():
    """Injects user authentication state, session data, and CSRF token to HTML templates."""
    return {
        'now': datetime.now(),
        'is_logged_in': 'user_id' in session,
        'csrf_token': generate_csrf_token,
        'current_user': {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'full_name': session.get('full_name'),
            'role': session.get('role'),
            'voter_id': session.get('voter_id')
        } if 'user_id' in session else None
    }


# ===========================================================================
# 4. PYTHON BUSINESS LOGIC FUNCTIONS
# ===========================================================================

# ---------------------------------------------------------------------------
# 4.1 REGISTRATION FUNCTION
# ---------------------------------------------------------------------------
def register_voter(full_name, voter_id, email, username, password, confirm_password):
    """
    Python function for voter registration:
    - Validates required registration fields
    - Auto-generates Voter ID and username if blank
    - Enforces matching password confirmation and length >= 6
    - Verifies duplicate voter_id, email, or username against SQLite database
    - Hashes password using werkzeug security
    - Inserts new voter into database (automatically syncs to voters table via trigger)
    - Logs audit trail

    Returns:
        (success: bool, message: str, voter_dict: dict or None)
    """
    full_name = (full_name or '').strip()
    voter_id = (voter_id or '').strip().upper()
    email = (email or '').strip().lower()
    username = (username or '').strip().lower()

    # Auto-generate Voter ID if left empty
    if not voter_id:
        voter_id = f"VOT-2026-{random.randint(10000, 99999)}"

    # Default username to voter_id if omitted
    if not username:
        username = voter_id.lower()

    if not full_name or not voter_id or not email or not password:
        return False, "Please fill in all required fields (Full Name, Voter ID, Email, Password).", None

    if password != confirm_password:
        return False, "Passwords do not match.", None

    if len(password) < 6:
        return False, "Password must be at least 6 characters long.", None

    db = get_db()

    # Check for existing records in SQLite database
    existing = db.execute(
        "SELECT username, email, voter_id FROM users WHERE voter_id = ? OR email = ? OR username = ?",
        (voter_id, email, username)
    ).fetchone()

    if existing:
        if existing['voter_id'] == voter_id:
            return False, f"Voter ID '{voter_id}' is already registered in the system.", None
        elif existing['email'] == email:
            return False, f"Email '{email}' is already registered. Please sign in.", None
        elif existing['username'] == username:
            return False, "Username is already taken. Please choose another.", None

    password_hash = generate_password_hash(password)

    db.execute(
        """INSERT INTO users (username, email, voter_id, full_name, password_hash, role)
           VALUES (?, ?, ?, ?, ?, 'voter')""",
        (username, email, voter_id, full_name, password_hash)
    )
    db.commit()

    log_audit("VOTER_REGISTRATION", f"Registered voter: {full_name} with Voter ID: {voter_id}")

    voter_data = {
        'full_name': full_name,
        'voter_id': voter_id,
        'username': username,
        'email': email
    }
    return True, f"Registration successful! Welcome {full_name}. Your Voter ID is {voter_id}. You can now sign in.", voter_data


# ---------------------------------------------------------------------------
# 4.2 LOGIN & AUTHENTICATION FUNCTIONS
# ---------------------------------------------------------------------------
def authenticate_user(login_id, password, required_role=None):
    """
    Python function for user authentication:
    - Finds user by username, email, or voter_id in SQLite database
    - Verifies password against stored password_hash
    - Checks active account status
    - Validates required role when specified (e.g. 'admin')

    Returns:
        (success: bool, message: str, user_row or None)
    """
    login_id = (login_id or '').strip()
    if not login_id or not password:
        err = "Administrator username and password are required." if required_role == 'admin' else "Please enter your login credential and password."
        return False, err, None

    db = get_db()
    user = db.execute(
        "SELECT * FROM users WHERE username = ? OR email = ? OR voter_id = ?",
        (login_id.lower(), login_id.lower(), login_id.upper())
    ).fetchone()

    if not user or not check_password_hash(user['password_hash'], password):
        if required_role == 'admin':
            log_audit("ADMIN_LOGIN_FAILED", f"Failed admin login attempt for '{login_id}'")
            return False, "Invalid administrator credentials. Please check your username and password.", None
        return False, "Invalid credentials. Please verify your username/Voter ID and password.", None

    if required_role and user['role'] != required_role:
        log_audit("UNAUTHORIZED_ADMIN_ATTEMPT", f"Voter {login_id} attempted access to Admin Portal")
        return False, "Access Denied: Your account does not have administrative privileges.", None

    if not user['is_active']:
        err = "This administrative account has been deactivated." if required_role == 'admin' else "This account has been deactivated. Please contact an administrator."
        return False, err, None

    return True, f"Welcome back, {user['full_name']}!", user


def login_user_session(user):
    """
    Python function to initialize a secure user session:
    - Regenerates session to prevent session fixation attacks
    - Populates user identity and role keys
    - Records audit log
    """
    session.clear()
    session['user_id'] = user['id']
    session['username'] = user['username']
    session['full_name'] = user['full_name']
    session['role'] = user['role']
    session['voter_id'] = user['voter_id']

    audit_action = "ADMIN_LOGIN_SUCCESS" if user['role'] == 'admin' else "USER_LOGIN"
    log_audit(audit_action, f"User {user['username']} logged in successfully as {user['role']}")


def logout_user_session(is_admin=False):
    """
    Python function for secure session termination:
    - Records audit trail entry (ADMIN_LOGOUT or VOTER_LOGOUT)
    - Clears all session keys from memory
    """
    username = session.get('username')
    full_name = session.get('full_name', username)
    voter_id = session.get('voter_id')

    if username:
        if is_admin or session.get('role') == 'admin':
            log_audit("ADMIN_LOGOUT", f"Administrator {username} ({full_name}) terminated session")
        else:
            log_audit("VOTER_LOGOUT", f"Voter {username} (Voter ID: {voter_id}) signed out securely")

    session.clear()


# ---------------------------------------------------------------------------
# 4.3 CANDIDATE MANAGEMENT FUNCTIONS
# ---------------------------------------------------------------------------
def get_all_candidates(election_id=None):
    """
    Python function to retrieve candidates with live vote tallies:
    - Ordered by candidate_id ASC, id ASC to guarantee C001 (Tisha Samanta)
      and C002 (Satabdi Maikaup) ordering.
    """
    db = get_db()
    query = """
        SELECT c.*, e.title as election_title,
               (SELECT COUNT(*) FROM votes v WHERE v.candidate_id = c.id) as vote_count
        FROM candidates c
        JOIN elections e ON c.election_id = e.id
    """
    params = []
    if election_id:
        query += " WHERE c.election_id = ?"
        params.append(election_id)
    query += " ORDER BY c.election_id ASC, c.candidate_id ASC, vote_count DESC"

    return db.execute(query, params).fetchall()


def get_candidate_by_id(candidate_id):
    """Python function to fetch a single candidate record by primary key."""
    db = get_db()
    return db.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()


def check_duplicate_candidate(candidate_code, election_id, name, exclude_id=None):
    """
    Python function to prevent duplicate candidate registration:
    1. Checks if Candidate ID exists across the entire system.
    2. Checks if Candidate Name exists within the same election.

    Returns:
        (is_duplicate: bool, error_message: str)
    """
    db = get_db()
    candidate_code = (candidate_code or '').strip().upper()
    name = (name or '').strip()

    # 1. System-wide Candidate ID uniqueness check
    id_query = "SELECT id, name FROM candidates WHERE UPPER(candidate_id) = UPPER(?)"
    id_params = [candidate_code]
    if exclude_id:
        id_query += " AND id != ?"
        id_params.append(exclude_id)

    existing_id = db.execute(id_query, id_params).fetchone()
    if existing_id:
        return True, f"Duplicate Candidate ID: '{candidate_code}' is already registered for candidate '{existing_id['name']}'. Duplicate candidate IDs are not allowed."

    # 2. Election-level candidate name uniqueness check
    name_query = "SELECT id FROM candidates WHERE election_id = ? AND LOWER(name) = LOWER(?)"
    name_params = [election_id, name]
    if exclude_id:
        name_query += " AND id != ?"
        name_params.append(exclude_id)

    existing_name = db.execute(name_query, name_params).fetchone()
    if existing_name:
        return True, f"Duplicate Candidate Registration: A candidate named '{name}' is already registered in this election."

    return False, ""


def add_candidate(election_id, name, candidate_code, party, position='Candidate',
                  manifesto='', color_accent='#2563eb', avatar_url=''):
    """
    Python function to add a candidate into the SQLite database.
    Enforces duplicate ID and name checks.

    Returns:
        (success: bool, message: str, new_candidate_id: int or None)
    """
    election_id = int(election_id) if election_id else None
    name = (name or '').strip()
    candidate_code = (candidate_code or '').strip().upper()
    party = (party or '').strip()
    position = (position or 'Candidate').strip()

    if not candidate_code:
        candidate_code = f"CND-2026-{random.randint(100, 999)}"

    if not election_id or not name or not party:
        return False, "Election, Candidate Name, and Party affiliation are required.", None

    is_dup, err_msg = check_duplicate_candidate(candidate_code, election_id, name)
    if is_dup:
        return False, err_msg, None

    db = get_db()
    cursor = db.execute("""
        INSERT INTO candidates (candidate_id, election_id, name, party, position, manifesto, color_accent, avatar_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (candidate_code, election_id, name, party, position, manifesto, color_accent, avatar_url))
    db.commit()

    cand_id = cursor.lastrowid
    log_audit("ADD_CANDIDATE", f"Added candidate '{name}' ({candidate_code}) to election #{election_id}")
    return True, f"Candidate '{name}' (ID: {candidate_code}) successfully registered.", cand_id


def update_candidate(candidate_id, election_id, name, candidate_code, party,
                     position='Candidate', manifesto='', color_accent='#2563eb', avatar_url=''):
    """
    Python function to update candidate details with duplicate validation.

    Returns:
        (success: bool, message: str)
    """
    candidate_id = int(candidate_id)
    election_id = int(election_id) if election_id else None
    name = (name or '').strip()
    candidate_code = (candidate_code or '').strip().upper()
    party = (party or '').strip()
    position = (position or 'Candidate').strip()

    if not election_id or not name or not party:
        return False, "Election, Name, and Party are required."

    is_dup, err_msg = check_duplicate_candidate(candidate_code, election_id, name, exclude_id=candidate_id)
    if is_dup:
        return False, err_msg

    db = get_db()
    db.execute("""
        UPDATE candidates
        SET candidate_id = ?, election_id = ?, name = ?, party = ?, position = ?,
            manifesto = ?, color_accent = ?, avatar_url = ?
        WHERE id = ?
    """, (candidate_code, election_id, name, party, position, manifesto, color_accent, avatar_url, candidate_id))
    db.commit()

    log_audit("EDIT_CANDIDATE", f"Updated candidate '{name}' (ID: {candidate_code})")
    return True, f"Candidate '{name}' ({candidate_code}) updated successfully."


def delete_candidate(candidate_id):
    """
    Python function to delete candidate and associated votes from SQLite database.

    Returns:
        (success: bool, message: str)
    """
    db = get_db()
    candidate = db.execute("SELECT name, election_id FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
    if candidate:
        db.execute("DELETE FROM candidates WHERE id = ?", (candidate_id,))
        db.commit()
        log_audit("DELETE_CANDIDATE", f"Deleted candidate '{candidate['name']}' (ID: {candidate_id})")
        return True, f"Candidate '{candidate['name']}' deleted."
    return False, "Candidate not found."


# ---------------------------------------------------------------------------
# 4.4 VOTING FUNCTIONS
# ---------------------------------------------------------------------------
def has_voter_voted(voter_id, election_id):
    """
    Python function to check if a registered voter has already voted in an election.

    Returns:
        (has_voted: bool, vote_record or None)
    """
    db = get_db()
    vote_record = db.execute(
        "SELECT * FROM votes WHERE election_id = ? AND voter_id = ?",
        (election_id, voter_id)
    ).fetchone()
    return (vote_record is not None), vote_record


def cast_vote(voter_id, election_id, candidate_id):
    """
    Python function to securely cast and record a vote in the SQLite database:
    - Enforces election active status
    - Enforces one-vote-per-voter policy (prevents duplicate voting)
    - Validates candidate belongs to the specified election
    - Generates cryptographic SHA-256 digital receipt token
    - Records vote securely in votes table
    - Logs audit trail

    Returns:
        (success: bool, message: str, receipt_hash: str or None)
    """
    db = get_db()

    # 1. Check election active status
    election = db.execute("SELECT * FROM elections WHERE id = ?", (election_id,)).fetchone()
    if not election:
        return False, "Election not found.", None

    if election['status'] != 'active':
        return False, f"This election is currently {election['status']} and cannot accept ballots.", None

    # 2. Check if already voted
    voted, existing_vote = has_voter_voted(voter_id, election_id)
    if voted:
        return False, f"You have already voted in this election. Receipt: {existing_vote['receipt_hash']}", None

    # 3. Validate candidate belongs to this election
    valid_candidate = db.execute(
        "SELECT * FROM candidates WHERE id = ? AND election_id = ?",
        (candidate_id, election_id)
    ).fetchone()

    if not valid_candidate:
        return False, "Invalid candidate selected for this election.", None

    # 4. Generate cryptographic verification receipt
    cast_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    receipt = database.generate_receipt_token(voter_id, election_id, candidate_id, cast_time)

    try:
        db.execute("""
            INSERT INTO votes (election_id, voter_id, candidate_id, receipt_hash, cast_at)
            VALUES (?, ?, ?, ?, ?)
        """, (election_id, voter_id, candidate_id, receipt, cast_time))
        db.commit()

        voter_code = session.get('voter_id', f'USER-{voter_id}')
        log_audit("BALLOT_CAST", f"Voter {voter_code} cast vote in Election #{election_id} (Receipt: {receipt})")
        return True, "Vote confirmed! Your ballot has been permanently sealed in the ledger.", receipt
    except Exception as e:
        db.rollback()
        app.logger.error(f"Vote cast error: {e}")
        return False, "An error occurred or you have already submitted a vote for this election.", None


# ---------------------------------------------------------------------------
# 4.5 RESULT CALCULATION FUNCTION
# ---------------------------------------------------------------------------
def calculate_election_results(election_id):
    """
    Python function for vote counting and result calculation:
    - Counts votes automatically for each candidate
    - Sums total votes cast in the election
    - Computes vote percentages per candidate
    - Determines candidate(s) with the highest votes
    - Handles tie situations (is_tie flag and list of tied leaders)
    - Compiles Chart.js datasets (labels, vote counts, colors, parties)

    Returns:
        dict containing election details, candidate tallies, winner/tie outcome,
        turnout metrics, and chart series.
    """
    db = get_db()
    election = db.execute("SELECT * FROM elections WHERE id = ?", (election_id,)).fetchone()
    if not election:
        return None

    # Fetch candidates and their vote counts
    candidates = db.execute("""
        SELECT c.*, COUNT(v.id) as vote_count
        FROM candidates c
        LEFT JOIN votes v ON c.id = v.candidate_id AND v.election_id = c.election_id
        WHERE c.election_id = ?
        GROUP BY c.id
        ORDER BY vote_count DESC, c.name ASC
    """, (election_id,)).fetchall()

    total_votes = sum(c['vote_count'] for c in candidates)
    total_registered_voters = db.execute("SELECT COUNT(*) FROM users WHERE role = 'voter'").fetchone()[0]
    turnout_pct = round((total_votes / total_registered_voters * 100), 1) if total_registered_voters > 0 else 0

    max_votes = candidates[0]['vote_count'] if candidates else 0
    leaders = [c for c in candidates if c['vote_count'] == max_votes and max_votes > 0]
    is_tie = len(leaders) > 1

    labels = [c['name'] for c in candidates]
    parties = [c['party'] for c in candidates]
    votes = [c['vote_count'] for c in candidates]
    colors = [c['color_accent'] or '#2563eb' for c in candidates]
    percentages = [round((v / total_votes * 100), 1) if total_votes > 0 else 0 for v in votes]

    return {
        'election': election,
        'candidates': candidates,
        'total_votes': total_votes,
        'total_registered_voters': total_registered_voters,
        'turnout_pct': turnout_pct,
        'max_votes': max_votes,
        'leaders': leaders,
        'leader_names': [l['name'] for l in leaders],
        'is_tie': is_tie,
        'labels': labels,
        'parties': parties,
        'votes': votes,
        'colors': colors,
        'percentages': percentages
    }


# ===========================================================================
# 5. PYTHON FLASK ROUTES (Connecting all pages)
# ===========================================================================

# ---------------------------------------------------------------------------
# 5.1 PUBLIC PAGES
# ---------------------------------------------------------------------------
@app.route('/')
def index():
    """Home Page with title 'Voting Management System' and quick navigation."""
    db = get_db()
    elections = db.execute("""
        SELECT e.*, 
               (SELECT COUNT(*) FROM candidates c WHERE c.election_id = e.id) as candidate_count,
               (SELECT COUNT(*) FROM votes v WHERE v.election_id = e.id) as total_votes
        FROM elections e
        ORDER BY 
            CASE e.status 
                WHEN 'active' THEN 1 
                WHEN 'upcoming' THEN 2 
                ELSE 3 
            END, e.end_date ASC
    """).fetchall()

    stats = {
        'voters_count': db.execute("SELECT COUNT(*) FROM users WHERE role = 'voter'").fetchone()[0],
        'total_elections': db.execute("SELECT COUNT(*) FROM elections").fetchone()[0],
        'active_elections': sum(1 for e in elections if e['status'] == 'active'),
        'total_votes': db.execute("SELECT COUNT(*) FROM votes").fetchone()[0]
    }

    featured_candidates = db.execute("""
        SELECT c.*, e.title as election_title
        FROM candidates c
        JOIN elections e ON c.election_id = e.id
        WHERE e.status = 'active'
        ORDER BY c.candidate_id ASC, c.id ASC
        LIMIT 2
    """).fetchall()

    return render_template('index.html', elections=elections, stats=stats, featured_candidates=featured_candidates)


@app.route('/about')
def about():
    """About page explaining secure online voting architecture and integrity."""
    return render_template('about.html')


@app.route('/results')
def results():
    """
    Results Page:
    - Displays candidate names and total votes
    - Shows vote percentages
    - Declares winner or handles tie situation
    - Displays results using charts
    """
    db = get_db()
    elections = db.execute("""
        SELECT e.*, 
               (SELECT COUNT(*) FROM votes v WHERE v.election_id = e.id) as total_votes
        FROM elections e 
        ORDER BY 
            CASE e.status 
                WHEN 'active' THEN 1 
                WHEN 'closed' THEN 2 
                ELSE 3 
            END, e.created_at DESC
    """).fetchall()

    if not elections:
        return render_template('results.html', elections=[], current_election=None, candidates=[])

    election_id = request.args.get('election_id', type=int)
    if not election_id and elections:
        election_id = elections[0]['id']

    res = calculate_election_results(election_id)
    if not res:
        res = calculate_election_results(elections[0]['id'])
        election_id = elections[0]['id']

    return render_template(
        'results.html',
        elections=elections,
        current_election=res['election'],
        candidates=res['candidates'],
        total_votes=res['total_votes'],
        total_registered_voters=res['total_registered_voters'],
        turnout_pct=res['turnout_pct'],
        leaders=res['leaders'],
        is_tie=res['is_tie'],
        max_votes=res['max_votes']
    )


@app.route('/api/election-results/<int:election_id>')
def api_election_results(election_id):
    """Dynamic JSON API endpoint feeding interactive Chart.js visualizations."""
    res = calculate_election_results(election_id)
    if not res:
        return jsonify({'error': 'Election not found'}), 404

    return jsonify({
        'election_id': res['election']['id'],
        'election_title': res['election']['title'],
        'status': res['election']['status'],
        'total_votes': res['total_votes'],
        'max_votes': res['max_votes'],
        'is_tie': res['is_tie'],
        'leaders': res['leader_names'],
        'labels': res['labels'],
        'parties': res['parties'],
        'votes': res['votes'],
        'colors': res['colors'],
        'percentages': res['percentages']
    })


@app.route('/verify-receipt', methods=['GET', 'POST'])
def verify_receipt():
    """Ballot Verification tool to audit vote integrity using SHA-256 tokens."""
    receipt_token = request.args.get('token', '').strip().upper()
    verification_result = None

    if request.method == 'POST':
        receipt_token = request.form.get('receipt_token', '').strip().upper()

    if receipt_token:
        db = get_db()
        vote = db.execute("""
            SELECT v.receipt_hash, v.cast_at, e.title as election_title, e.category, e.status as election_status
            FROM votes v
            JOIN elections e ON v.election_id = e.id
            WHERE v.receipt_hash = ?
        """, (receipt_token,)).fetchone()

        if vote:
            verification_result = {
                'verified': True,
                'receipt_hash': vote['receipt_hash'],
                'cast_at': vote['cast_at'],
                'election_title': vote['election_title'],
                'category': vote['category'],
                'election_status': vote['election_status'],
                'message': "Ballot Cryptographically Verified & Sealed in SQLite Ledger."
            }
        else:
            verification_result = {
                'verified': False,
                'receipt_hash': receipt_token,
                'message': "No matching ballot found. Please check token characters."
            }

    return render_template('verify_receipt.html', token=receipt_token, result=verification_result)


@app.route('/results/<int:election_id>/export-csv')
def export_results_csv(election_id):
    """Generates an official downloadable CSV audit certificate for election tally."""
    res = calculate_election_results(election_id)
    if not res:
        flash("Election not found.", "danger")
        return redirect(url_for('results'))

    election = res['election']
    candidates = res['candidates']
    total_votes = res['total_votes']
    is_tie = res['is_tie']
    leaders = res['leaders']
    max_votes = res['max_votes']

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Voting Management System - Official Election Tally Certificate"])
    writer.writerow(["Election Title", election['title']])
    writer.writerow(["Category", election['category']])
    writer.writerow(["Status", election['status'].upper()])
    writer.writerow(["Total Ballots Cast", total_votes])

    if is_tie:
        writer.writerow(["Outcome", f"TIE DETECTED ({len(leaders)} candidates tied with {max_votes} votes each)"])
    elif leaders:
        writer.writerow(["Outcome", f"Winner: {leaders[0]['name']} ({leaders[0]['party']}) with {max_votes} votes"])
    else:
        writer.writerow(["Outcome", "No ballots recorded yet"])

    writer.writerow([])
    writer.writerow(["Rank", "Candidate Name", "Party / Affiliation", "Position", "Ballots Cast", "Percentage Share", "Status"])

    for idx, c in enumerate(candidates, 1):
        pct = round((c['vote_count'] / total_votes * 100), 2) if total_votes > 0 else 0
        status_label = "Tied 1st Place" if (is_tie and c['vote_count'] == max_votes) else ("Winner" if (not is_tie and idx == 1 and max_votes > 0) else "")
        writer.writerow([idx, c['name'], c['party'], c['position'], c['vote_count'], f"{pct}%", status_label])

    output.seek(0)
    filename = f"election_results_{election_id}_{datetime.now().strftime('%Y%m%d')}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ---------------------------------------------------------------------------
# 5.2 REGISTRATION & LOGIN ROUTES
# ---------------------------------------------------------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    """Voter registration route using the register_voter Python function."""
    if 'user_id' in session:
        return redirect(url_for('voter_dashboard' if session.get('role') == 'voter' else 'admin_dashboard'))

    if request.method == 'POST':
        full_name = request.form.get('full_name')
        voter_id = request.form.get('voter_id')
        email = request.form.get('email')
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        success, message, _ = register_voter(
            full_name=full_name,
            voter_id=voter_id,
            email=email,
            username=username,
            password=password,
            confirm_password=confirm_password
        )

        if success:
            flash(message, "success")
            return redirect(url_for('login'))
        else:
            category = "warning" if "already registered" in message and "sign in" in message else "danger"
            flash(message, category)
            return render_template('register.html')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login route using authenticate_user and login_user_session."""
    if 'user_id' in session:
        return redirect(url_for('voter_dashboard' if session.get('role') == 'voter' else 'admin_dashboard'))

    if request.method == 'POST':
        login_id = request.form.get('login_id')
        password = request.form.get('password')

        success, message, user = authenticate_user(login_id, password)
        if success:
            login_user_session(user)
            flash(message, "success")

            next_url = request.args.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)

            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('voter_dashboard'))
        else:
            flash(message, "danger")

    return render_template('login.html')


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Dedicated Admin login portal enforcing administrator role authorization."""
    if 'user_id' in session and session.get('role') == 'admin':
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            flash("Administrator username and password are required.", "danger")
            return render_template('admin/login.html')

        success, message, user = authenticate_user(username, password, required_role='admin')
        if success:
            login_user_session(user)
            flash(f"Welcome to the Administrator Control Center, {user['full_name']}!", "success")

            next_url = request.args.get('next')
            if next_url and next_url.startswith('/admin'):
                return redirect(next_url)
            return redirect(url_for('admin_dashboard'))
        else:
            flash(message, "danger")
            return render_template('admin/login.html')

    return render_template('admin/login.html')


@app.route('/logout', methods=['GET', 'POST'])
def logout():
    """Secure logout for voters with session clearance and cache invalidation."""
    logout_user_session(is_admin=False)
    flash("You have been signed out safely. Your session has been terminated securely.", "info")
    response = make_response(redirect(url_for('index')))
    return add_no_cache_headers(response)


@app.route('/admin/logout', methods=['GET', 'POST'])
def admin_logout():
    """Dedicated secure logout endpoint for administrators."""
    logout_user_session(is_admin=True)
    flash("Administrator session terminated securely. You have been safely logged out.", "success")
    response = make_response(redirect(url_for('admin_login')))
    return add_no_cache_headers(response)


# ---------------------------------------------------------------------------
# 5.3 VOTER DASHBOARD & VOTING ROUTES
# ---------------------------------------------------------------------------
@app.route('/dashboard')
@app.route('/voter/dashboard')
@login_required
def voter_dashboard():
    """Voter Dashboard with election cards, voting history, and participation stats."""
    db = get_db()
    user_id = session['user_id']

    user_votes = db.execute("""
        SELECT v.*, e.title as election_title, c.name as candidate_name, c.party as candidate_party
        FROM votes v
        JOIN elections e ON v.election_id = e.id
        JOIN candidates c ON v.candidate_id = c.id
        WHERE v.voter_id = ?
        ORDER BY v.cast_at DESC
    """, (user_id,)).fetchall()

    voted_election_ids = {v['election_id']: v for v in user_votes}

    elections = db.execute("""
        SELECT e.*,
               (SELECT COUNT(*) FROM candidates c WHERE c.election_id = e.id) as candidate_count,
               (SELECT COUNT(*) FROM votes v WHERE v.election_id = e.id) as total_votes
        FROM elections e
        ORDER BY 
            CASE e.status 
                WHEN 'active' THEN 1 
                WHEN 'upcoming' THEN 2 
                ELSE 3 
            END, e.end_date ASC
    """).fetchall()

    stats = {
        'total_active': sum(1 for e in elections if e['status'] == 'active'),
        'total_voted': len(user_votes),
        'pending_votes': sum(1 for e in elections if e['status'] == 'active' and e['id'] not in voted_election_ids)
    }

    return render_template(
        'voter_dashboard.html',
        elections=elections,
        voted_election_ids=voted_election_ids,
        user_votes=user_votes,
        stats=stats
    )


@app.route('/vote/<int:election_id>', methods=['GET', 'POST'])
@login_required
def vote(election_id):
    """
    Voting Page:
    - Displays candidates (e.g. Tisha Samanta C001, Satabdi Maikaup C002)
    - Separate Vote buttons for each candidate
    - Enforces one vote per voter using cast_vote Python function
    """
    db = get_db()
    user_id = session['user_id']

    election = db.execute("SELECT * FROM elections WHERE id = ?", (election_id,)).fetchone()
    if not election:
        flash("Election not found.", "danger")
        return redirect(url_for('voter_dashboard'))

    # Check if election is active
    if election['status'] != 'active':
        flash(f"This election is currently {election['status']} and cannot accept ballots.", "warning")
        return redirect(url_for('results', election_id=election_id))

    # Check if voter already cast ballot
    voted, existing_vote = has_voter_voted(user_id, election_id)
    if voted:
        flash(f"You have already voted in this election. Receipt: {existing_vote['receipt_hash']}", "info")
        return redirect(url_for('results', election_id=election_id))

    # Candidates sorted by candidate_id ASC, id ASC (C001 Tisha Samanta, C002 Satabdi Maikaup)
    candidates = db.execute(
        "SELECT * FROM candidates WHERE election_id = ? ORDER BY candidate_id ASC, id ASC",
        (election_id,)
    ).fetchall()

    if request.method == 'POST':
        candidate_id = request.form.get('candidate_id', type=int)
        if not candidate_id:
            flash("Please choose a candidate to cast your vote.", "danger")
            return render_template('vote.html', election=election, candidates=candidates)

        success, message, receipt = cast_vote(
            voter_id=user_id,
            election_id=election_id,
            candidate_id=candidate_id
        )

        if success:
            flash(message, "success")
            return redirect(url_for('vote_confirmation', receipt_hash=receipt))
        else:
            flash(message, "danger")
            return redirect(url_for('voter_dashboard'))

    return render_template('vote.html', election=election, candidates=candidates)


@app.route('/vote-confirmation/<receipt_hash>')
@login_required
def vote_confirmation(receipt_hash):
    """Displays cryptographic receipt token and candidate ballot confirmation."""
    db = get_db()
    user_id = session['user_id']

    vote_details = db.execute("""
        SELECT v.receipt_hash, v.cast_at, e.id as election_id, e.title as election_title, e.category,
               c.name as candidate_name, c.party as candidate_party, c.candidate_id as candidate_code,
               c.avatar_url as candidate_avatar, c.color_accent as candidate_color
        FROM votes v
        JOIN elections e ON v.election_id = e.id
        JOIN candidates c ON v.candidate_id = c.id
        WHERE v.receipt_hash = ? AND v.voter_id = ?
    """, (receipt_hash, user_id)).fetchone()

    if not vote_details:
        flash("Vote record not found.", "warning")
        return redirect(url_for('voter_dashboard'))

    return render_template('vote_confirmation.html', vote_details=vote_details)


@app.route('/profile')
@login_required
def profile():
    """Voter profile with personal identity info and history of cast ballots."""
    db = get_db()
    user_id = session['user_id']

    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    voting_history = db.execute("""
        SELECT v.receipt_hash, v.cast_at, e.title as election_title, e.category, e.status as election_status,
               c.name as candidate_name, c.party as candidate_party
        FROM votes v
        JOIN elections e ON v.election_id = e.id
        JOIN candidates c ON v.candidate_id = c.id
        WHERE v.voter_id = ?
        ORDER BY v.cast_at DESC
    """, (user_id,)).fetchall()

    return render_template('profile.html', user=user, voting_history=voting_history)


# ---------------------------------------------------------------------------
# 5.4 ADMINISTRATOR DASHBOARD & CANDIDATE MANAGEMENT ROUTES
# ---------------------------------------------------------------------------
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """
    Administrator Dashboard:
    - Displays candidates (e.g. Tisha Samanta C001, Satabdi Maikaup C002)
    - Displays total votes, active elections, voter counts
    - Recent audit events and ballot logs
    """
    db = get_db()

    stats = {
        'total_voters': db.execute("SELECT COUNT(*) FROM users WHERE role = 'voter'").fetchone()[0],
        'total_elections': db.execute("SELECT COUNT(*) FROM elections").fetchone()[0],
        'active_elections': db.execute("SELECT COUNT(*) FROM elections WHERE status = 'active'").fetchone()[0],
        'total_votes': db.execute("SELECT COUNT(*) FROM votes").fetchone()[0],
        'total_candidates': db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
    }

    recent_votes = db.execute("""
        SELECT v.receipt_hash, v.cast_at, e.title as election_title, u.voter_id, u.full_name
        FROM votes v
        JOIN elections e ON v.election_id = e.id
        JOIN users u ON v.voter_id = u.id
        ORDER BY v.cast_at DESC
        LIMIT 6
    """).fetchall()

    elections = db.execute("""
        SELECT e.*, 
               (SELECT COUNT(*) FROM candidates c WHERE c.election_id = e.id) as candidate_count,
               (SELECT COUNT(*) FROM votes v WHERE v.election_id = e.id) as vote_count
        FROM elections e
        ORDER BY e.created_at DESC
    """).fetchall()

    recent_audits = db.execute("""
        SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT 6
    """).fetchall()

    candidates = get_all_candidates()

    return render_template(
        'admin/dashboard.html',
        stats=stats,
        recent_votes=recent_votes,
        elections=elections,
        recent_audits=recent_audits,
        candidates=candidates
    )


@app.route('/admin/candidates')
@admin_required
def admin_candidates():
    """Candidate management page listing all registered candidates across elections."""
    db = get_db()
    election_id = request.args.get('election_id', type=int)
    elections = db.execute("SELECT id, title FROM elections ORDER BY title ASC").fetchall()
    candidates = get_all_candidates(election_id=election_id)

    return render_template(
        'admin/candidates.html',
        candidates=candidates,
        elections=elections,
        selected_election_id=election_id
    )


@app.route('/admin/candidates/new', methods=['GET', 'POST'])
@admin_required
def admin_candidates_new():
    """Candidate Registration route using the add_candidate Python function."""
    db = get_db()
    elections = db.execute("SELECT id, title FROM elections ORDER BY title ASC").fetchall()

    if request.method == 'POST':
        election_id = request.form.get('election_id', type=int)
        name = request.form.get('name')
        candidate_code = request.form.get('candidate_id')
        party = request.form.get('party')
        position = request.form.get('position', 'Candidate')
        manifesto = request.form.get('manifesto', '')
        color_accent = request.form.get('color_accent', '#2563eb')
        avatar_url = request.form.get('avatar_url', '')

        # File upload support
        photo_file = request.files.get('candidate_photo')
        if photo_file and photo_file.filename:
            upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'candidates')
            os.makedirs(upload_dir, exist_ok=True)
            filename = f"cand_{datetime.now().strftime('%Y%m%d%H%M%S')}_{secure_filename(photo_file.filename)}"
            photo_file.save(os.path.join(upload_dir, filename))
            avatar_url = f"/static/uploads/candidates/{filename}"

        success, message, new_id = add_candidate(
            election_id=election_id,
            name=name,
            candidate_code=candidate_code,
            party=party,
            position=position,
            manifesto=manifesto,
            color_accent=color_accent,
            avatar_url=avatar_url
        )

        if success:
            flash(message, "success")
            return redirect(url_for('admin_candidates', election_id=election_id))
        else:
            flash(message, "danger")
            return render_template('admin/candidate_form.html', candidate=None, elections=elections, preselected_election=election_id)

    preselected_election = request.args.get('election_id', type=int)
    return render_template('admin/candidate_form.html', candidate=None, elections=elections, preselected_election=preselected_election)


@app.route('/admin/candidates/<int:candidate_id>/edit', methods=['GET', 'POST'])
@admin_required
def admin_candidates_edit(candidate_id):
    """Candidate update route using the update_candidate Python function."""
    candidate = get_candidate_by_id(candidate_id)
    if not candidate:
        flash("Candidate not found.", "danger")
        return redirect(url_for('admin_candidates'))

    db = get_db()
    elections = db.execute("SELECT id, title FROM elections ORDER BY title ASC").fetchall()

    if request.method == 'POST':
        election_id = request.form.get('election_id', type=int)
        name = request.form.get('name')
        candidate_code = request.form.get('candidate_id')
        party = request.form.get('party')
        position = request.form.get('position', 'Candidate')
        manifesto = request.form.get('manifesto', '')
        color_accent = request.form.get('color_accent', '#2563eb')
        avatar_url = request.form.get('avatar_url', '')

        photo_file = request.files.get('candidate_photo')
        if photo_file and photo_file.filename:
            upload_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'candidates')
            os.makedirs(upload_dir, exist_ok=True)
            filename = f"cand_{datetime.now().strftime('%Y%m%d%H%M%S')}_{secure_filename(photo_file.filename)}"
            photo_file.save(os.path.join(upload_dir, filename))
            avatar_url = f"/static/uploads/candidates/{filename}"

        if not candidate_code:
            candidate_code = candidate['candidate_id'] or f"CND-2026-{candidate_id}"

        success, message = update_candidate(
            candidate_id=candidate_id,
            election_id=election_id,
            name=name,
            candidate_code=candidate_code,
            party=party,
            position=position,
            manifesto=manifesto,
            color_accent=color_accent,
            avatar_url=avatar_url
        )

        if success:
            flash(message, "success")
            return redirect(url_for('admin_candidates', election_id=election_id))
        else:
            flash(message, "danger")
            return render_template('admin/candidate_form.html', candidate=candidate, elections=elections)

    return render_template('admin/candidate_form.html', candidate=candidate, elections=elections)


@app.route('/admin/candidates/<int:candidate_id>/delete', methods=['POST'])
@admin_required
def admin_candidates_delete(candidate_id):
    """Deletes candidate from SQLite database using delete_candidate."""
    success, message = delete_candidate(candidate_id)
    flash(message, "info" if success else "danger")
    return redirect(url_for('admin_candidates'))


# ---------------------------------------------------------------------------
# 5.5 ELECTIONS & VOTER MANAGEMENT ROUTES
# ---------------------------------------------------------------------------
@app.route('/admin/elections')
@admin_required
def admin_elections():
    """List of all elections with candidate and ballot metrics."""
    db = get_db()
    elections = db.execute("""
        SELECT e.*, 
               (SELECT COUNT(*) FROM candidates c WHERE c.election_id = e.id) as candidate_count,
               (SELECT COUNT(*) FROM votes v WHERE v.election_id = e.id) as vote_count
        FROM elections e
        ORDER BY e.created_at DESC
    """).fetchall()
    return render_template('admin/elections.html', elections=elections)


@app.route('/admin/elections/new', methods=['GET', 'POST'])
@admin_required
def admin_election_new():
    """Create new election."""
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', 'General Election').strip()
        start_date = request.form.get('start_date', '').strip()
        end_date = request.form.get('end_date', '').strip()
        status = request.form.get('status', 'active')

        if not title or not start_date or not end_date:
            flash("Title, start date, and end date are required.", "danger")
            return render_template('admin/election_form.html', election=None)

        db = get_db()
        cursor = db.execute("""
            INSERT INTO elections (title, description, category, start_date, end_date, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (title, description, category, start_date, end_date, status))
        db.commit()

        log_audit("CREATE_ELECTION", f"Created election '{title}' (ID: {cursor.lastrowid})")
        flash(f"Election '{title}' created successfully! You can now add candidates.", "success")
        return redirect(url_for('admin_candidates_new', election_id=cursor.lastrowid))

    return render_template('admin/election_form.html', election=None)


@app.route('/admin/elections/<int:election_id>/edit', methods=['GET', 'POST'])
@admin_required
def admin_election_edit(election_id):
    """Edit existing election."""
    db = get_db()
    election = db.execute("SELECT * FROM elections WHERE id = ?", (election_id,)).fetchone()
    if not election:
        flash("Election not found.", "danger")
        return redirect(url_for('admin_elections'))

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', 'General Election').strip()
        start_date = request.form.get('start_date', '').strip()
        end_date = request.form.get('end_date', '').strip()
        status = request.form.get('status', 'active')

        if not title or not start_date or not end_date:
            flash("Title, start date, and end date are required.", "danger")
            return render_template('admin/election_form.html', election=election)

        db.execute("""
            UPDATE elections
            SET title = ?, description = ?, category = ?, start_date = ?, end_date = ?, status = ?
            WHERE id = ?
        """, (title, description, category, start_date, end_date, status, election_id))
        db.commit()

        log_audit("UPDATE_ELECTION", f"Updated election #{election_id} ('{title}')")
        flash("Election updated successfully.", "success")
        return redirect(url_for('admin_elections'))

    return render_template('admin/election_form.html', election=election)


@app.route('/admin/elections/<int:election_id>/toggle-status', methods=['POST'])
@admin_required
def admin_election_toggle_status(election_id):
    """Toggle election status between active, closed, and upcoming."""
    db = get_db()
    new_status = request.form.get('status')
    if new_status in ['active', 'closed', 'upcoming']:
        db.execute("UPDATE elections SET status = ? WHERE id = ?", (new_status, election_id))
        db.commit()
        log_audit("TOGGLE_ELECTION_STATUS", f"Changed election #{election_id} status to {new_status}")
        flash(f"Election status changed to '{new_status}'.", "success")
    return redirect(url_for('admin_elections'))


@app.route('/admin/elections/<int:election_id>/delete', methods=['POST'])
@admin_required
def admin_election_delete(election_id):
    """Delete election and cascading related records."""
    db = get_db()
    election = db.execute("SELECT title FROM elections WHERE id = ?", (election_id,)).fetchone()
    if election:
        db.execute("DELETE FROM elections WHERE id = ?", (election_id,))
        db.commit()
        log_audit("DELETE_ELECTION", f"Deleted election #{election_id} ('{election['title']}')")
        flash(f"Election '{election['title']}' has been removed.", "info")
    return redirect(url_for('admin_elections'))


@app.route('/admin/voters')
@admin_required
def admin_voters():
    """List of all registered voters with account status and ballot count."""
    db = get_db()
    voters = db.execute("""
        SELECT u.*, 
               (SELECT COUNT(*) FROM votes v WHERE v.voter_id = u.id) as votes_cast
        FROM users u
        WHERE u.role = 'voter'
        ORDER BY u.created_at DESC
    """).fetchall()
    return render_template('admin/voters.html', voters=voters)


@app.route('/admin/voters/<int:voter_id>/toggle-active', methods=['POST'])
@admin_required
def admin_voter_toggle(voter_id):
    """Activate or deactivate a voter account."""
    db = get_db()
    voter = db.execute("SELECT username, is_active FROM users WHERE id = ?", (voter_id,)).fetchone()
    if voter:
        new_status = 0 if voter['is_active'] else 1
        db.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_status, voter_id))
        db.commit()
        status_text = "activated" if new_status else "deactivated"
        log_audit("TOGGLE_VOTER", f"{status_text.capitalize()} voter account '{voter['username']}'")
        flash(f"Voter {voter['username']} has been {status_text}.", "info")
    return redirect(url_for('admin_voters'))


@app.route('/admin/audit-logs')
@admin_required
def admin_audit_logs():
    """System-wide transparent audit logs."""
    db = get_db()
    logs = db.execute("""
        SELECT a.*, u.username, u.voter_id
        FROM audit_logs a
        LEFT JOIN users u ON a.user_id = u.id
        ORDER BY a.timestamp DESC
        LIMIT 100
    """).fetchall()
    return render_template('admin/audit_logs.html', logs=logs)


# ---------------------------------------------------------------------------
# 5.6 CUSTOM ERROR HANDLERS
# ---------------------------------------------------------------------------
@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_server_error(e):
    return render_template('500.html'), 500


# ===========================================================================
# 6. SECURE DATABASE EXPORT & MIGRATION UTILITIES
# ===========================================================================
def export_database_bundle():
    """
    Exports all elections, candidates, users, votes, and audit logs into a
    structured dictionary for secure backup or migration to persistent storage.
    """
    db = get_db()
    bundle = {
        'version': '2026.1',
        'exported_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'elections': [dict(row) for row in db.execute("SELECT * FROM elections ORDER BY id ASC")],
        'candidates': [dict(row) for row in db.execute("SELECT * FROM candidates ORDER BY id ASC")],
        'users': [dict(row) for row in db.execute("SELECT * FROM users ORDER BY id ASC")],
        'admin': [dict(row) for row in db.execute("SELECT * FROM admin ORDER BY id ASC")],
        'voters': [dict(row) for row in db.execute("SELECT * FROM voters ORDER BY id ASC")],
        'votes': [dict(row) for row in db.execute("SELECT * FROM votes ORDER BY id ASC")],
        'audit_logs': [dict(row) for row in db.execute("SELECT * FROM audit_logs ORDER BY id ASC")]
    }
    return bundle


def import_database_bundle(bundle, confirm=False):
    """
    Safely imports a database bundle into the current database.
    Requires explicit confirmation to avoid accidental overwrites.
    Uses INSERT OR IGNORE / INSERT OR REPLACE to preserve existing IDs, candidates and vote counts.
    """
    if not confirm:
        return False, "Explicit confirmation is required to import records."

    db = get_db()
    counts = {}

    try:
        # Elections
        elections = bundle.get('elections', [])
        for e in elections:
            db.execute("""
                INSERT OR REPLACE INTO elections (id, title, description, category, start_date, end_date, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (e['id'], e['title'], e['description'], e.get('category', 'General Election'), e['start_date'], e['end_date'], e['status'], e.get('created_at', datetime.now())))
        counts['elections'] = len(elections)

        # Users
        users = bundle.get('users', [])
        for u in users:
            db.execute("""
                INSERT OR REPLACE INTO users (id, username, email, voter_id, full_name, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (u['id'], u['username'], u['email'], u['voter_id'], u['full_name'], u['password_hash'], u['role'], u.get('is_active', 1), u.get('created_at', datetime.now())))
        counts['users'] = len(users)

        # Candidates (Preserves Tisha Samanta C001, Satabdi Maikaup C002, etc.)
        candidates = bundle.get('candidates', [])
        for c in candidates:
            db.execute("""
                INSERT OR REPLACE INTO candidates (id, candidate_id, election_id, name, party, position, manifesto, color_accent, avatar_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (c['id'], c['candidate_id'], c['election_id'], c['name'], c['party'], c.get('position', 'Candidate'), c.get('manifesto', ''), c.get('color_accent', '#2563eb'), c.get('avatar_url', ''), c.get('created_at', datetime.now())))
        counts['candidates'] = len(candidates)

        # Votes
        votes = bundle.get('votes', [])
        for v in votes:
            db.execute("""
                INSERT OR IGNORE INTO votes (id, election_id, voter_id, candidate_id, receipt_hash, cast_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (v['id'], v['election_id'], v['voter_id'], v['candidate_id'], v['receipt_hash'], v['cast_at']))
        counts['votes'] = len(votes)

        # Audit Logs
        logs = bundle.get('audit_logs', [])
        for l in logs:
            db.execute("""
                INSERT OR IGNORE INTO audit_logs (id, user_id, action, details, ip_address, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (l['id'], l.get('user_id'), l['action'], l.get('details', ''), l.get('ip_address', '127.0.0.1'), l['timestamp']))
        counts['audit_logs'] = len(logs)

        db.commit()
        return True, counts
    except Exception as e:
        db.rollback()
        return False, str(e)


@app.route('/admin/system/backup-export')
@admin_required
def admin_backup_export():
    """Allows authenticated administrator to download a verified JSON data bundle."""
    bundle = export_database_bundle()
    output = jsonify(bundle)
    output.headers['Content-Disposition'] = f"attachment; filename=voting_data_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    return output


@app.route('/admin/system/restore-import', methods=['GET', 'POST'])
@admin_required
def admin_restore_import():
    """
    Private administrator migration import endpoint.
    Only active when ENABLE_DATA_MIGRATION environment variable is 'true'.
    """
    if os.environ.get('ENABLE_DATA_MIGRATION', '').lower() != 'true':
        return render_template('404.html'), 404

    if request.method == 'POST':
        confirm = request.form.get('confirm_import') == 'yes'
        json_file = request.files.get('backup_file')

        if not confirm:
            flash("Explicit confirmation checkbox is required to transfer records.", "warning")
            return redirect(url_for('admin_dashboard'))

        if not json_file or not json_file.filename:
            flash("Please choose a valid JSON backup file to import.", "danger")
            return redirect(url_for('admin_dashboard'))

        import json
        try:
            bundle_data = json.load(json_file)
            success, result = import_database_bundle(bundle_data, confirm=True)
            if success:
                flash(f"Data migration successfully transferred: {result}", "success")
                log_audit("DATA_IMPORT_SUCCESS", f"Imported database bundle: {result}")
            else:
                flash(f"Data import failed: {result}", "danger")
        except Exception as err:
            flash(f"Invalid backup JSON format: {err}", "danger")

        return redirect(url_for('admin_dashboard'))

    return redirect(url_for('admin_dashboard'))


# ===========================================================================
# 7. APPLICATION ENTRY POINT
# ===========================================================================
def main():
    """Initializes the database safely and boots the Flask web server."""
    database.init_db()
    database.seed_sample_data()
    port = int(os.environ.get('PORT', 5000))
    host = '0.0.0.0'
    debug = False if os.environ.get('RENDER') or os.environ.get('FLASK_ENV') == 'production' else True
    print(f"Voting Management System is starting on http://{host}:{port} ...")
    app.run(debug=debug, host=host, port=port)


if __name__ == '__main__':
    main()
