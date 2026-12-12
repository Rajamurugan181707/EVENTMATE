"""
Data Access Layer (Models & Queries) for EVENTMATE.

Provides clean, modular database functions connecting every module
(Users, Events, Registrations, Volunteers, VolunteerGroups, Tasks,
Budgets, Expenses, Partitions, Notifications, Venues) to SQLite.
"""

from __future__ import annotations

import json
import secrets
import string
from datetime import datetime
from typing import Any, Dict, List, Optional

from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db


# ---------------------------------------------------------------------------
# USERS & AUTH
# ---------------------------------------------------------------------------

def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    row = get_db().execute("SELECT * FROM Users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    row = get_db().execute(
        "SELECT * FROM Users WHERE LOWER(email) = LOWER(?)", (email.strip(),)
    ).fetchone()
    return dict(row) if row else None


def create_user(
    full_name: str,
    email: str,
    password: str,
    role: str = "student",
    department: str = "Computer Science",
    phone: str = "",
) -> int:
    db = get_db()
    pw_hash = generate_password_hash(password)
    cur = db.execute(
        """INSERT INTO Users (full_name, email, password_hash, role, department, phone)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (full_name.strip(), email.strip().lower(), pw_hash, role, department.strip(), phone.strip()),
    )
    db.commit()
    return cur.lastrowid


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    user = get_user_by_email(email)
    if not user or not user["is_active"]:
        return None
    if check_password_hash(user["password_hash"], password):
        return user
    return None


def list_all_users() -> List[Dict[str, Any]]:
    rows = get_db().execute(
        "SELECT id, full_name, email, role, department, phone, is_active, created_at FROM Users ORDER BY created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def update_user_role_or_status(user_id: int, role: Optional[str] = None, is_active: Optional[int] = None) -> None:
    db = get_db()
    if role is not None:
        db.execute("UPDATE Users SET role = ? WHERE id = ?", (role, user_id))
    if is_active is not None:
        db.execute("UPDATE Users SET is_active = ? WHERE id = ?", (is_active, user_id))
    db.commit()


def update_user_profile(user_id: int, full_name: str, department: str, phone: str) -> None:
    db = get_db()
    db.execute(
        "UPDATE Users SET full_name = ?, department = ?, phone = ? WHERE id = ?",
        (full_name.strip(), department.strip(), phone.strip(), user_id),
    )
    db.commit()


def update_user_password(user_id: int, new_password: str) -> None:
    db = get_db()
    db.execute(
        "UPDATE Users SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_password), user_id),
    )
    db.commit()


# ---------------------------------------------------------------------------
# VENUES
# ---------------------------------------------------------------------------

def list_venues() -> List[Dict[str, Any]]:
    rows = get_db().execute(
        """SELECT v.*, COUNT(e.id) AS scheduled_events
           FROM Venues v
           LEFT JOIN Events e ON e.venue_id = v.id AND e.status != 'rejected'
           GROUP BY v.id
           ORDER BY v.name ASC"""
    ).fetchall()
    return [dict(r) for r in rows]


def create_venue(name: str, building: str, capacity: int, facilities: str) -> int:
    db = get_db()
    cur = db.execute(
        "INSERT INTO Venues (name, building, capacity, facilities) VALUES (?, ?, ?, ?)",
        (name.strip(), building.strip(), capacity, facilities.strip()),
    )
    db.commit()
    return cur.lastrowid


def toggle_venue_availability(venue_id: int) -> None:
    db = get_db()
    db.execute("UPDATE Venues SET is_available = CASE WHEN is_available = 1 THEN 0 ELSE 1 END WHERE id = ?", (venue_id,))
    db.commit()


# ---------------------------------------------------------------------------
# EVENTS & REGISTRATIONS
# ---------------------------------------------------------------------------

def list_events(
    search: str = "",
    category: str = "",
    status: str = "",
    include_all: bool = True,
) -> List[Dict[str, Any]]:
    sql = """
        SELECT e.*,
               v.name AS venue_name,
               v.building AS venue_building,
               u.full_name AS organizer_name,
               (SELECT COUNT(*) FROM Registrations r WHERE r.event_id = e.id AND r.status != 'cancelled') AS registered_count,
               (SELECT COUNT(*) FROM Volunteers vol WHERE vol.event_id = e.id AND vol.status = 'active') AS volunteer_count,
               (SELECT COUNT(*) FROM Tasks t WHERE t.event_id = e.id) AS total_tasks,
               (SELECT COUNT(*) FROM Tasks t WHERE t.event_id = e.id AND t.status = 'completed') AS completed_tasks,
               (SELECT COALESCE(SUM(ex.actual_amount), 0) FROM Expenses ex WHERE ex.event_id = e.id) AS spent_budget
        FROM Events e
        LEFT JOIN Venues v ON v.id = e.venue_id
        LEFT JOIN Users u ON u.id = e.organizer_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if not include_all:
        sql += " AND e.status IN ('approved', 'completed')"
    if search:
        sql += " AND (LOWER(e.title) LIKE ? OR LOWER(e.description) LIKE ? OR LOWER(e.category) LIKE ?)"
        term = f"%{search.lower().strip()}%"
        params.extend([term, term, term])
    if category and category != "all":
        sql += " AND e.category = ?"
        params.append(category)
    if status and status != "all":
        sql += " AND e.status = ?"
        params.append(status)

    sql += " ORDER BY e.event_date ASC"
    rows = get_db().execute(sql, params).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        total_t = item["total_tasks"] or 0
        comp_t = item["completed_tasks"] or 0
        item["progress_pct"] = round((comp_t / total_t) * 100) if total_t > 0 else 0
        result.append(item)
    return result


def get_event_by_id(event_id: int) -> Optional[Dict[str, Any]]:
    row = get_db().execute(
        """SELECT e.*,
                  v.name AS venue_name, v.building AS venue_building, v.capacity AS venue_capacity,
                  u.full_name AS organizer_name, u.email AS organizer_email,
                  (SELECT COUNT(*) FROM Registrations r WHERE r.event_id = e.id AND r.status != 'cancelled') AS registered_count,
                  (SELECT COUNT(*) FROM Volunteers vol WHERE vol.event_id = e.id AND vol.status = 'active') AS volunteer_count,
                  (SELECT COUNT(*) FROM Tasks t WHERE t.event_id = e.id) AS total_tasks,
                  (SELECT COUNT(*) FROM Tasks t WHERE t.event_id = e.id AND t.status = 'completed') AS completed_tasks,
                  (SELECT COALESCE(SUM(ex.actual_amount), 0) FROM Expenses ex WHERE ex.event_id = e.id) AS spent_budget
           FROM Events e
           LEFT JOIN Venues v ON v.id = e.venue_id
           LEFT JOIN Users u ON u.id = e.organizer_id
           WHERE e.id = ?""",
        (event_id,),
    ).fetchone()
    if not row:
        return None
    item = dict(row)
    total_t = item["total_tasks"] or 0
    comp_t = item["completed_tasks"] or 0
    item["progress_pct"] = round((comp_t / total_t) * 100) if total_t > 0 else 0
    return item


def create_event(data: Dict[str, Any], organizer_id: int, auto_approve: bool = False) -> int:
    db = get_db()
    status = "approved" if auto_approve else "pending"
    cur = db.execute(
        """INSERT INTO Events (
            title, description, category, event_date, start_time, end_time,
            venue_id, expected_participants, available_budget, required_volunteers,
            registration_deadline, status, organizer_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            data["title"].strip(),
            data["description"].strip(),
            data["category"].strip(),
            data["event_date"],
            data["start_time"],
            data["end_time"],
            int(data["venue_id"]) if data.get("venue_id") else None,
            int(data["expected_participants"]),
            int(data["available_budget"]),
            int(data["required_volunteers"]),
            data["registration_deadline"],
            status,
            organizer_id,
        ),
    )
    event_id = cur.lastrowid
    db.commit()
    return event_id


def update_event_status(event_id: int, status: str) -> None:
    db = get_db()
    db.execute("UPDATE Events SET status = ? WHERE id = ?", (status, event_id))
    db.commit()


def register_for_event(event_id: int, user_id: int) -> Dict[str, Any]:
    db = get_db()
    existing = db.execute(
        "SELECT * FROM Registrations WHERE event_id = ? AND user_id = ?",
        (event_id, user_id),
    ).fetchone()
    if existing:
        if existing["status"] == "cancelled":
            db.execute("UPDATE Registrations SET status = 'confirmed' WHERE id = ?", (existing["id"],))
            db.commit()
        return {"already_registered": existing["status"] != "cancelled", "confirmation_code": existing["confirmation_code"]}

    suffix = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4))
    code = f"EVTM-{event_id:02d}{user_id:02d}-{suffix}"
    db.execute(
        "INSERT INTO Registrations (event_id, user_id, confirmation_code, status) VALUES (?, ?, ?, 'confirmed')",
        (event_id, user_id, code),
    )
    db.commit()
    return {"already_registered": False, "confirmation_code": code}


def get_event_participants(event_id: int) -> List[Dict[str, Any]]:
    rows = get_db().execute(
        """SELECT r.*, u.full_name, u.email, u.department, u.phone
           FROM Registrations r
           JOIN Users u ON u.id = r.user_id
           WHERE r.event_id = ? AND r.status != 'cancelled'
           ORDER BY r.registered_at DESC""",
        (event_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_user_registrations(user_id: int) -> List[Dict[str, Any]]:
    rows = get_db().execute(
        """SELECT r.*, e.title AS event_title, e.event_date, e.start_time, e.category, v.name AS venue_name
           FROM Registrations r
           JOIN Events e ON e.id = r.event_id
           LEFT JOIN Venues v ON v.id = e.venue_id
           WHERE r.user_id = ? AND r.status != 'cancelled'
           ORDER BY e.event_date ASC""",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# VOLUNTEERS & VOLUNTEER GROUPS
# ---------------------------------------------------------------------------

def register_volunteer(user_id: int, event_id: int, skills: str, availability: str) -> int:
    db = get_db()
    existing = db.execute(
        "SELECT id FROM Volunteers WHERE user_id = ? AND event_id = ?",
        (user_id, event_id),
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE Volunteers SET skills = ?, availability = ?, status = 'active' WHERE id = ?",
            (skills.strip(), availability.strip(), existing["id"]),
        )
        db.commit()
        return existing["id"]

    cur = db.execute(
        """INSERT INTO Volunteers (user_id, event_id, skills, availability, status)
           VALUES (?, ?, ?, ?, 'active')""",
        (user_id, event_id, skills.strip(), availability.strip()),
    )
    db.commit()
    return cur.lastrowid


def list_volunteers(event_id: Optional[int] = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT vol.*, u.full_name, u.email, u.department, u.phone,
               e.title AS event_title,
               vg.group_name AS group_name
        FROM Volunteers vol
        JOIN Users u ON u.id = vol.user_id
        JOIN Events e ON e.id = vol.event_id
        LEFT JOIN VolunteerGroups vg ON vg.id = vol.group_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if event_id:
        sql += " AND vol.event_id = ?"
        params.append(event_id)
    sql += " ORDER BY e.event_date ASC, vol.joined_at DESC"
    rows = get_db().execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def list_volunteer_groups(event_id: Optional[int] = None) -> List[Dict[str, Any]]:
    sql = """
        SELECT vg.*, e.title AS event_title,
               (SELECT COUNT(*) FROM Volunteers v WHERE v.group_id = vg.id AND v.status = 'active') AS assigned_count
        FROM VolunteerGroups vg
        JOIN Events e ON e.id = vg.event_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if event_id:
        sql += " AND vg.event_id = ?"
        params.append(event_id)
    sql += " ORDER BY vg.id ASC"
    rows = get_db().execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def apply_volunteer_partition_groups(
    event_id: int,
    partition_parts: List[int],
    partition_id: Optional[int] = None,
    role_names: Optional[List[str]] = None,
) -> List[int]:
    """
    Create VolunteerGroups directly from a selected Ramanujan integer partition
    and automatically assign existing event volunteers to fill those groups.
    """
    db = get_db()
    # Unassign existing volunteers of this event from old groups and clear old groups
    db.execute("UPDATE Volunteers SET group_id = NULL WHERE event_id = ?", (event_id,))
    db.execute("DELETE FROM VolunteerGroups WHERE event_id = ?", (event_id,))

    default_roles = [
        "Registration & Reception",
        "Stage & Technical AV",
        "Logistics & Catering",
        "Hospitality & Guidance",
        "Media & Documentation",
        "Security & Crowd Flow",
        "Judging & Scoring Desk",
        "Certificates & Kit Desk",
    ]

    created_group_ids = []
    for idx, size in enumerate(partition_parts):
        label = chr(65 + (idx % 26))
        role_focus = (
            role_names[idx]
            if (role_names and idx < len(role_names) and role_names[idx].strip())
            else default_roles[idx % len(default_roles)]
        )
        group_name = f"Team {label} ({role_focus})"
        cur = db.execute(
            """INSERT INTO VolunteerGroups (event_id, group_name, target_size, role_focus, partition_id)
               VALUES (?, ?, ?, ?, ?)""",
            (event_id, group_name, int(size), role_focus, partition_id),
        )
        created_group_ids.append((cur.lastrowid, int(size)))

    # Distribute available active volunteers across newly formed groups
    volunteers = db.execute(
        "SELECT id FROM Volunteers WHERE event_id = ? AND status = 'active' ORDER BY id ASC",
        (event_id,),
    ).fetchall()
    v_idx = 0
    for gid, cap in created_group_ids:
        for _ in range(cap):
            if v_idx >= len(volunteers):
                break
            db.execute(
                "UPDATE Volunteers SET group_id = ? WHERE id = ?",
                (gid, volunteers[v_idx]["id"]),
            )
            v_idx += 1

    db.commit()
    return [g[0] for g in created_group_ids]


def assign_volunteer_to_group(volunteer_id: int, group_id: Optional[int]) -> None:
    db = get_db()
    db.execute("UPDATE Volunteers SET group_id = ? WHERE id = ?", (group_id, volunteer_id))
    db.commit()


# ---------------------------------------------------------------------------
# TASKS
# ---------------------------------------------------------------------------

def list_tasks(event_id: Optional[int] = None, status: str = "") -> List[Dict[str, Any]]:
    sql = """
        SELECT t.*,
               e.title AS event_title,
               vg.group_name AS group_name,
               u.full_name AS volunteer_name
        FROM Tasks t
        JOIN Events e ON e.id = t.event_id
        LEFT JOIN VolunteerGroups vg ON vg.id = t.assigned_group_id
        LEFT JOIN Volunteers vol ON vol.id = t.assigned_volunteer_id
        LEFT JOIN Users u ON u.id = vol.user_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if event_id:
        sql += " AND t.event_id = ?"
        params.append(event_id)
    if status and status != "all":
        sql += " AND t.status = ?"
        params.append(status)
    sql += " ORDER BY CASE t.status WHEN 'completed' THEN 2 ELSE 1 END, t.deadline ASC"
    rows = get_db().execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def create_task(
    event_id: int,
    title: str,
    description: str,
    deadline: str,
    priority: str = "medium",
    assigned_volunteer_id: Optional[int] = None,
    assigned_group_id: Optional[int] = None,
) -> int:
    db = get_db()
    cur = db.execute(
        """INSERT INTO Tasks (
            event_id, title, description, deadline, assigned_volunteer_id,
            assigned_group_id, priority, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')""",
        (
            event_id,
            title.strip(),
            description.strip(),
            deadline,
            assigned_volunteer_id or None,
            assigned_group_id or None,
            priority,
        ),
    )
    db.commit()
    return cur.lastrowid


def update_task_status(task_id: int, status: str) -> None:
    db = get_db()
    completed_at = datetime.now().isoformat() if status == "completed" else None
    db.execute(
        "UPDATE Tasks SET status = ?, completed_at = ? WHERE id = ?",
        (status, completed_at, task_id),
    )
    db.commit()


def apply_task_partition_to_groups(event_id: int, partition_parts: List[int]) -> int:
    """
    Distribute an event's tasks across its VolunteerGroups according to a chosen
    integer partition (e.g., [3, 2, 1]). Returns number of tasks updated.
    """
    db = get_db()
    tasks = db.execute(
        "SELECT id FROM Tasks WHERE event_id = ? ORDER BY CASE priority WHEN 'urgent' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END, id ASC",
        (event_id,),
    ).fetchall()
    groups = db.execute(
        "SELECT id FROM VolunteerGroups WHERE event_id = ? ORDER BY id ASC",
        (event_id,),
    ).fetchall()

    if not groups:
        # Auto-create teams if event has no groups yet
        for idx, _ in enumerate(partition_parts):
            cur = db.execute(
                "INSERT INTO VolunteerGroups (event_id, group_name, target_size, role_focus) VALUES (?, ?, ?, ?)",
                (event_id, f"Task Team {chr(65 + (idx % 26))}", 2, "Task Execution"),
            )
        db.commit()
        groups = db.execute(
            "SELECT id FROM VolunteerGroups WHERE event_id = ? ORDER BY id ASC",
            (event_id,),
        ).fetchall()

    t_idx = 0
    updated = 0
    for g_idx, batch_size in enumerate(partition_parts):
        group_id = groups[g_idx % len(groups)]["id"]
        for _ in range(batch_size):
            if t_idx >= len(tasks):
                break
            db.execute(
                "UPDATE Tasks SET assigned_group_id = ? WHERE id = ?",
                (group_id, tasks[t_idx]["id"]),
            )
            t_idx += 1
            updated += 1
    db.commit()
    return updated


# ---------------------------------------------------------------------------
# BUDGETS & EXPENSES
# ---------------------------------------------------------------------------

def get_event_budget(event_id: int) -> Optional[Dict[str, Any]]:
    row = get_db().execute("SELECT * FROM Budgets WHERE event_id = ?", (event_id,)).fetchone()
    if not row:
        return None
    b = dict(row)
    b["categories"] = json.loads(b["category_names_json"] or "[]")
    b["selected_partition"] = json.loads(b["selected_partition_json"] or "[]")
    return b


def get_event_expenses(event_id: int) -> List[Dict[str, Any]]:
    rows = get_db().execute(
        """SELECT ex.*, u.full_name AS recorder_name
           FROM Expenses ex
           LEFT JOIN Users u ON u.id = ex.recorded_by
           WHERE ex.event_id = ?
           ORDER BY ex.id ASC""",
        (event_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def save_budget_allocation(
    event_id: int,
    total_budget: int,
    unit_size: int,
    categories: List[str],
    amounts: List[int],
    min_amount: int,
    max_amount: int,
    notes: str,
    user_id: int,
) -> int:
    """Save or update an event's chosen budget partition and synchronize expense allocations."""
    db = get_db()
    existing = db.execute("SELECT id FROM Budgets WHERE event_id = ?", (event_id,)).fetchone()
    cats_json = json.dumps(categories)
    parts_json = json.dumps(amounts)

    if existing:
        budget_id = existing["id"]
        db.execute(
            """UPDATE Budgets
               SET total_budget = ?, unit_size = ?, num_categories = ?,
                   min_amount = ?, max_amount = ?, category_names_json = ?,
                   selected_partition_json = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (total_budget, unit_size, len(categories), min_amount, max_amount, cats_json, parts_json, notes, budget_id),
        )
    else:
        cur = db.execute(
            """INSERT INTO Budgets (
                event_id, total_budget, unit_size, num_categories,
                min_amount, max_amount, category_names_json, selected_partition_json, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_id, total_budget, unit_size, len(categories), min_amount, max_amount, cats_json, parts_json, notes),
        )
        budget_id = cur.lastrowid

    # Update event's available_budget to stay synchronized
    db.execute("UPDATE Events SET available_budget = ? WHERE id = ?", (total_budget, event_id))

    # Preserve existing actual spend per category where matching, otherwise initialize allocated rows
    old_actuals = {
        r["category"]: r["actual_amount"]
        for r in db.execute("SELECT category, actual_amount FROM Expenses WHERE event_id = ?", (event_id,)).fetchall()
    }
    db.execute("DELETE FROM Expenses WHERE event_id = ?", (event_id,))
    for cat, amt in zip(categories, amounts):
        db.execute(
            """INSERT INTO Expenses (budget_id, event_id, category, description, allocated_amount, actual_amount, recorded_by)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                budget_id,
                event_id,
                cat,
                f"Ramanujan partitioned allocation for {cat}",
                int(amt),
                int(old_actuals.get(cat, 0)),
                user_id,
            ),
        )
    db.commit()
    return budget_id


def record_expense_spend(expense_id: int, actual_amount: int, description: str, user_id: int) -> None:
    db = get_db()
    db.execute(
        "UPDATE Expenses SET actual_amount = ?, description = ?, recorded_by = ? WHERE id = ?",
        (actual_amount, description.strip(), user_id, expense_id),
    )
    db.commit()


# ---------------------------------------------------------------------------
# PARTITIONS HISTORY & ANALYTICS
# ---------------------------------------------------------------------------

def save_partition_record(
    user_id: Optional[int],
    event_id: Optional[int],
    partition_type: str,
    input_n: int,
    unit_value: int,
    unrestricted_count: int,
    constrained_count: int,
    constraints: Dict[str, Any],
    chosen_partition: List[int],
    explanation: str,
) -> int:
    db = get_db()
    cur = db.execute(
        """INSERT INTO Partitions (
            user_id, event_id, partition_type, input_n, unit_value,
            unrestricted_count, constrained_count, constraints_json,
            chosen_partition_json, explanation
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            event_id,
            partition_type,
            input_n,
            unit_value,
            unrestricted_count,
            constrained_count,
            json.dumps(constraints),
            json.dumps(chosen_partition),
            explanation,
        ),
    )
    db.commit()
    return cur.lastrowid


def list_saved_partitions(user_id: Optional[int] = None, limit: int = 20) -> List[Dict[str, Any]]:
    sql = """
        SELECT p.*, e.title AS event_title, u.full_name AS user_name
        FROM Partitions p
        LEFT JOIN Events e ON e.id = p.event_id
        LEFT JOIN Users u ON u.id = p.user_id
        WHERE 1 = 1
    """
    params: List[Any] = []
    if user_id:
        sql += " AND p.user_id = ?"
        params.append(user_id)
    sql += " ORDER BY p.created_at DESC LIMIT ?"
    params.append(limit)
    rows = get_db().execute(sql, params).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["chosen_partition"] = json.loads(item["chosen_partition_json"] or "[]")
        item["constraints"] = json.loads(item["constraints_json"] or "{}")
        out.append(item)
    return out


# ---------------------------------------------------------------------------
# NOTIFICATIONS
# ---------------------------------------------------------------------------

def create_notification(user_id: int, title: str, message: str, notif_type: str = "info") -> int:
    db = get_db()
    cur = db.execute(
        "INSERT INTO Notifications (user_id, title, message, notif_type) VALUES (?, ?, ?, ?)",
        (user_id, title.strip(), message.strip(), notif_type),
    )
    db.commit()
    return cur.lastrowid


def is_teacher_role(role: str) -> bool:
    """Teachers (plus legacy admin/organizer roles) have full access."""
    return role in ("teacher", "admin", "organizer")


def get_student_tasks(user_id: int, event_id: Optional[int] = None, status: str = "") -> List[Dict[str, Any]]:
    """Return only tasks assigned directly to a student volunteer or their volunteer group."""
    sql = """
        SELECT DISTINCT t.*,
               e.title AS event_title,
               vg.group_name AS group_name,
               u.full_name AS volunteer_name
        FROM Tasks t
        JOIN Events e ON e.id = t.event_id
        LEFT JOIN VolunteerGroups vg ON vg.id = t.assigned_group_id
        LEFT JOIN Volunteers vol ON vol.id = t.assigned_volunteer_id
        LEFT JOIN Users u ON u.id = vol.user_id
        WHERE (
            t.assigned_volunteer_id IN (SELECT id FROM Volunteers WHERE user_id = ?)
            OR t.assigned_group_id IN (SELECT group_id FROM Volunteers WHERE user_id = ? AND group_id IS NOT NULL)
        )
    """
    params: List[Any] = [user_id, user_id]
    if event_id:
        sql += " AND t.event_id = ?"
        params.append(event_id)
    if status and status != "all":
        sql += " AND t.status = ?"
        params.append(status)
    sql += " ORDER BY CASE t.status WHEN 'completed' THEN 2 ELSE 1 END, t.deadline ASC"
    rows = get_db().execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def broadcast_notification(title: str, message: str, notif_type: str = "info", role_filter: str = "all") -> int:
    db = get_db()
    if role_filter == "teacher":
        users = db.execute("SELECT id FROM Users WHERE is_active = 1 AND role IN ('teacher', 'admin', 'organizer')").fetchall()
    elif role_filter and role_filter != "all":
        users = db.execute("SELECT id FROM Users WHERE is_active = 1 AND role = ?", (role_filter,)).fetchall()
    else:
        users = db.execute("SELECT id FROM Users WHERE is_active = 1").fetchall()
    for u in users:
        db.execute(
            "INSERT INTO Notifications (user_id, title, message, notif_type) VALUES (?, ?, ?, ?)",
            (u["id"], title.strip(), message.strip(), notif_type),
        )
    db.commit()
    return len(users)


def list_user_notifications(user_id: int, limit: int = 30) -> List[Dict[str, Any]]:
    rows = get_db().execute(
        "SELECT * FROM Notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def unread_notification_count(user_id: int) -> int:
    row = get_db().execute(
        "SELECT COUNT(*) AS cnt FROM Notifications WHERE user_id = ? AND is_read = 0",
        (user_id,),
    ).fetchone()
    return row["cnt"] if row else 0


def mark_notifications_read(user_id: int, notif_id: Optional[int] = None) -> None:
    db = get_db()
    if notif_id:
        db.execute("UPDATE Notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (notif_id, user_id))
    else:
        db.execute("UPDATE Notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
    db.commit()


# ---------------------------------------------------------------------------
# DASHBOARD & SYSTEM SETTINGS
# ---------------------------------------------------------------------------

def get_dashboard_stats() -> Dict[str, Any]:
    """Compute live, database-driven KPIs and chart datasets (zero hardcoded numbers)."""
    db = get_db()
    today = datetime.now().date().isoformat()

    total_events = db.execute("SELECT COUNT(*) AS c FROM Events").fetchone()["c"]
    upcoming_events = db.execute(
        "SELECT COUNT(*) AS c FROM Events WHERE event_date >= ? AND status IN ('approved', 'pending')",
        (today,),
    ).fetchone()["c"]
    approved_events = db.execute("SELECT COUNT(*) AS c FROM Events WHERE status = 'approved'").fetchone()["c"]
    pending_events = db.execute("SELECT COUNT(*) AS c FROM Events WHERE status = 'pending'").fetchone()["c"]
    registered_students = db.execute(
        "SELECT COUNT(*) AS c FROM Registrations WHERE status != 'cancelled'"
    ).fetchone()["c"]
    active_volunteers = db.execute(
        "SELECT COUNT(*) AS c FROM Volunteers WHERE status = 'active'"
    ).fetchone()["c"]
    total_budget = db.execute(
        "SELECT COALESCE(SUM(available_budget), 0) AS s FROM Events WHERE status != 'rejected'"
    ).fetchone()["s"]
    total_spent = db.execute(
        "SELECT COALESCE(SUM(actual_amount), 0) AS s FROM Expenses"
    ).fetchone()["s"]
    completed_tasks = db.execute(
        "SELECT COUNT(*) AS c FROM Tasks WHERE status = 'completed'"
    ).fetchone()["c"]
    pending_tasks = db.execute(
        "SELECT COUNT(*) AS c FROM Tasks WHERE status != 'completed'"
    ).fetchone()["c"]
    saved_partitions = db.execute("SELECT COUNT(*) AS c FROM Partitions").fetchone()["c"]

    # Events by Category chart
    cat_rows = db.execute(
        "SELECT category, COUNT(*) AS cnt FROM Events GROUP BY category ORDER BY cnt DESC"
    ).fetchall()

    # Budget Allocated vs Spent per Event chart
    budget_rows = db.execute(
        """SELECT e.title, e.available_budget AS allocated,
                  COALESCE((SELECT SUM(ex.actual_amount) FROM Expenses ex WHERE ex.event_id = e.id), 0) AS spent
           FROM Events e
           WHERE e.status != 'rejected'
           ORDER BY e.event_date ASC
           LIMIT 6"""
    ).fetchall()

    # Partitions by type
    part_type_rows = db.execute(
        "SELECT partition_type, COUNT(*) AS cnt FROM Partitions GROUP BY partition_type"
    ).fetchall()

    # Recent activity feed combining events, partitions, registrations, tasks
    recent_activities = []
    for r in db.execute(
        """SELECT 'partition' AS kind,
                  'Ramanujan ' || UPPER(SUBSTR(p.partition_type, 1, 1)) || SUBSTR(p.partition_type, 2) || ' Partition' AS title,
                  'n=' || p.input_n || ' → p(n)=' || p.unrestricted_count || ', constrained=' || p.constrained_count AS detail,
                  p.created_at AS ts
           FROM Partitions p
           ORDER BY p.created_at DESC LIMIT 4"""
    ).fetchall():
        recent_activities.append(dict(r))

    for r in db.execute(
        """SELECT 'event' AS kind,
                  e.title AS title,
                  e.category || ' • Budget ₹' || e.available_budget || ' • Status: ' || e.status AS detail,
                  e.created_at AS ts
           FROM Events e
           ORDER BY e.created_at DESC LIMIT 4"""
    ).fetchall():
        recent_activities.append(dict(r))

    recent_activities.sort(key=lambda x: x["ts"] or "", reverse=True)

    return {
        "total_events": total_events,
        "upcoming_events": upcoming_events,
        "approved_events": approved_events,
        "pending_events": pending_events,
        "registered_students": registered_students,
        "active_volunteers": active_volunteers,
        "total_budget": total_budget,
        "total_spent": total_spent,
        "completed_tasks": completed_tasks,
        "pending_tasks": pending_tasks,
        "saved_partitions": saved_partitions,
        "category_labels": [r["category"] for r in cat_rows],
        "category_counts": [r["cnt"] for r in cat_rows],
        "budget_event_labels": [r["title"][:22] + ("…" if len(r["title"]) > 22 else "") for r in budget_rows],
        "budget_allocated": [r["allocated"] for r in budget_rows],
        "budget_spent": [r["spent"] for r in budget_rows],
        "partition_type_labels": [r["partition_type"].capitalize() for r in part_type_rows],
        "partition_type_counts": [r["cnt"] for r in part_type_rows],
        "recent_activities": recent_activities[:7],
    }


def get_system_settings() -> Dict[str, str]:
    rows = get_db().execute("SELECT setting_key, setting_value FROM SystemSettings").fetchall()
    return {r["setting_key"]: r["setting_value"] for r in rows}


def update_system_settings(updates: Dict[str, str]) -> None:
    db = get_db()
    for k, v in updates.items():
        db.execute(
            """INSERT INTO SystemSettings (setting_key, setting_value, updated_at)
               VALUES (?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value, updated_at = CURRENT_TIMESTAMP""",
            (k, str(v).strip()),
        )
    db.commit()


# ----------------------------------------------------------------------
# AUDIT LOG
# ----------------------------------------------------------------------

def log_audit(
    user: Dict[str, Any],
    action: str,
    method: str,
    path: str,
    status_code: int,
    details: Dict[str, Any],
) -> None:
    """Append one audit entry. Email and role are copied so the entry survives later user changes."""
    db = get_db()
    db.execute(
        """INSERT INTO AuditLog (user_id, user_email, user_role, action, method, path, status_code, details)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (user["id"], user["email"], user["role"], action, method, path, status_code,
         json.dumps(details, default=str, ensure_ascii=False)),
    )
    db.commit()


def list_audit_logs(limit: int = 100) -> List[Dict[str, Any]]:
    rows = get_db().execute(
        "SELECT * FROM AuditLog ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [{**dict(r), "details": json.loads(r["details"])} for r in rows]
