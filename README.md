# Voting Management System (Python / Flask / SQLite)

A complete, fully functional, and modern **Voting Management System** website built using Python, Flask, HTML5, CSS3, JavaScript, and SQLite.

---

## 🌟 Key Features

### 1. Home Page & Public Portal
- **Header & Title**: Prominently displays **"Voting Management System"** with modern branding.
- **Navigation Bar**: Quick access to **Home**, **About**, **Results**, **Login**, **Register**, and dynamic Role Badges.
- **Hero Banner**: Engaging call-to-action buttons (*"Register as a Voter"*, *"Voter Sign In"*, *"View Live Results"*), with live ballot preview card.
- **Platform Metrics Counter**: Real-time registered voter counts, live elections, verified ballots cast, and audit accuracy.
- **Active & Concluded Elections Showcase**: Badges for `ACTIVE`, `UPCOMING`, and `CONCLUDED`, candidate count, ballot count, and direct action triggers.
- **How It Works**: Visual 4-step walkthrough from voter registration to cryptographic receipt verification.
- **Security & Integrity Highlights**: Secret ballots, one-voter-one-vote enforcement, tamper-proof SQLite schema.

### 2. Security & Verifiable Voting
- **One-Voter-One-Vote Constraint**: Enforced at the SQLite schema level via `UNIQUE(election_id, voter_id)` and checked in the Flask controller before any transaction.
- **Cryptographic Receipts (SHA-256)**: Every ballot cast generates an encrypted, tamper-evident digital receipt (`RCT-XXXXXXXXXXXXXXXX`) given to the voter as proof of voting without revealing who they voted for (preserving secret ballot privacy).
- **Password Security**: Salted cryptographic password hashing with `werkzeug.security`.
- **System Audit Trail**: Chronological event logs with user IDs, event categories (`BALLOT_CAST`, `USER_LOGIN`, `CREATE_ELECTION`), and remote client identifiers.

### 3. Interactive Election Results (Chart.js)
- **Live Visual Tallies**: Interactive **Bar Chart** comparing candidate vote counts and **Doughnut Chart** showing percentage distribution.
- **Election Selector**: Switch between any active or archived election to review audited standings.
- **Candidate Standings Table**: Rank, candidate profile avatar, political affiliation badge, total votes, and real-time percentage progress bar.
- **Winner / Leader Highlight Banner**: Dynamically announces the winner of concluded elections or the leading candidate in active tallies.

### 4. Voter Dashboard & Experience
- **Personalized Voter Dashboard**: Filter elections by *All*, *Pending Action*, and *Already Voted*.
- **Interactive Ballot**: Candidate cards featuring candidate photos, positions, party affiliations, and campaign manifestos.
- **Vote Confirmation Modal**: Prompts the voter with candidate preview and permanent submission warning before recording the ballot.
- **Voter Profile & Receipts Ledger**: Complete personal history of all ballots cast, timestamps, and one-click copy buttons for SHA-256 receipt tokens.

### 5. Administrator Control Center
- **System KPIs**: Registered voters count, active elections count, total votes, and enrolled candidates.
- **Election Lifecycle Management**: Create, edit, activate, close, schedule, or delete elections.
- **Candidate Roster Management**: Add candidates with custom party colors, avatar photos, and manifestos.
- **Citizen Voter Directory**: Review registered voters, check votes cast count, and activate or suspend voter access.
- **Security Audit Logs**: View system-wide activity log.

---

## 🛠️ Technology Stack

| Component | Technology | Description |
|---|---|---|
| **Backend** | Python 3 | Main programming language |
| **Web Framework** | Flask | Routing, Jinja2 templates, session auth, REST API |
| **Database** | SQLite 3 | Relational ACID database with foreign keys & compound unique constraints |
| **Frontend Structure** | HTML5 | Semantic layouts, accessible forms, modal dialogs |
| **Frontend Styling** | CSS3 | Custom responsive design, CSS variables, glassmorphism, responsive grids |
| **Interactivity** | Vanilla JavaScript | Live clock, FAQ accordion, modals, animated counters, clipboard copy |
| **Data Visualization** | Chart.js | Real-time interactive bar and doughnut polling charts |
| **Icons & Typography**| FontAwesome 6, Google Fonts | Inter & Outfit typography with scalable vector icons |

---

## 🔑 Default Accounts for Testing

The system automatically initializes and seeds default accounts upon first startup:

### 1. Administrator Account
- **Username**: `admin`
- **Password**: `admin123`
- **Role**: Administrator (Access to `/admin/dashboard`, election creation, candidate controls, voter roll, and audit logs)

### 2. Sample Voter Accounts
- **Username**: `sarah_connor` | **Password**: `voter123`
- **Username**: `emily_blunt`  | **Password**: `voter123`
- **Username**: `david_kim`    | **Password**: `voter123`
*(Or click **Register** on the navbar to create a new voter account with an auto-generated Voter ID)*

---

## 🚀 How to Run the Project

### 1. Activate the Virtual Environment
Open PowerShell or Command Prompt in the project folder:
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Or run directly using `.\.venv\Scripts\python.exe`)*

### 2. Run the Application
```powershell
.\.venv\Scripts\python.exe app.py
```

### 3. Open in Your Browser
Visit:
```
http://127.0.0.1:5000
```
## System Architecture

```mermaid
flowchart TD
    A["Users<br/>Admin / Voter"]

    B["Frontend Layer<br/>HTML, CSS, JavaScript"]

    C["Backend Layer<br/>Python + Flask<br/>main.py"]

    D["Authentication Module"]
    E["Candidate Management Module"]
    F["Voting Module"]
    G["Vote Counting & Results Module"]

    H[("Database Layer<br/>SQLite")]

    I["Admin Table"]
    J["Voters Table"]
    K["Candidates Table"]
    L["Votes Table"]

    M["Version Control<br/>Git & GitHub"]

    N["Deployment<br/>Render"]

    O["Public Website<br/>Access from Laptop & Mobile"]

    A --> B
    B <-->|HTTP Request / Response| C

    C --> D
    C --> E
    C --> F
    C --> G

    D --> H
    E --> H
    F --> H
    G --> H

    H --> I
    H --> J
    H --> K
    H --> L

    C --> M
    M --> N
    N --> O
```


