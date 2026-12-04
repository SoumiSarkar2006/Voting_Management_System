import unittest
import json
from app import app
import database

class VotingManagementSystemTests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def test_01_homepage_requirements(self):
        """Test home page displays title 'Voting Management System' and nav buttons."""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Voting Management System", html)
        self.assertIn("Login", html)
        self.assertIn("Register", html)
        self.assertIn("About", html)
        self.assertIn("Results", html)
        print("✓ Test 1: Home page title and navigation requirements passed.")

    def test_02_about_and_results_pages(self):
        """Test About and Results pages render successfully."""
        resp_about = self.client.get('/about')
        self.assertEqual(resp_about.status_code, 200)
        self.assertIn("About Voting Management System", resp_about.get_data(as_text=True))

        resp_results = self.client.get('/results')
        self.assertEqual(resp_results.status_code, 200)
        self.assertIn("Election Results & Live Tally", resp_results.get_data(as_text=True))
        print("✓ Test 2: About and Results pages passed.")

    def test_03_results_api_endpoint(self):
        """Test the dynamic chart API endpoint."""
        response = self.client.get('/api/election-results/1')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.get_data(as_text=True))
        self.assertIn('labels', data)
        self.assertIn('votes', data)
        self.assertIn('total_votes', data)
        self.assertTrue(len(data['labels']) > 0)
        print("✓ Test 3: Chart API endpoint returned valid JSON structure.")

    def test_04_voter_registration_and_login(self):
        """Test registering a new voter and signing in."""
        import random
        uname = f"testvoter_{random.randint(1000, 9999)}"
        email = f"{uname}@example.com"

        resp_reg = self.client.post('/register', data={
            'full_name': 'Test Citizen',
            'username': uname,
            'email': email,
            'voter_id': '',
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(resp_reg.status_code, 200)
        self.assertIn("Registration successful", resp_reg.get_data(as_text=True))

        # Sign in with newly registered user
        resp_login = self.client.post('/login', data={
            'login_id': uname,
            'password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(resp_login.status_code, 200)
        self.assertIn("Welcome, Test Citizen!", resp_login.get_data(as_text=True))
        print(f"✓ Test 4: Registration and Login for {uname} passed.")

    def test_05_admin_login_and_access(self):
        """Test admin authentication and authorization access to control center."""
        # Non-admin cannot access admin dashboard
        resp_unauth = self.client.get('/admin/dashboard', follow_redirects=True)
        self.assertIn("Please sign in as administrator", resp_unauth.get_data(as_text=True))

        # Test dedicated /admin/login endpoint with wrong password
        resp_bad = self.client.post('/admin/login', data={
            'username': 'admin',
            'password': 'wrongpassword'
        }, follow_redirects=True)
        self.assertIn("Invalid administrator credentials", resp_bad.get_data(as_text=True))

        # Test dedicated /admin/login endpoint with voter credentials (should be denied)
        resp_voter_denied = self.client.post('/admin/login', data={
            'username': 'sarah_connor',
            'password': 'voter123'
        }, follow_redirects=True)
        self.assertIn("Access Denied", resp_voter_denied.get_data(as_text=True))

        # Admin signs in successfully via /admin/login
        resp_admin = self.client.post('/admin/login', data={
            'username': 'admin',
            'password': 'admin123'
        }, follow_redirects=True)
        self.assertEqual(resp_admin.status_code, 200)
        self.assertIn("Administrator Control Center", resp_admin.get_data(as_text=True))
        print("✓ Test 5: Dedicated Admin Login and secure RBAC validation passed.")

    def test_06_voting_and_double_voting_prevention(self):
        """Test voting workflow, digital receipt generation, and double voting prevention."""
        import random
        uname = f"voter_{random.randint(10000, 99999)}"
        # Register a fresh voter
        self.client.post('/register', data={
            'full_name': 'Electoral Voter',
            'username': uname,
            'email': f"{uname}@mail.com",
            'voter_id': f"VOT-TEST-{random.randint(1000, 9999)}",
            'password': 'secretpassword',
            'confirm_password': 'secretpassword'
        })

        # Login
        self.client.post('/login', data={
            'login_id': uname,
            'password': 'secretpassword'
        })

        # Submit first vote for Election 2, Candidate 4
        resp_vote1 = self.client.post('/vote/2', data={
            'candidate_id': '4'
        }, follow_redirects=True)
        self.assertEqual(resp_vote1.status_code, 200)
        html1 = resp_vote1.get_data(as_text=True)
        self.assertIn("Official Vote Confirmation", html1)
        self.assertIn("DIGITAL RECEIPT TOKEN", html1)

        # Attempt duplicate vote in same election (Election 2)
        resp_vote2 = self.client.post('/vote/2', data={
            'candidate_id': '5'
        }, follow_redirects=True)
        self.assertEqual(resp_vote2.status_code, 200)
        html2 = resp_vote2.get_data(as_text=True)
        self.assertIn("You have already voted in this election", html2)
        print("✓ Test 6: Ballot submission and double voting prevention verified successfully.")

    def test_07_candidate_crud(self):
        """Test candidate registration (add, edit, delete) with candidate ID, name, party, photo."""
        # 1. Login as Admin
        self.client.post('/admin/login', data={'username': 'admin', 'password': 'admin123'})

        # 2. Add Candidate
        resp_add = self.client.post('/admin/candidates/new', data={
            'election_id': '1',
            'name': 'Alexander Hamilton',
            'candidate_id': 'CND-2026-888',
            'party': 'Federalist Civic League',
            'position': 'President',
            'avatar_url': 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150',
            'manifesto': 'Championing transparent budgeting and student welfare.'
        }, follow_redirects=True)
        self.assertEqual(resp_add.status_code, 200)
        self.assertIn("Alexander Hamilton", resp_add.get_data(as_text=True))
        self.assertIn("CND-2026-888", resp_add.get_data(as_text=True))

        # Query database to get new candidate id
        db = database.get_db()
        new_cand = db.execute("SELECT id FROM candidates WHERE candidate_id = 'CND-2026-888'").fetchone()
        self.assertIsNotNone(new_cand)
        cand_id = new_cand['id']

        # 3. Edit Candidate
        resp_edit = self.client.post(f'/admin/candidates/{cand_id}/edit', data={
            'election_id': '1',
            'name': 'Alexander Hamilton Updated',
            'candidate_id': 'CND-2026-888',
            'party': 'Progressive Federalist Alliance',
            'position': 'Council President',
            'avatar_url': 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150',
            'manifesto': 'Updated manifesto promise.'
        }, follow_redirects=True)
        self.assertEqual(resp_edit.status_code, 200)
        self.assertIn("Alexander Hamilton Updated", resp_edit.get_data(as_text=True))

        # 4. Delete Candidate
        resp_del = self.client.post(f'/admin/candidates/{cand_id}/delete', follow_redirects=True)
        self.assertEqual(resp_del.status_code, 200)
        deleted_cand = db.execute("SELECT id FROM candidates WHERE candidate_id = 'CND-2026-888'").fetchone()
        self.assertIsNone(deleted_cand)
        print("✓ Test 7: Candidate registration (Add, Edit, Delete) with ID, Party, Photo verified successfully.")

    def test_08_vote_counting_and_tie_handling(self):
        """Test automatic vote counting, candidate totals, finding highest votes, and tie resolution."""
        import random
        rand_id = random.randint(10000, 99999)
        el_title = f"Tie Test Election {rand_id}"

        # 1. Login as admin to set up a tie-test election
        self.client.get('/logout')
        self.client.post('/admin/login', data={'username': 'admin', 'password': 'admin123'})
        
        # Create a test election
        self.client.post('/admin/elections/new', data={
            'title': el_title,
            'category': 'Special Ballot',
            'start_date': '2026-11-01 00:00:00',
            'end_date': '2026-11-30 23:59:59',
            'status': 'active'
        })
        
        db = database.get_db()
        test_el = db.execute("SELECT id FROM elections WHERE title = ?", (el_title,)).fetchone()
        el_id = test_el['id']

        # Add two candidates
        code_a = f"TIE-A-{rand_id}"
        code_b = f"TIE-B-{rand_id}"
        self.client.post('/admin/candidates/new', data={
            'election_id': el_id,
            'name': 'Candidate Alpha',
            'candidate_id': code_a,
            'party': 'Alpha Alliance'
        })
        self.client.post('/admin/candidates/new', data={
            'election_id': el_id,
            'name': 'Candidate Beta',
            'candidate_id': code_b,
            'party': 'Beta Coalition'
        })

        cand_a = db.execute("SELECT id FROM candidates WHERE candidate_id = ?", (code_a,)).fetchone()['id']
        cand_b = db.execute("SELECT id FROM candidates WHERE candidate_id = ?", (code_b,)).fetchone()['id']

        # 2. Register two test voters to vote for Alpha and Beta (1 vote each -> TIE)
        self.client.get('/logout')
        self.client.post('/register', data={
            'full_name': 'Tie Voter 1',
            'username': f'tievoter1_{rand_id}',
            'email': f'tievoter1_{rand_id}@mail.com',
            'voter_id': f'VOT-TIE-1-{rand_id}',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        self.client.post('/login', data={'login_id': f'tievoter1_{rand_id}', 'password': 'password123'})
        self.client.post(f'/vote/{el_id}', data={'candidate_id': cand_a})

        self.client.get('/logout')
        self.client.post('/register', data={
            'full_name': 'Tie Voter 2',
            'username': f'tievoter2_{rand_id}',
            'email': f'tievoter2_{rand_id}@mail.com',
            'voter_id': f'VOT-TIE-2-{rand_id}',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        self.client.post('/login', data={'login_id': f'tievoter2_{rand_id}', 'password': 'password123'})
        self.client.post(f'/vote/{el_id}', data={'candidate_id': cand_b})

        # 3. Check /results?election_id=el_id -> MUST detect TIE
        resp_tie = self.client.get(f'/results?election_id={el_id}')
        self.assertEqual(resp_tie.status_code, 200)
        html_tie = resp_tie.get_data(as_text=True)
        self.assertIn("ELECTORAL TIE", html_tie)
        self.assertIn("Tied with 1 Votes Each", html_tie)
        self.assertIn("Candidate Alpha", html_tie)
        self.assertIn("Candidate Beta", html_tie)

        # 4. Check JSON API reflects tie
        resp_api = self.client.get(f'/api/election-results/{el_id}')
        data = json.loads(resp_api.get_data(as_text=True))
        self.assertTrue(data['is_tie'])
        self.assertEqual(data['max_votes'], 1)
        self.assertEqual(len(data['leaders']), 2)

        # 5. Break the tie: 3rd voter votes for Candidate Alpha
        self.client.get('/logout')
        self.client.post('/register', data={
            'full_name': 'Tie Voter 3',
            'username': f'tievoter3_{rand_id}',
            'email': f'tievoter3_{rand_id}@mail.com',
            'voter_id': f'VOT-TIE-3-{rand_id}',
            'password': 'password123',
            'confirm_password': 'password123'
        })
        self.client.post('/login', data={'login_id': f'tievoter3_{rand_id}', 'password': 'password123'})
        self.client.post(f'/vote/{el_id}', data={'candidate_id': cand_a})

        # 6. Check /results?election_id=el_id -> Tie resolved, Alpha is highest
        resp_resolved = self.client.get(f'/results?election_id={el_id}')
        html_res = resp_resolved.get_data(as_text=True)
        self.assertNotIn("ELECTORAL TIE", html_res)
        self.assertIn("CURRENTLY LEADING", html_res)
        self.assertIn("Candidate Alpha", html_res)

        # 7. Clean up test election (cascades candidates & votes) and temporary voters so they never pollute production database
        db.execute("DELETE FROM elections WHERE id = ?", (el_id,))
        db.execute("DELETE FROM users WHERE username LIKE 'tievoter%_' || ?", (rand_id,))
        db.commit()

        print("✓ Test 8: Vote counting, candidate totals, finding highest votes & tie handling verified.")

    def test_09_tisha_and_satabdi_candidates_and_voting(self):
        """Test Candidate 1 (Tisha Samanta, C001) and Candidate 2 (Satabdi Maikaup, C002) requirements."""
        db = database.get_db()

        # 1. Verify candidate details in SQLite database
        cand1 = db.execute("SELECT * FROM candidates WHERE candidate_id = 'C001'").fetchone()
        self.assertIsNotNone(cand1, "Candidate C001 must exist in database")
        self.assertEqual(cand1['name'], "Tisha Samanta")

        cand2 = db.execute("SELECT * FROM candidates WHERE candidate_id = 'C002'").fetchone()
        self.assertIsNotNone(cand2, "Candidate C002 must exist in database")
        self.assertEqual(cand2['name'], "Satabdi Maikaup")

        # 2. Verify both candidates displayed on Admin Dashboard
        self.client.get('/logout')
        self.client.post('/admin/login', data={'username': 'admin', 'password': 'admin123'})
        resp_admin = self.client.get('/admin/dashboard')
        self.assertEqual(resp_admin.status_code, 200)
        html_admin = resp_admin.get_data(as_text=True)
        self.assertIn("Tisha Samanta", html_admin)
        self.assertIn("C001", html_admin)
        self.assertIn("Satabdi Maikaup", html_admin)
        self.assertIn("C002", html_admin)

        # 3. Verify both candidates displayed on Admin Candidates Page
        resp_cand_mgr = self.client.get('/admin/candidates?election_id=1')
        html_cand_mgr = resp_cand_mgr.get_data(as_text=True)
        self.assertIn("Tisha Samanta", html_cand_mgr)
        self.assertIn("C001", html_cand_mgr)
        self.assertIn("Satabdi Maikaup", html_cand_mgr)
        self.assertIn("C002", html_cand_mgr)

        # 4. Verify both candidates displayed on Voting Page with separate Vote buttons
        self.client.get('/logout')
        # Login with voter 'fatima_zahra' (who has not voted in election 1 yet)
        self.client.post('/login', data={'login_id': 'fatima_zahra', 'password': 'voter123'})
        resp_vote_page = self.client.get('/vote/1')
        self.assertEqual(resp_vote_page.status_code, 200)
        html_vote = resp_vote_page.get_data(as_text=True)
        self.assertIn("Tisha Samanta", html_vote)
        self.assertIn("C001", html_vote)
        self.assertIn("Satabdi Maikaup", html_vote)
        self.assertIn("C002", html_vote)
        # Check separate Vote buttons for each candidate
        self.assertIn("Vote for Tisha Samanta", html_vote)
        self.assertIn("Vote for Satabdi Maikaup", html_vote)

        # 5. Verify Results Page displays candidate names, vote counts, and automatic winner/tie
        resp_results = self.client.get('/results?election_id=1')
        self.assertEqual(resp_results.status_code, 200)
        html_results = resp_results.get_data(as_text=True)
        self.assertIn("Tisha Samanta", html_results)
        self.assertIn("Satabdi Maikaup", html_results)

        # 6. Check dynamic chart API reflects both candidates
        resp_api = self.client.get('/api/election-results/1')
        self.assertEqual(resp_api.status_code, 200)
        api_data = json.loads(resp_api.get_data(as_text=True))
        self.assertIn("Tisha Samanta", api_data['labels'])
        self.assertIn("Satabdi Maikaup", api_data['labels'])

        print("✓ Test 9: Tisha Samanta (C001) & Satabdi Maikaup (C002) display, separate buttons, and results verified.")

    def test_10_prevent_duplicate_candidate_registration(self):
        """Test duplicate candidate registration prevention for duplicate ID and duplicate name."""
        self.client.get('/logout')
        self.client.post('/admin/login', data={'username': 'admin', 'password': 'admin123'})

        # 1. Attempt to add candidate with existing Candidate ID C001
        resp_dup_id = self.client.post('/admin/candidates/new', data={
            'election_id': '1',
            'name': 'Duplicate ID Candidate',
            'candidate_id': 'C001',
            'party': 'Rival Party'
        }, follow_redirects=True)
        html_dup_id = resp_dup_id.get_data(as_text=True)
        self.assertIn("Duplicate Candidate ID", html_dup_id)

        # 2. Attempt to add candidate with duplicate name in same election
        resp_dup_name = self.client.post('/admin/candidates/new', data={
            'election_id': '1',
            'name': 'Tisha Samanta',
            'candidate_id': 'C999',
            'party': 'Another Party'
        }, follow_redirects=True)
        html_dup_name = resp_dup_name.get_data(as_text=True)
        self.assertIn("Duplicate Candidate Registration", html_dup_name)

        print("✓ Test 10: Duplicate candidate registration prevention successfully verified.")

    def test_11_database_tables_admin_voters_candidates_votes(self):
        """Test existence and integrity of SQLite database tables: Admin, Voters, Candidates, Votes."""
        db = database.get_db()

        # 1. Verify 'admin' table exists and has administrator records
        admin_tables = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='admin'").fetchone()
        self.assertIsNotNone(admin_tables, "SQLite table 'admin' must exist")
        admin_user = db.execute("SELECT * FROM admin WHERE username='admin'").fetchone()
        self.assertIsNotNone(admin_user, "Admin table must have 'admin' user")
        self.assertEqual(admin_user['role'], 'admin')

        # 2. Verify 'voters' table exists and has registered voters
        voters_table = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='voters'").fetchone()
        self.assertIsNotNone(voters_table, "SQLite table 'voters' must exist")
        voters_count = db.execute("SELECT COUNT(*) FROM voters").fetchone()[0]
        self.assertGreater(voters_count, 0, "Voters table must contain records")

        # 3. Verify 'candidates' table exists and has candidates
        candidates_table = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='candidates'").fetchone()
        self.assertIsNotNone(candidates_table, "SQLite table 'candidates' must exist")
        cand_c001 = db.execute("SELECT * FROM candidates WHERE candidate_id='C001'").fetchone()
        self.assertIsNotNone(cand_c001, "Candidates table must have candidate C001 (Tisha Samanta)")

        # 4. Verify 'votes' table exists and has ballot entries
        votes_table = db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='votes'").fetchone()
        self.assertIsNotNone(votes_table, "SQLite table 'votes' must exist")
        votes_count = db.execute("SELECT COUNT(*) FROM votes").fetchone()[0]
        self.assertGreater(votes_count, 0, "Votes table must contain recorded ballots")

        print("✓ Test 11: SQLite database tables (Admin, Voters, Candidates, Votes) verified successfully.")

    def test_12_secure_logout_system(self):
        """Test secure logout system for both standard voters and administrators."""
        # 1. Voter login and secure logout
        self.client.post('/login', data={'login_id': 'sarah_connor', 'password': 'voter123'}, follow_redirects=True)
        # Ensure session is active
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get('username'), 'sarah_connor')

        # Perform secure voter logout
        resp_logout = self.client.get('/logout', follow_redirects=True)
        self.assertEqual(resp_logout.status_code, 200)
        self.assertIn("You have been signed out safely", resp_logout.get_data(as_text=True))

        # Verify session is cleared
        with self.client.session_transaction() as sess:
            self.assertNotIn('user_id', sess)
            self.assertNotIn('username', sess)

        # Attempt to access protected voter dashboard
        resp_protected = self.client.get('/voter/dashboard', follow_redirects=True)
        self.assertIn("Please sign in to access this page", resp_protected.get_data(as_text=True))

        # 2. Administrator login and secure admin_logout
        self.client.post('/admin/login', data={'username': 'admin', 'password': 'admin123'}, follow_redirects=True)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get('role'), 'admin')

        # Perform dedicated administrator logout
        resp_admin_logout = self.client.get('/admin/logout', follow_redirects=True)
        self.assertEqual(resp_admin_logout.status_code, 200)
        self.assertIn("Administrator session terminated securely", resp_admin_logout.get_data(as_text=True))

        # Verify admin session is cleared
        with self.client.session_transaction() as sess:
            self.assertNotIn('user_id', sess)
            self.assertNotIn('role', sess)

        # Attempt to access protected admin dashboard
        resp_admin_denied = self.client.get('/admin/dashboard', follow_redirects=True)
        self.assertIn("Please sign in as administrator", resp_admin_denied.get_data(as_text=True))

        # 3. Check audit log records both logout events
        db = database.get_db()
        admin_logs = db.execute("SELECT * FROM audit_logs WHERE action='ADMIN_LOGOUT'").fetchall()
        voter_logs = db.execute("SELECT * FROM audit_logs WHERE action='VOTER_LOGOUT'").fetchall()
        self.assertGreater(len(admin_logs), 0, "Audit trail must log ADMIN_LOGOUT")
        self.assertGreater(len(voter_logs), 0, "Audit trail must log VOTER_LOGOUT")

        print("✓ Test 12: Secure logout system for voters and administrators verified successfully.")

if __name__ == '__main__':
    unittest.main()

