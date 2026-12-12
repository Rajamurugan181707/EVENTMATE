"""
SQLite Database Connection Manager and Schema Initializer for EVENTMATE.

Creates all 11 core tables with primary keys, foreign keys, constraints,
and seeds initial demonstration data when the database is empty.
"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from typing import Optional

from flask import current_app, g
from werkzeug.security import check_password_hash, generate_password_hash


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('teacher', 'student', 'admin', 'organizer')) DEFAULT 'student',
    department TEXT DEFAULT 'Computer Science',
    phone TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS Venues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    building TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK(capacity > 0),
    facilities TEXT DEFAULT '',
    is_available INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS Events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    event_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    venue_id INTEGER,
    expected_participants INTEGER NOT NULL DEFAULT 50,
    available_budget INTEGER NOT NULL DEFAULT 5000,
    required_volunteers INTEGER NOT NULL DEFAULT 8,
    registration_deadline TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending', 'approved', 'completed', 'rejected')) DEFAULT 'pending',
    organizer_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (venue_id) REFERENCES Venues(id) ON DELETE SET NULL,
    FOREIGN KEY (organizer_id) REFERENCES Users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Registrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    confirmation_code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK(status IN ('confirmed', 'cancelled', 'attended')) DEFAULT 'confirmed',
    registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, user_id),
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Partitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    event_id INTEGER,
    partition_type TEXT NOT NULL CHECK(partition_type IN ('budget', 'volunteer', 'task', 'calculator', 'constrained')),
    input_n INTEGER NOT NULL,
    unit_value INTEGER NOT NULL DEFAULT 1,
    unrestricted_count INTEGER NOT NULL,
    constrained_count INTEGER NOT NULL,
    constraints_json TEXT DEFAULT '{}',
    chosen_partition_json TEXT NOT NULL,
    explanation TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE SET NULL,
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS VolunteerGroups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL,
    group_name TEXT NOT NULL,
    target_size INTEGER NOT NULL CHECK(target_size > 0),
    role_focus TEXT DEFAULT 'General Coordination',
    partition_id INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE,
    FOREIGN KEY (partition_id) REFERENCES Partitions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Volunteers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    event_id INTEGER NOT NULL,
    skills TEXT NOT NULL DEFAULT 'Event Coordination',
    availability TEXT NOT NULL DEFAULT 'Full Day',
    group_id INTEGER,
    status TEXT NOT NULL CHECK(status IN ('active', 'completed', 'inactive')) DEFAULT 'active',
    joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, event_id),
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE,
    FOREIGN KEY (group_id) REFERENCES VolunteerGroups(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    deadline TEXT NOT NULL,
    assigned_volunteer_id INTEGER,
    assigned_group_id INTEGER,
    priority TEXT NOT NULL CHECK(priority IN ('low', 'medium', 'high', 'urgent')) DEFAULT 'medium',
    status TEXT NOT NULL CHECK(status IN ('pending', 'in_progress', 'completed')) DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_volunteer_id) REFERENCES Volunteers(id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_group_id) REFERENCES VolunteerGroups(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL UNIQUE,
    total_budget INTEGER NOT NULL CHECK(total_budget > 0),
    unit_size INTEGER NOT NULL DEFAULT 500,
    num_categories INTEGER NOT NULL DEFAULT 5,
    min_amount INTEGER NOT NULL DEFAULT 500,
    max_amount INTEGER NOT NULL DEFAULT 2500,
    category_names_json TEXT NOT NULL DEFAULT '["Food","Decoration","Certificates","Transportation","Miscellaneous"]',
    selected_partition_json TEXT NOT NULL DEFAULT '[]',
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    budget_id INTEGER NOT NULL,
    event_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    description TEXT DEFAULT '',
    allocated_amount INTEGER NOT NULL DEFAULT 0,
    actual_amount INTEGER NOT NULL DEFAULT 0,
    recorded_by INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (budget_id) REFERENCES Budgets(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES Events(id) ON DELETE CASCADE,
    FOREIGN KEY (recorded_by) REFERENCES Users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    notif_type TEXT NOT NULL DEFAULT 'info',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS SystemSettings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS AuditLog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    user_email TEXT NOT NULL,
    user_role TEXT NOT NULL,
    action TEXT NOT NULL,
    method TEXT NOT NULL,
    path TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    details TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_created ON AuditLog(created_at);
CREATE INDEX IF NOT EXISTS idx_events_status ON Events(status);
CREATE INDEX IF NOT EXISTS idx_events_date ON Events(event_date);
CREATE INDEX IF NOT EXISTS idx_registrations_event ON Registrations(event_id);
CREATE INDEX IF NOT EXISTS idx_volunteers_event ON Volunteers(event_id);
CREATE INDEX IF NOT EXISTS idx_tasks_event ON Tasks(event_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON Notifications(user_id, is_read);
"""


def get_db() -> sqlite3.Connection:
    """Return a per-request SQLite connection with row_factory enabled."""
    if "db" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        if db_path != ":memory:":
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(e: Optional[BaseException] = None) -> None:
    """Close database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


# The sample accounts. Their passwords come from the environment, never from this file.
DEMO_ENV = {"teacher": "EVENTMATE_TEACHER_PASSWORD", "student": "EVENTMATE_STUDENT_PASSWORD"}
DEMO_EMAILS = {
    "teacher": ("teacher@eventmate.edu", "faculty@eventmate.edu"),
    "student": ("student@eventmate.edu", "vikram@eventmate.edu", "ananya@eventmate.edu", "rohan@eventmate.edu",
                "divya@eventmate.edu", "karthik@eventmate.edu", "sneha@eventmate.edu", "nikhil@eventmate.edu"),
}
_DEV_DEFAULTS = {"teacher": "Teacher@123", "student": "Student@123"}


def _demo_password(role: str) -> str:
    pw = os.environ.get(DEMO_ENV[role])
    if pw:
        return pw
    if os.environ.get("FLASK_DEBUG", "").lower() == "true":
        return _DEV_DEFAULTS[role]  # local development only
    return secrets.token_urlsafe(16)  # nobody knows it: set the env var to use the sample accounts


def demo_logins_for_display() -> dict:
    """Passwords to show on the login pages: the env value, or the dev default when FLASK_DEBUG is on. Never a guess."""
    out = {}
    for role, var in DEMO_ENV.items():
        pw = os.environ.get(var) or (_DEV_DEFAULTS[role] if os.environ.get("FLASK_DEBUG", "").lower() == "true" else None)
        if pw:
            out[role] = pw
    return out


def sync_demo_passwords(db: sqlite3.Connection) -> None:
    """Apply the env passwords to the sample accounts already in the database (only those exact emails)."""
    for role, var in DEMO_ENV.items():
        pw = os.environ.get(var)
        if not pw:
            continue
        for email in DEMO_EMAILS[role]:
            row = db.execute("SELECT id, password_hash FROM Users WHERE email = ? AND role = ?", (email, role)).fetchone()
            if row and not check_password_hash(row["password_hash"], pw):
                db.execute("UPDATE Users SET password_hash = ? WHERE id = ?", (generate_password_hash(pw), row["id"]))
    db.commit()


def init_db(seed: bool = True) -> None:
    """Create tables and optionally populate sample data if empty."""
    db = get_db()
    db.executescript(SCHEMA_SQL)
    db.commit()
    if seed:
        existing = db.execute("SELECT COUNT(*) AS cnt FROM Users").fetchone()["cnt"]
        if existing == 0:
            seed_sample_data(db)
        sync_demo_passwords(db)


def seed_sample_data(db: sqlite3.Connection) -> None:
    """Insert initial demonstration data for immediate hackathon readiness."""
    today = datetime.now().date()
    d_plus = lambda days: (today + timedelta(days=days)).isoformat()

    # 1. Users (hashed passwords only - never plaintext)
    # Primary Teacher (Full Access) + Primary Student (Limited Access) + additional sample users
    tpw, spw = generate_password_hash(_demo_password("teacher")), generate_password_hash(_demo_password("student"))
    users = [
        ("Dr. Meenakshi Raman", "teacher@eventmate.edu", tpw, "teacher", "Mathematics & Event Coordination", "9840011001"),
        ("Prof. Arjun Karthik", "faculty@eventmate.edu", tpw, "teacher", "Computer Science", "9840011002"),
        ("Priya Dharshini", "student@eventmate.edu", spw, "student", "Data Science", "9840011003"),
        ("Vikram Subramanian", "vikram@eventmate.edu", spw, "student", "Electronics & Comm", "9840011004"),
        ("Ananya Krishnan", "ananya@eventmate.edu", spw, "student", "Computer Science", "9840011005"),
        ("Rohan Venkatesh", "rohan@eventmate.edu", spw, "student", "Information Technology", "9840011006"),
        ("Divya Natarajan", "divya@eventmate.edu", spw, "student", "Mathematics", "9840011007"),
        ("Karthik Sundar", "karthik@eventmate.edu", spw, "student", "Mechanical Engg", "9840011008"),
        ("Sneha Balaji", "sneha@eventmate.edu", spw, "student", "AI & Machine Learning", "9840011009"),
        ("Nikhil Prakash", "nikhil@eventmate.edu", spw, "student", "Computer Science", "9840011010"),
    ]
    db.executemany(
        """INSERT INTO Users (full_name, email, password_hash, role, department, phone)
           VALUES (?, ?, ?, ?, ?, ?)""",
        users,
    )

    # 2. Venues
    venues = [
        ("Ramanujan Auditorium", "Main Academic Block", 500, "4K Projector, Dolby Audio, Stage Lighting, AC", 1),
        ("Kumbakonam Seminar Hall", "Mathematics Wing", 180, "Smart Board, Audio System, Video Conferencing", 1),
        ("Innovation Lab 302", "Tech Park Building", 120, "High-Speed Wi-Fi, 60 Workstations, Power Strips", 1),
        ("Open Air Amphitheatre", "Central Campus Lawn", 800, "Outdoor Stage, Floodlights, Sound Rig", 1),
        ("Campus Sports Arena", "Athletics Complex", 400, "Scoreboard, Pavilion Seating, First-Aid Bay", 1),
    ]
    db.executemany(
        """INSERT INTO Venues (name, building, capacity, facilities, is_available)
           VALUES (?, ?, ?, ?, ?)""",
        venues,
    )

    # 3. Events
    events = [
        (
            "Ramanujan National Tech Symposium 2026",
            "Annual inter-collegiate symposium featuring paper presentations, algorithmic coding duels, and mathematical modeling competitions.",
            "Symposium",
            d_plus(12),
            "09:00",
            "17:30",
            1,
            280,
            5000,
            8,
            d_plus(9),
            "approved",
            2,
        ),
        (
            "PartitionHack 24-Hour Hackathon",
            "Build real-world civic and campus tools powered by discrete mathematics, optimization, and modern web engineering.",
            "Hackathon",
            d_plus(20),
            "10:00",
            "10:00",
            3,
            120,
            10000,
            10,
            d_plus(16),
            "approved",
            2,
        ),
        (
            "Sangam Cultural Festival",
            "Evening celebration of music, classical dance, drama, and student art exhibitions across all departments.",
            "Cultural Festival",
            d_plus(28),
            "15:00",
            "21:00",
            4,
            500,
            15000,
            12,
            d_plus(24),
            "approved",
            2,
        ),
        (
            "Hands-On Python & Number Theory Workshop",
            "Interactive workshop exploring Euler generating functions, dynamic programming, and Ramanujan partition identities.",
            "Workshop",
            d_plus(7),
            "13:30",
            "16:30",
            2,
            100,
            3000,
            6,
            d_plus(5),
            "approved",
            2,
        ),
        (
            "Inter-Department Cricket & Athletics Cup",
            "Two-day sports tournament uniting 8 engineering and science departments.",
            "Sports Event",
            d_plus(35),
            "08:00",
            "18:00",
            5,
            300,
            8000,
            9,
            d_plus(30),
            "pending",
            2,
        ),
    ]
    db.executemany(
        """INSERT INTO Events (
            title, description, category, event_date, start_time, end_time,
            venue_id, expected_participants, available_budget, required_volunteers,
            registration_deadline, status, organizer_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        events,
    )

    # 4. Sample Partitions saved in DB
    partitions = [
        (
            2,
            1,
            "budget",
            10,
            500,
            42,
            7,
            json.dumps({"num_parts": 5, "min_part": 1, "max_part": 4}),
            json.dumps([3, 2, 2, 2, 1]),
            "n = 10 units (₹500/unit = ₹5,000). Balanced 5-category allocation: ₹1,500 + ₹1,000 + ₹1,000 + ₹1,000 + ₹500.",
        ),
        (
            2,
            1,
            "volunteer",
            8,
            1,
            22,
            5,
            json.dumps({"min_part": 2, "max_part": 4, "min_parts": 2, "max_parts": 4}),
            json.dumps([3, 3, 2]),
            "8 volunteers partitioned into 3 balanced teams (3 + 3 + 2) from p(8) = 22 total unrestricted partitions.",
        ),
        (
            2,
            2,
            "budget",
            20,
            500,
            627,
            18,
            json.dumps({"num_parts": 5, "min_part": 2, "max_part": 7}),
            json.dumps([6, 5, 4, 3, 2]),
            "n = 20 units (₹500/unit = ₹10,000). Priority-weighted hackathon budget across 5 categories.",
        ),
        (
            2,
            1,
            "task",
            6,
            1,
            11,
            3,
            json.dumps({"num_parts": 3, "min_part": 1, "max_part": 3}),
            json.dumps([2, 2, 2]),
            "6 core symposium tasks evenly distributed as 2 + 2 + 2 across 3 volunteer teams.",
        ),
    ]
    db.executemany(
        """INSERT INTO Partitions (
            user_id, event_id, partition_type, input_n, unit_value,
            unrestricted_count, constrained_count, constraints_json,
            chosen_partition_json, explanation
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        partitions,
    )

    # 5. Budgets & Expenses
    budgets = [
        (
            1,
            5000,
            500,
            5,
            500,
            2000,
            json.dumps(["Food", "Decoration", "Certificates", "Transportation", "Miscellaneous"]),
            json.dumps([1500, 1000, 1000, 1000, 500]),
            "Selected balanced Ramanujan partition [3, 2, 2, 2, 1] × ₹500.",
        ),
        (
            2,
            10000,
            500,
            5,
            1000,
            3500,
            json.dumps(["Food & Snacks", "Prizes & Swag", "Certificates", "Cloud & Wi-Fi", "Miscellaneous"]),
            json.dumps([3000, 2500, 2000, 1500, 1000]),
            "Selected priority-weighted partition [6, 5, 4, 3, 2] × ₹500.",
        ),
        (
            3,
            15000,
            1000,
            5,
            1000,
            5000,
            json.dumps(["Stage & Lighting", "Refreshments", "Decoration", "Artist Honorarium", "Miscellaneous"]),
            json.dumps([5000, 4000, 3000, 2000, 1000]),
            "Selected partition [5, 4, 3, 2, 1] × ₹1,000.",
        ),
    ]
    db.executemany(
        """INSERT INTO Budgets (
            event_id, total_budget, unit_size, num_categories, min_amount, max_amount,
            category_names_json, selected_partition_json, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        budgets,
    )

    expenses = [
        (1, 1, "Food", "Speaker & student lunch boxes", 1500, 1250, 2),
        (1, 1, "Decoration", "Stage banner & welcome standees", 1000, 850, 2),
        (1, 1, "Certificates", "Printed merit & participation certificates", 1000, 900, 2),
        (1, 1, "Transportation", "Chief guest cab pickup", 1000, 600, 2),
        (1, 1, "Miscellaneous", "Markers, badges, lanyards", 500, 320, 2),
        (2, 2, "Food & Snacks", "Midnight pizza & coffee refills", 3000, 2200, 2),
        (2, 2, "Prizes & Swag", "Winner trophies & stickers", 2500, 1800, 2),
        (2, 2, "Certificates", "Digital & printed hackathon kits", 2000, 1200, 2),
        (2, 2, "Cloud & Wi-Fi", "Backup 5G router & server credits", 1500, 1100, 2),
        (2, 2, "Miscellaneous", "Extension cords & whiteboards", 1000, 450, 2),
    ]
    db.executemany(
        """INSERT INTO Expenses (budget_id, event_id, category, description, allocated_amount, actual_amount, recorded_by)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        expenses,
    )

    # 6. Volunteer Groups (from partition 3 + 3 + 2 for Event 1)
    groups = [
        (1, "Team Alpha (Registration & Hospitality)", 3, "Check-in Desk & Guest Reception", 2),
        (1, "Team Beta (Stage & Technical AV)", 3, "Projector, Microphones & Timing", 2),
        (1, "Team Gamma (Logistics & Catering)", 2, "Refreshments & Certificate Desk", 2),
        (2, "Hackathon Mentors & Ops", 4, "Team Onboarding & Power Setup", None),
        (2, "Hackathon Judging Support", 3, "Demo Queue & Scoring", None),
    ]
    db.executemany(
        """INSERT INTO VolunteerGroups (event_id, group_name, target_size, role_focus, partition_id)
           VALUES (?, ?, ?, ?, ?)""",
        groups,
    )

    # 7. Volunteers (8 volunteers for Event 1 + 4 for Event 2)
    volunteers = [
        (3, 1, "Public Speaking, Registration Desk", "Full Day", 1, "active"),
        (4, 1, "Audio/Visual Setup, Networking", "Full Day", 2, "active"),
        (5, 1, "Design, Social Media, Anchoring", "Full Day", 1, "active"),
        (6, 1, "Python, Judging Coordination", "Morning & Afternoon", 2, "active"),
        (7, 1, "Mathematics Quiz Master, Hospitality", "Full Day", 1, "active"),
        (8, 1, "Logistics, Stage Setup", "Full Day", 3, "active"),
        (9, 1, "Technical Support, Live Streaming", "Full Day", 2, "active"),
        (10, 1, "Catering Coordination, Inventory", "Afternoon", 3, "active"),
        (3, 2, "Mentoring, Flask & Python", "Overnight", 4, "active"),
        (4, 2, "Hardware & Wi-Fi Ops", "Overnight", 4, "active"),
        (5, 2, "Photography & Reporting", "Day 1 & 2", 5, "active"),
        (6, 2, "Judging Portal Support", "Day 2", 5, "active"),
    ]
    db.executemany(
        """INSERT INTO Volunteers (user_id, event_id, skills, availability, group_id, status)
           VALUES (?, ?, ?, ?, ?, ?)""",
        volunteers,
    )

    # 8. Registrations
    regs = [
        (1, 3, "EVTM-1001-PRIY", "confirmed"),
        (1, 4, "EVTM-1002-VIKR", "confirmed"),
        (1, 5, "EVTM-1003-ANAN", "confirmed"),
        (1, 6, "EVTM-1004-ROHA", "confirmed"),
        (1, 7, "EVTM-1005-DIVY", "confirmed"),
        (2, 3, "EVTM-2001-PRIY", "confirmed"),
        (2, 5, "EVTM-2002-ANAN", "confirmed"),
        (2, 8, "EVTM-2003-KART", "confirmed"),
        (2, 9, "EVTM-2004-SNEH", "confirmed"),
        (3, 3, "EVTM-3001-PRIY", "confirmed"),
        (4, 3, "EVTM-4001-PRIY", "confirmed"),
        (4, 7, "EVTM-4002-DIVY", "confirmed"),
    ]
    db.executemany(
        """INSERT INTO Registrations (event_id, user_id, confirmation_code, status)
           VALUES (?, ?, ?, ?)""",
        regs,
    )

    # 9. Tasks
    tasks = [
        (1, "Print Participant ID Badges & Lanyards", "Prepare 280 lanyards sorted by college code.", d_plus(8), 1, 1, "high", "completed", datetime.now().isoformat()),
        (1, "Configure Auditorium Projector & Sound Check", "Verify HDMI adapters, lapel mics, and podium timer.", d_plus(10), 2, 2, "urgent", "in_progress", None),
        (1, "Confirm Catering Menu & Water Dispensers", "Finalize vegetarian & snack count with campus canteen.", d_plus(9), 6, 3, "high", "completed", datetime.now().isoformat()),
        (1, "Design & Print Ramanujan Merit Certificates", "Proofread speaker signatures and participant slots.", d_plus(11), 3, 1, "medium", "pending", None),
        (1, "Set Up Coding Judge Test Cases", "Upload 5 partition algorithm problems on lab portal.", d_plus(10), 4, 2, "high", "pending", None),
        (1, "Arrange Chief Guest Airport/Station Pickup", "Share cab driver details with reception team.", d_plus(11), 8, 3, "medium", "pending", None),
        (2, "Provision High-Speed Wi-Fi & Power Strips", "Test 120 concurrent connections in Innovation Lab 302.", d_plus(18), 10, 4, "urgent", "in_progress", None),
        (2, "Publish Hackathon Problem Statements", "Finalize judging rubric emphasizing mathematical rigor.", d_plus(17), 9, 4, "high", "completed", datetime.now().isoformat()),
        (4, "Prepare Jupyter Notebooks for Partition Demo", "Verify p(1)..p(50) DP notebooks for students.", d_plus(5), None, None, "medium", "completed", datetime.now().isoformat()),
    ]
    db.executemany(
        """INSERT INTO Tasks (
            event_id, title, description, deadline, assigned_volunteer_id,
            assigned_group_id, priority, status, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        tasks,
    )

    # 10. Notifications
    notifs = [
        (1, "Event Pending Approval", "Inter-Department Cricket & Athletics Cup awaits Admin approval.", "warning", 0),
        (1, "Ramanujan Partition Saved", "Organizer saved a balanced 5-category budget partition for Tech Symposium.", "info", 0),
        (2, "Symposium Approved!", "Ramanujan National Tech Symposium 2026 has been approved by Admin.", "success", 0),
        (2, "8 Volunteers Ready", "All 8 required volunteers have joined and been assigned via 3 + 3 + 2 partition.", "info", 0),
        (3, "Registration Confirmed", "Your seat for Ramanujan National Tech Symposium 2026 is confirmed (EVTM-1001-PRIY).", "success", 0),
        (3, "Volunteer Team Assigned", "You are assigned to Team Alpha (Registration & Hospitality) under partition 3 + 3 + 2.", "info", 0),
    ]
    db.executemany(
        """INSERT INTO Notifications (user_id, title, message, notif_type, is_read)
           VALUES (?, ?, ?, ?, ?)""",
        notifs,
    )

    # 11. System Settings
    settings = [
        ("institution_name", "Ramanujan Institute of Technology"),
        ("default_currency", "INR (₹)"),
        ("default_budget_unit", "500"),
        ("auto_approve_workshops", "false"),
        ("max_visualizer_n", "60"),
    ]
    db.executemany(
        "INSERT OR REPLACE INTO SystemSettings (setting_key, setting_value) VALUES (?, ?)",
        settings,
    )

    db.commit()
