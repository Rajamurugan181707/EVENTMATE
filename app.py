"""
EVENTMATE — Ramanujan Integer Partition-Based College Event Management System.
Tagline: "Plan Smart. Divide Better. Celebrate Together."

Main Flask Application: Authentication, RBAC, Event Management,
Smart Budget Partitioner, Volunteer Group Partitioner, Task Partition Generator,
Partition Visualizer, Constrained Partition Calculator, Comparison Engine,
and Downloadable Reports.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from urllib.parse import urlsplit
import secrets
from datetime import datetime
from functools import wraps
from typing import Any, Callable, Dict, List, Optional

from flask import (
    Flask,
    Response,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from algorithms.constrained_partition import (
    compare_partitions,
    generate_constrained_partitions,
    smart_budget_partitioner,
    task_partition_generator,
    volunteer_group_partitioner,
)
from algorithms.partition import (
    analyze_integer_n,
    explain_partition,
    partition_count_dp,
    partition_count_table,
)
from config import Config
from database import models
from database.db import close_db, demo_logins_for_display, init_db

EVENT_CATEGORIES = [
    "Symposium",
    "Hackathon",
    "Cultural Festival",
    "Workshop",
    "Technical Event",
    "Sports Event",
    "Department Function",
]


def back(fallback: str) -> str:
    """The page the visitor came from, only if it is on this site."""
    ref = urlsplit(request.referrer or "")
    return request.referrer if ref.scheme in ("http", "https") and ref.netloc == request.host else fallback


def create_app(config_object: Any = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    debug_env = os.environ.get("FLASK_DEBUG", "").lower() == "true"
    if not app.config.get("SECRET_KEY"):
        if not debug_env:
            raise RuntimeError("EVENTMATE_SECRET_KEY is not set. Set it to a long random string before starting EVENTMATE.")
        app.config["SECRET_KEY"] = secrets.token_hex(32)  # dev only: logins reset on every restart
    # the one-click demo credentials on the login pages: dev/test, or when EVENTMATE_SHOW_DEMO_LOGINS=true
    app.config["DEMO_LOGINS"] = debug_env or bool(app.config.get("TESTING")) or os.environ.get("EVENTMATE_SHOW_DEMO_LOGINS", "").lower() == "true"

    os.makedirs(app.config["REPORTS_DIR"], exist_ok=True)
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db(seed=True)

    # ------------------------------------------------------------------
    # SECURITY: CSRF & SESSION USER LOADING
    # ------------------------------------------------------------------

    def get_csrf_token() -> str:
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(24)
        return session["csrf_token"]

    @app.before_request
    def load_logged_in_user() -> None:
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
            g.unread_notifications = 0
        else:
            g.user = models.get_user_by_id(user_id)
            if g.user is None or not g.user["is_active"]:
                session.clear()
                g.user = None
                g.unread_notifications = 0
            else:
                g.unread_notifications = models.unread_notification_count(g.user["id"])

        # CSRF validation for mutating form POSTs (JSON API endpoints check header if enabled)
        if app.config.get("WTF_CSRF_ENABLED", True) and request.method == "POST":
            if request.path.startswith("/api/"):
                token = request.headers.get("X-CSRF-Token") or (
                    request.get_json(silent=True) or {}
                ).get("csrf_token")
            else:
                token = request.form.get("csrf_token")
            expected = session.get("csrf_token")
            if expected and token != expected:
                if request.path.startswith("/api/"):
                    abort(400, description="Invalid or missing CSRF token.")
                flash("Security verification failed. Please submit the form again.", "danger")
                return redirect(url_for("index"))

    # ------------------------------------------------------------------
    # AUDIT LOG: every state-changing request by a signed-in user is recorded
    # ------------------------------------------------------------------

    # POST endpoints that only compute previews or handle sign-in; they change no data.
    AUDIT_SKIP = {
        "login", "teacher_login", "student_login", "logout", "register",
        "api_partition_analyze", "api_partition_constrained", "api_partition_budget",
        "api_partition_volunteers", "api_partition_tasks", "api_partition_compare",
    }
    AUDIT_REDACT = ("password", "csrf", "token", "secret")

    @app.after_request
    def record_audit(response: Response) -> Response:
        user = getattr(g, "user", None)
        if (
            user is None
            or request.method not in ("POST", "PUT", "PATCH", "DELETE")
            or request.endpoint in AUDIT_SKIP
        ):
            return response
        submitted = request.get_json(silent=True) if request.is_json else request.form.to_dict()
        if not isinstance(submitted, dict):
            submitted = {}
        fields = {
            k: ("[redacted]" if any(word in k.lower() for word in AUDIT_REDACT) else str(v)[:500])
            for k, v in submitted.items()
        }
        details: Dict[str, Any] = {"fields": fields, **(request.view_args or {})}
        details.update(getattr(g, "audit_before", {}))
        # shortcut: form pages redirect (302) on both success and validation errors, so status alone
        # does not prove the change was saved; read it together with the fields and "before" values.
        models.log_audit(user, request.endpoint or "unknown", request.method, request.path,
                         response.status_code, details)
        return response

    @app.context_processor
    def inject_globals() -> Dict[str, Any]:
        user = g.get("user")
        return {
            "current_user": user,
            "is_teacher": bool(user and models.is_teacher_role(user["role"])),
            "is_student": bool(user and user["role"] == "student"),
            "unread_notifications": g.get("unread_notifications", 0),
            "csrf_token": get_csrf_token(),
            "event_categories": EVENT_CATEGORIES,
            "current_year": datetime.now().year,
            "demo_logins": demo_logins_for_display() if app.config["DEMO_LOGINS"] else {},
        }

    # ------------------------------------------------------------------
    # ROLE-BASED ACCESS CONTROL DECORATORS
    # ------------------------------------------------------------------

    def login_required(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if g.user is None:
                flash("Please sign in through the Teacher or Student Portal to access this page.", "warning")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    def teacher_required(view: Callable) -> Callable:
        """Full-access faculty/teacher gate. Blocks student accounts with strict RBAC."""
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if g.user is None:
                flash("Please sign in through the Teacher Portal to access this feature.", "warning")
                return redirect(url_for("teacher_login", next=request.path))
            if not models.is_teacher_role(g.user["role"]):
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Access denied: Teacher Portal privileges required."}), 403
                flash("Access denied: This feature is restricted to Teachers (Full Access). Students have limited access.", "danger")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)

        return wrapped

    def role_required(*roles: str) -> Callable:
        def decorator(view: Callable) -> Callable:
            @wraps(view)
            def wrapped(*args: Any, **kwargs: Any) -> Any:
                if g.user is None:
                    flash("Please sign in first.", "warning")
                    return redirect(url_for("login", next=request.path))
                allowed = set(roles)
                if "teacher" in allowed or "admin" in allowed or "organizer" in allowed:
                    allowed.update({"teacher", "admin", "organizer"})
                if g.user["role"] not in allowed:
                    if request.path.startswith("/api/"):
                        return jsonify({"error": "Access denied: insufficient permissions."}), 403
                    flash("Access denied: insufficient permissions for this section.", "danger")
                    return redirect(url_for("dashboard"))
                return view(*args, **kwargs)

            return wrapped

        return decorator

    # ------------------------------------------------------------------
    # PUBLIC & AUTHENTICATION ROUTES
    # ------------------------------------------------------------------

    @app.route("/favicon.ico")
    def favicon() -> Response:
        return send_from_directory(
            os.path.join(app.root_path, "static", "images"),
            "favicon.ico",
            mimetype="image/vnd.microsoft.icon",
        )

    @app.route("/")
    def index() -> str:
        stats = models.get_dashboard_stats()
        upcoming = models.list_events(include_all=False)[:4]
        sample_p5 = analyze_integer_n(5)
        return render_template(
            "index.html",
            stats=stats,
            upcoming_events=upcoming,
            sample_p5=sample_p5,
        )

    @app.route("/register", methods=["GET", "POST"])
    def register() -> Any:
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")
            # Self sign-up is always a student; teachers are promoted from the admin panel.
            role = "student"
            department = request.form.get("department", "Computer Science").strip()
            phone = request.form.get("phone", "").strip()

            errors = []
            if len(full_name) < 2:
                errors.append("Full name must be at least 2 characters.")
            local, sep, domain = email.partition("@")
            if (
                len(email) > 254
                or not sep
                or not local
                or "@" in domain
                or any(ch.isspace() for ch in email)
                or "." not in domain
                or domain.startswith(".")
                or domain.endswith(".")
            ):
                errors.append("Please enter a valid email address.")
            if len(password) < 6:
                errors.append("Password must be at least 6 characters long.")
            if password != confirm_password:
                errors.append("Passwords do not match.")
            if models.get_user_by_email(email):
                errors.append("An account with this email already exists.")

            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template("register.html", form=request.form)

            user_id = models.create_user(full_name, email, password, role, department, phone)
            models.create_notification(
                user_id,
                "Welcome to EVENTMATE!",
                "Welcome to the Student Portal! Browse upcoming events, register, join volunteer teams, and explore Ramanujan's Mathematics.",
                "success",
            )
            session.clear()
            session.permanent = True
            session["user_id"] = user_id
            session["portal"] = "student"
            session["csrf_token"] = secrets.token_hex(24)
            flash(f"Welcome, {full_name}! Your Student account has been created.", "success")
            return redirect(url_for("dashboard"))

        return render_template("register.html", form={})

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        """Portal selector landing page linking to Teacher Portal and Student Portal."""
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            portal = request.form.get("portal", "").strip().lower()
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "")
            if portal == "teacher":
                return _handle_portal_login("teacher", email, password)
            if portal == "student":
                return _handle_portal_login("student", email, password)
            # Fallback for direct POST without explicit portal field
            user = models.authenticate_user(email, password)
            if not user:
                flash("Invalid email or password, or account deactivated.", "danger")
                return render_template("login.html", email=email)
            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            session["portal"] = "teacher" if models.is_teacher_role(user["role"]) else "student"
            session["csrf_token"] = secrets.token_hex(24)
            flash(f"Signed in as {user['full_name']} ({session['portal'].title()} Portal).", "success")
            return redirect(url_for("dashboard"))
        return render_template("login.html", email="")

    def _handle_portal_login(portal_type: str, email: str, password: str) -> Any:
        user = models.authenticate_user(email, password)
        template = "login_teacher.html" if portal_type == "teacher" else "login_student.html"
        if not user:
            flash("Invalid email or password, or account deactivated.", "danger")
            return render_template(template, email=email)

        user_is_teacher = models.is_teacher_role(user["role"])
        if portal_type == "teacher" and not user_is_teacher:
            flash("This is the Teacher Portal (Full Access). Student accounts must sign in through the Student Login Portal.", "warning")
            return redirect(url_for("student_login"))
        if portal_type == "student" and user_is_teacher:
            flash("This is the Student Portal. Teacher accounts must sign in through the Teacher Login Portal.", "warning")
            return redirect(url_for("teacher_login"))

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["portal"] = portal_type
        session["csrf_token"] = secrets.token_hex(24)
        flash(
            f"Welcome, {user['full_name']}! Signed into the {portal_type.title()} Portal.",
            "success",
        )
        next_url = request.args.get("next", "")
        safe_targets = {
            "/dashboard": "dashboard",
            "/events": "events_list",
            "/budget": "budget_page",
            "/volunteers": "volunteers_page",
            "/tasks": "tasks_page",
            "/admin": "admin_panel",
            "/profile": "profile",
            "/notifications": "notifications_page",
        }
        if next_url in safe_targets:
            return redirect(url_for(safe_targets[next_url]))
        return redirect(url_for("dashboard"))

    @app.route("/login/teacher", methods=["GET", "POST"])
    def teacher_login() -> Any:
        """Dedicated Teacher Login Portal (Full System Access)."""
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            return _handle_portal_login(
                "teacher",
                request.form.get("email", "").strip(),
                request.form.get("password", ""),
            )
        return render_template("login_teacher.html", email="")

    @app.route("/login/student", methods=["GET", "POST"])
    def student_login() -> Any:
        """Dedicated Student Login Portal (Limited Student Access)."""
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            return _handle_portal_login(
                "student",
                request.form.get("email", "").strip(),
                request.form.get("password", ""),
            )
        return render_template("login_student.html", email="")

    @app.route("/logout", methods=["POST", "GET"])
    def logout() -> Any:
        session.clear()
        flash("You have been safely signed out.", "info")
        return redirect(url_for("index"))

    # ------------------------------------------------------------------
    # DASHBOARD
    # ------------------------------------------------------------------

    @app.route("/dashboard")
    @login_required
    def dashboard() -> str:
        stats = models.get_dashboard_stats()
        teacher_mode = models.is_teacher_role(g.user["role"])
        events = models.list_events(include_all=teacher_mode)[:5]
        saved_partitions = models.list_saved_partitions(limit=5) if teacher_mode else []
        growth = partition_count_table(20)[1:]
        my_regs = models.get_user_registrations(g.user["id"]) if not teacher_mode else []
        my_tasks = models.get_student_tasks(g.user["id"]) if not teacher_mode else []
        my_vols = [v for v in models.list_volunteers() if v["user_id"] == g.user["id"]] if not teacher_mode else []
        return render_template(
            "dashboard.html",
            stats=stats,
            events=events,
            saved_partitions=saved_partitions,
            growth_labels=list(range(1, 21)),
            growth_values=growth,
            my_regs=my_regs,
            my_tasks=my_tasks,
            my_vols=my_vols,
        )

    # ------------------------------------------------------------------
    # EVENT MANAGEMENT MODULE
    # ------------------------------------------------------------------

    @app.route("/events")
    @login_required
    def events() -> str:
        search = request.args.get("q", "").strip()
        category = request.args.get("category", "all").strip()
        status = request.args.get("status", "all").strip()
        include_all = models.is_teacher_role(g.user["role"])
        event_list = models.list_events(search=search, category=category, status=status, include_all=include_all)
        my_regs = {r["event_id"]: r["confirmation_code"] for r in models.get_user_registrations(g.user["id"])}
        return render_template(
            "events.html",
            events=event_list,
            my_regs=my_regs,
            search=search,
            selected_category=category,
            selected_status=status,
        )

    @app.route("/events/create", methods=["GET", "POST"])
    @teacher_required
    def create_event() -> Any:
        venues = models.list_venues()
        if request.method == "POST":
            required = [
                "title",
                "description",
                "category",
                "event_date",
                "start_time",
                "end_time",
                "expected_participants",
                "available_budget",
                "required_volunteers",
                "registration_deadline",
            ]
            errors = []
            for field in required:
                if not request.form.get(field, "").strip():
                    errors.append(f"{field.replace('_', ' ').title()} is required.")

            try:
                participants = int(request.form.get("expected_participants", 0))
                budget = int(request.form.get("available_budget", 0))
                volunteers = int(request.form.get("required_volunteers", 0))
                if participants < 5:
                    errors.append("Expected participants must be at least 5.")
                if budget < 500:
                    errors.append("Available budget must be at least ₹500.")
                if volunteers < 1:
                    errors.append("Number of volunteers must be at least 1.")
            except ValueError:
                errors.append("Participants, budget, and volunteers must be valid whole numbers.")

            event_date = request.form.get("event_date", "")
            reg_deadline = request.form.get("registration_deadline", "")
            if event_date and reg_deadline and reg_deadline > event_date:
                errors.append("Registration deadline cannot be after the event date.")

            if errors:
                for e in errors:
                    flash(e, "danger")
                return render_template("create_event.html", venues=venues, form=request.form)

            auto_approve = models.is_teacher_role(g.user["role"])
            event_id = models.create_event(request.form.to_dict(), g.user["id"], auto_approve=auto_approve)
            flash("Event created and approved successfully!", "success")
            return redirect(url_for("event_detail", event_id=event_id))

        return render_template("create_event.html", venues=venues, form={})

    @app.route("/events/<int:event_id>")
    @login_required
    def event_detail(event_id: int) -> Any:
        event = models.get_event_by_id(event_id)
        if not event:
            flash("Event not found.", "danger")
            return redirect(url_for("events"))
        participants = models.get_event_participants(event_id)
        volunteers = models.list_volunteers(event_id=event_id)
        groups = models.list_volunteer_groups(event_id=event_id)
        tasks = models.list_tasks(event_id=event_id)
        budget = models.get_event_budget(event_id)
        expenses = models.get_event_expenses(event_id)
        my_reg = next((p for p in participants if p["user_id"] == g.user["id"]), None)
        my_vol = next((v for v in volunteers if v["user_id"] == g.user["id"]), None)
        return render_template(
            "event_detail.html",
            event=event,
            participants=participants,
            volunteers=volunteers,
            groups=groups,
            tasks=tasks,
            budget=budget,
            expenses=expenses,
            my_reg=my_reg,
            my_vol=my_vol,
        )

    @app.route("/events/<int:event_id>/register", methods=["POST"])
    @login_required
    def register_event(event_id: int) -> Any:
        event = models.get_event_by_id(event_id)
        if not event:
            flash("Event not found.", "danger")
            return redirect(url_for("events"))
        result = models.register_for_event(event_id, g.user["id"])
        if result["already_registered"]:
            flash(
                f"You are already registered! Confirmation Code: {result['confirmation_code']}",
                "info",
            )
        else:
            models.create_notification(
                g.user["id"],
                "Registration Confirmed",
                f"You are registered for '{event['title']}'. Confirmation Code: {result['confirmation_code']}.",
                "success",
            )
            flash(
                f"Registration confirmed for '{event['title']}'! Confirmation Code: {result['confirmation_code']}",
                "success",
            )
        return redirect(url_for("event_detail", event_id=event_id))

    @app.route("/api/palette")
    @login_required
    def palette_events() -> Any:
        """Events for the Ctrl+K command palette (same visibility rules as /events)."""
        rows = models.list_events(include_all=models.is_teacher_role(g.user["role"]))
        return jsonify([
            {"id": e["id"], "title": e["title"], "category": e["category"], "date": e["event_date"]}
            for e in rows
        ])

    @app.route("/events/<int:event_id>/status", methods=["POST"])
    @teacher_required
    def change_event_status(event_id: int) -> Any:
        event = models.get_event_by_id(event_id)
        new_status = request.form.get("status", "")
        if event and new_status in ("approved", "rejected", "completed", "pending"):
            g.audit_before = {"event_title": event["title"], "status_before": event["status"]}
            models.update_event_status(event_id, new_status)
            models.create_notification(
                event["organizer_id"],
                f"Event {new_status.title()}",
                f"Teacher updated status of '{event['title']}' to {new_status.upper()}.",
                "success" if new_status == "approved" else "info",
            )
            flash(f"Event '{event['title']}' marked as {new_status.title()}.", "success")
        return redirect(url_for("admin_panel"))

    # ------------------------------------------------------------------
    # PRIORITY 1: SMART BUDGET PARTITIONER & BUDGET MANAGEMENT (TEACHER FULL ACCESS ONLY)
    # ------------------------------------------------------------------

    @app.route("/budget")
    @teacher_required
    def budget_page() -> str:
        events = models.list_events(include_all=True)
        selected_event_id = request.args.get("event_id", type=int)
        if not selected_event_id and events:
            selected_event_id = events[0]["id"]
        selected_event = models.get_event_by_id(selected_event_id) if selected_event_id else None
        budget_record = models.get_event_budget(selected_event_id) if selected_event_id else None
        expenses = models.get_event_expenses(selected_event_id) if selected_event_id else []
        total_allocated = sum(e["allocated_amount"] for e in expenses)
        total_actual = sum(e["actual_amount"] for e in expenses)
        remaining = (
            (budget_record["total_budget"] if budget_record else (selected_event["available_budget"] if selected_event else 0))
            - total_actual
        )
        return render_template(
            "budget.html",
            events=events,
            selected_event=selected_event,
            budget_record=budget_record,
            expenses=expenses,
            total_allocated=total_allocated,
            total_actual=total_actual,
            remaining=remaining,
        )

    @app.route("/budget/expense/<int:expense_id>/update", methods=["POST"])
    @teacher_required
    def update_expense(expense_id: int) -> Any:
        event_id = request.form.get("event_id", type=int)
        try:
            actual_amount = int(request.form.get("actual_amount", 0))
            if actual_amount < 0:
                raise ValueError
        except ValueError:
            flash("Actual spending must be a non-negative integer.", "danger")
            return redirect(url_for("budget_page", event_id=event_id))
        description = request.form.get("description", "")
        models.record_expense_spend(expense_id, actual_amount, description, g.user["id"])
        flash("Expense actual spending updated.", "success")
        return redirect(url_for("budget_page", event_id=event_id))

    # ------------------------------------------------------------------
    # PRIORITY 2: VOLUNTEER GROUP PARTITIONER & MANAGEMENT
    # ------------------------------------------------------------------

    @app.route("/volunteers", methods=["GET", "POST"])
    @login_required
    def volunteers_page() -> Any:
        teacher_mode = models.is_teacher_role(g.user["role"])
        events = models.list_events(include_all=teacher_mode)
        selected_event_id = request.args.get("event_id", type=int)
        if not selected_event_id and events:
            selected_event_id = events[0]["id"]

        if request.method == "POST":
            action = request.form.get("action", "join")
            if action == "join":
                ev_id = request.form.get("event_id", type=int)
                skills = request.form.get("skills", "").strip()
                availability = request.form.get("availability", "Full Day").strip()
                if not ev_id or not skills:
                    flash("Please choose an event and list your volunteer skills.", "danger")
                else:
                    models.register_volunteer(g.user["id"], ev_id, skills, availability)
                    models.create_notification(
                        g.user["id"],
                        "Volunteer Registration Successful",
                        "You have joined the volunteer roster. Check your assigned team soon!",
                        "success",
                    )
                    flash("You have joined the volunteer team!", "success")
                return redirect(url_for("volunteers_page", event_id=ev_id or selected_event_id))

            if action == "assign_group":
                if not teacher_mode:
                    flash("Access denied: Only Teachers can assign volunteer groups.", "danger")
                    return redirect(url_for("volunteers_page", event_id=selected_event_id))
                vol_id = request.form.get("volunteer_id", type=int)
                grp_id = request.form.get("group_id", type=int)
                if vol_id:
                    models.assign_volunteer_to_group(vol_id, grp_id or None)
                    flash("Volunteer group assignment updated.", "success")
                return redirect(url_for("volunteers_page", event_id=selected_event_id))

        selected_event = models.get_event_by_id(selected_event_id) if selected_event_id else None
        volunteers = models.list_volunteers(event_id=selected_event_id) if teacher_mode else [
            v for v in models.list_volunteers(event_id=selected_event_id) if v["user_id"] == g.user["id"]
        ]
        all_volunteers = models.list_volunteers() if teacher_mode else []
        groups = models.list_volunteer_groups(event_id=selected_event_id)
        return render_template(
            "volunteers.html",
            events=events,
            selected_event=selected_event,
            volunteers=volunteers,
            all_volunteers=all_volunteers,
            groups=groups,
        )

    # ------------------------------------------------------------------
    # TASK PARTITION GENERATOR & TASK MANAGEMENT
    # ------------------------------------------------------------------

    @app.route("/tasks", methods=["GET", "POST"])
    @login_required
    def tasks_page() -> Any:
        teacher_mode = models.is_teacher_role(g.user["role"])
        events = models.list_events(include_all=teacher_mode)
        selected_event_id = request.args.get("event_id", type=int)
        status_filter = request.args.get("status", "all")

        if request.method == "POST":
            action = request.form.get("action", "create")
            if action == "create":
                if not teacher_mode:
                    flash("Access denied: Only Teachers can create tasks.", "danger")
                    return redirect(url_for("tasks_page"))
                ev_id = request.form.get("event_id", type=int)
                title = request.form.get("title", "").strip()
                description = request.form.get("description", "").strip()
                deadline = request.form.get("deadline", "").strip()
                priority = request.form.get("priority", "medium")
                vol_id = request.form.get("assigned_volunteer_id", type=int)
                grp_id = request.form.get("assigned_group_id", type=int)
                if not ev_id or not title or not deadline:
                    flash("Event, task title, and deadline are required.", "danger")
                else:
                    models.create_task(ev_id, title, description, deadline, priority, vol_id, grp_id)
                    flash(f"Task '{title}' created.", "success")
                return redirect(url_for("tasks_page", event_id=ev_id or selected_event_id))

            if action == "update_status":
                task_id = request.form.get("task_id", type=int)
                new_status = request.form.get("status", "pending")
                if task_id and new_status in ("pending", "in_progress", "completed"):
                    if not teacher_mode:
                        my_task_ids = {t["id"] for t in models.get_student_tasks(g.user["id"])}
                        if task_id not in my_task_ids:
                            flash("Access denied: Students can only update tasks assigned to them.", "danger")
                            return redirect(url_for("tasks_page"))
                    models.update_task_status(task_id, new_status)
                    flash("Task status updated.", "success")
                return redirect(url_for("tasks_page"))

        tasks = (
            models.list_tasks(event_id=selected_event_id, status=status_filter)
            if teacher_mode
            else models.get_student_tasks(g.user["id"], event_id=selected_event_id, status=status_filter)
        )
        pending_tasks = [t for t in tasks if t["status"] != "completed"]
        completed_tasks = [t for t in tasks if t["status"] == "completed"]
        volunteers = models.list_volunteers(event_id=selected_event_id) if teacher_mode else []
        groups = models.list_volunteer_groups(event_id=selected_event_id) if teacher_mode else []
        return render_template(
            "tasks.html",
            events=events,
            selected_event_id=selected_event_id,
            status_filter=status_filter,
            tasks=tasks,
            pending_tasks=pending_tasks,
            completed_tasks=completed_tasks,
            volunteers=volunteers,
            groups=groups,
        )

    # ------------------------------------------------------------------
    # PRIORITY 3: PARTITION VISUALIZER & CALCULATOR & RAMANUJAN HUB
    # ------------------------------------------------------------------

    @app.route("/partition-calculator")
    def partition_calculator() -> str:
        initial = generate_constrained_partitions(n=10, min_part=1, max_part=5, num_parts=4)
        saved = models.list_saved_partitions(limit=8)
        return render_template(
            "partition_calculator.html",
            initial=initial,
            saved_partitions=saved,
        )

    @app.route("/partition-visualizer")
    def partition_visualizer() -> str:
        n_param = request.args.get("n", default=6, type=int)
        n_val = max(1, min(60, n_param))
        analysis = analyze_integer_n(n_val, display_limit=150)
        return render_template("partition_visualizer.html", analysis=analysis)

    @app.route("/ramanujan")
    def ramanujan_learning() -> str:
        examples = [analyze_integer_n(k) for k in range(1, 6)]
        congruence_table = [
            {"n": n, "p_n": partition_count_dp(n), "rule": "5k+4 (mod 5)" if (n - 4) % 5 == 0 else ("7k+5 (mod 7)" if (n - 5) % 7 == 0 else "11k+6 (mod 11)")}
            for n in [4, 5, 6, 9, 12, 14, 17, 19]
        ]
        return render_template(
            "ramanujan.html",
            examples=examples,
            congruence_table=congruence_table,
        )

    # ------------------------------------------------------------------
    # VENUES, NOTIFICATIONS, ADMIN, PROFILE
    # ------------------------------------------------------------------

    @app.route("/venues", methods=["GET", "POST"])
    @teacher_required
    def venues_page() -> Any:
        if request.method == "POST":
            action = request.form.get("action", "create")
            if action == "create":
                name = request.form.get("name", "").strip()
                building = request.form.get("building", "").strip()
                facilities = request.form.get("facilities", "").strip()
                try:
                    capacity = int(request.form.get("capacity", 0))
                except ValueError:
                    capacity = 0
                if not name or not building or capacity <= 0:
                    flash("Valid venue name, building, and positive capacity are required.", "danger")
                else:
                    try:
                        models.create_venue(name, building, capacity, facilities)
                        flash(f"Venue '{name}' added.", "success")
                    except Exception:
                        flash("A venue with that name already exists.", "danger")
            elif action == "toggle":
                venue_id = request.form.get("venue_id", type=int)
                if venue_id:
                    models.toggle_venue_availability(venue_id)
                    flash("Venue availability toggled.", "info")
            return redirect(url_for("venues_page"))

        venues = models.list_venues()
        return render_template("venues.html", venues=venues)

    @app.route("/notifications", methods=["GET", "POST"])
    @login_required
    def notifications_page() -> Any:
        if request.method == "POST":
            action = request.form.get("action", "mark_all")
            if action == "mark_all":
                models.mark_notifications_read(g.user["id"])
                flash("All notifications marked as read.", "info")
            elif action == "mark_one":
                nid = request.form.get("notif_id", type=int)
                if nid:
                    models.mark_notifications_read(g.user["id"], nid)
            elif action == "broadcast" and models.is_teacher_role(g.user["role"]):
                title = request.form.get("title", "").strip()
                message = request.form.get("message", "").strip()
                role_filter = request.form.get("role_filter", "all")
                notif_type = request.form.get("notif_type", "info")
                if title and message:
                    count = models.broadcast_notification(title, message, notif_type, role_filter)
                    flash(f"Announcement sent to {count} user(s).", "success")
                else:
                    flash("Title and message are required for announcements.", "danger")
            return redirect(url_for("notifications_page"))

        notifs = models.list_user_notifications(g.user["id"], limit=50)
        return render_template("notifications.html", notifications=notifs)

    @app.route("/admin", methods=["GET", "POST"])
    @teacher_required
    def admin_panel() -> Any:
        if request.method == "POST":
            action = request.form.get("action", "")
            if action == "update_user":
                uid = request.form.get("user_id", type=int)
                role = request.form.get("role")
                is_active = request.form.get("is_active", type=int)
                if uid and uid != g.user["id"]:
                    target = models.get_user_by_id(uid)
                    if target:
                        g.audit_before = {
                            "target_email": target["email"],
                            "role_before": target["role"],
                            "is_active_before": target["is_active"],
                        }
                    models.update_user_role_or_status(
                        uid,
                        role if role in ("teacher", "student", "admin", "organizer") else None,
                        is_active if is_active in (0, 1) else None,
                    )
                    flash("User permissions updated.", "success")
            elif action == "save_settings":
                updates = {
                    "institution_name": request.form.get("institution_name", "Ramanujan Institute of Technology"),
                    "default_budget_unit": request.form.get("default_budget_unit", "500"),
                    "max_visualizer_n": request.form.get("max_visualizer_n", "60"),
                }
                models.update_system_settings(updates)
                flash("System settings saved.", "success")
            return redirect(url_for("admin_panel"))

        users = models.list_all_users()
        events = models.list_events(include_all=True)
        stats = models.get_dashboard_stats()
        partitions = models.list_saved_partitions(limit=15)
        settings = models.get_system_settings()
        return render_template(
            "admin.html",
            users=users,
            events=events,
            stats=stats,
            partitions=partitions,
            settings=settings,
            audit_logs=models.list_audit_logs(limit=100),
        )

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile_page() -> Any:
        if request.method == "POST":
            action = request.form.get("action", "update_info")
            if action == "update_info":
                full_name = request.form.get("full_name", "").strip()
                department = request.form.get("department", "").strip()
                phone = request.form.get("phone", "").strip()
                if len(full_name) < 2:
                    flash("Name must be at least 2 characters.", "danger")
                else:
                    models.update_user_profile(g.user["id"], full_name, department, phone)
                    flash("Profile updated.", "success")
            elif action == "change_password":
                current_pw = request.form.get("current_password", "")
                new_pw = request.form.get("new_password", "")
                if not models.authenticate_user(g.user["email"], current_pw):
                    flash("Current password is incorrect.", "danger")
                elif len(new_pw) < 6:
                    flash("New password must be at least 6 characters.", "danger")
                else:
                    models.update_user_password(g.user["id"], new_pw)
                    flash("Password changed successfully.", "success")
            return redirect(url_for("profile_page"))

        my_regs = models.get_user_registrations(g.user["id"])
        my_vols = [v for v in models.list_volunteers() if v["user_id"] == g.user["id"]]
        my_vol_ids = {v["id"] for v in my_vols}
        my_grp_ids = {v["group_id"] for v in my_vols if v["group_id"]}
        my_tasks = [
            t
            for t in models.list_tasks()
            if (t["assigned_volunteer_id"] in my_vol_ids) or (t["assigned_group_id"] in my_grp_ids)
        ]
        my_partitions = models.list_saved_partitions(user_id=g.user["id"], limit=10)
        return render_template(
            "profile.html",
            my_regs=my_regs,
            my_vols=my_vols,
            my_tasks=my_tasks,
            my_partitions=my_partitions,
        )

    # ------------------------------------------------------------------
    # JSON MATHEMATICAL APIs
    # ------------------------------------------------------------------

    @app.route("/api/partition/analyze", methods=["POST"])
    def api_partition_analyze() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            n = int(data.get("n", 5))
            if n < 1 or n > 120:
                return jsonify({"error": "Please enter an integer n between 1 and 120."}), 400
            limit = int(data.get("limit", 150))
            return jsonify(analyze_integer_n(n, display_limit=min(limit, 250)))
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid partition input parameters."}), 400

    @app.route("/api/partition/constrained", methods=["POST"])
    def api_partition_constrained() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            n = int(data.get("n", 10))
            if n < 1 or n > 100:
                return jsonify({"error": "n must be between 1 and 100."}), 400
            min_part = int(data.get("min_part") or 1)
            max_part = int(data["max_part"]) if data.get("max_part") not in (None, "") else None
            num_parts = int(data["num_parts"]) if data.get("num_parts") not in (None, "") else None
            min_parts = int(data["min_parts"]) if data.get("min_parts") not in (None, "") else None
            max_parts = int(data["max_parts"]) if data.get("max_parts") not in (None, "") else None
            distinct_only = bool(data.get("distinct_only", False))

            result = generate_constrained_partitions(
                n=n,
                min_part=min_part,
                max_part=max_part,
                num_parts=num_parts,
                min_parts=min_parts,
                max_parts=max_parts,
                distinct_only=distinct_only,
                limit=150,
            )
            # Attach mathematical explanation per partition
            enriched = []
            for idx, p in enumerate(result["partitions"], start=1):
                enriched.append(
                    {
                        "index": idx,
                        "parts": p,
                        "expression": " + ".join(str(x) for x in p),
                        "num_parts": len(p),
                        "explanation": explain_partition(p, context="general"),
                    }
                )
            result["detailed_partitions"] = enriched
            return jsonify(result)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid partition input parameters."}), 400

    @app.route("/api/partition/budget", methods=["POST"])
    @teacher_required
    def api_partition_budget() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            total_budget = int(data.get("total_budget", 5000))
            categories = data.get("categories") or [
                "Food",
                "Decoration",
                "Certificates",
                "Transportation",
                "Miscellaneous",
            ]
            if isinstance(categories, str):
                categories = [c.strip() for c in categories.split(",") if c.strip()]
            min_per_cat = int(data.get("min_per_category") or 0)
            max_per_cat = int(data["max_per_category"]) if data.get("max_per_category") not in (None, "") else None
            unit_size = int(data["unit_size"]) if data.get("unit_size") not in (None, "") else None

            res = smart_budget_partitioner(
                total_budget=total_budget,
                categories=categories,
                min_per_category=min_per_cat,
                max_per_category=max_per_cat,
                unit_size=unit_size,
            )
            return jsonify(res)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid partition input parameters."}), 400

    @app.route("/api/partition/budget/save", methods=["POST"])
    @teacher_required
    def api_partition_budget_save() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            event_id = int(data["event_id"])
            total_budget = int(data["total_budget"])
            unit_size = int(data["unit_size"])
            categories = list(data["categories"])
            amounts = [int(a) for a in data["amounts"]]
            unit_partition = [int(u) for u in data["unit_partition"]]
            min_amount = int(data.get("min_per_category", min(amounts)))
            max_amount = int(data.get("max_per_category", max(amounts)))
            unrestricted_count = int(data.get("unrestricted_count", partition_count_dp(sum(unit_partition))))
            constrained_count = int(data.get("constrained_count", 1))
            explanation = str(data.get("explanation", ""))

            if sum(amounts) != total_budget:
                return jsonify({"error": "Partition amounts do not sum to the total budget."}), 400

            models.save_budget_allocation(
                event_id=event_id,
                total_budget=total_budget,
                unit_size=unit_size,
                categories=categories,
                amounts=amounts,
                min_amount=min_amount,
                max_amount=max_amount,
                notes=explanation,
                user_id=g.user["id"],
            )
            pid = models.save_partition_record(
                user_id=g.user["id"],
                event_id=event_id,
                partition_type="budget",
                input_n=sum(unit_partition),
                unit_value=unit_size,
                unrestricted_count=unrestricted_count,
                constrained_count=constrained_count,
                constraints={"num_parts": len(categories), "min_amount": min_amount, "max_amount": max_amount},
                chosen_partition=unit_partition,
                explanation=explanation,
            )
            return jsonify({"ok": True, "partition_id": pid, "message": "Budget partition saved & expense categories updated!"})
        except (KeyError, ValueError, TypeError):
            return jsonify({"error": "Invalid budget save payload."}), 400

    @app.route("/api/partition/volunteers", methods=["POST"])
    @teacher_required
    def api_partition_volunteers() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            total = int(data.get("total_volunteers", 8))
            min_size = int(data.get("min_group_size") or 1)
            max_size = int(data["max_group_size"]) if data.get("max_group_size") not in (None, "") else None
            min_groups = int(data["min_groups"]) if data.get("min_groups") not in (None, "") else None
            max_groups = int(data["max_groups"]) if data.get("max_groups") not in (None, "") else None

            res = volunteer_group_partitioner(
                total_volunteers=total,
                min_group_size=min_size,
                max_group_size=max_size,
                min_groups=min_groups,
                max_groups=max_groups,
            )
            return jsonify(res)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid partition input parameters."}), 400

    @app.route("/api/partition/volunteers/apply", methods=["POST"])
    @teacher_required
    def api_partition_volunteers_apply() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            event_id = int(data["event_id"])
            parts = [int(x) for x in data["parts"] if int(x) > 0]
            if not parts:
                return jsonify({"error": "Partition cannot be empty."}), 400
            n = sum(parts)
            unrestricted = int(data.get("unrestricted_count", partition_count_dp(n)))
            constrained = int(data.get("constrained_count", 1))
            explanation = data.get("explanation") or explain_partition(parts, context="volunteer")

            pid = models.save_partition_record(
                user_id=g.user["id"],
                event_id=event_id,
                partition_type="volunteer",
                input_n=n,
                unit_value=1,
                unrestricted_count=unrestricted,
                constrained_count=constrained,
                constraints=data.get("constraints", {}),
                chosen_partition=parts,
                explanation=explanation,
            )
            group_ids = models.apply_volunteer_partition_groups(event_id, parts, partition_id=pid)
            return jsonify(
                {
                    "ok": True,
                    "group_count": len(group_ids),
                    "message": f"Created {len(group_ids)} volunteer group(s) from partition {' + '.join(map(str, parts))} and assigned volunteers!",
                }
            )
        except (KeyError, ValueError, TypeError):
            return jsonify({"error": "Invalid partition payload."}), 400

    @app.route("/api/partition/tasks", methods=["POST"])
    @teacher_required
    def api_partition_tasks() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            total = int(data.get("total_tasks", 6))
            num_teams = int(data["num_teams"]) if data.get("num_teams") not in (None, "") else None
            min_t = int(data.get("min_tasks_per_team") or 1)
            max_t = int(data["max_tasks_per_team"]) if data.get("max_tasks_per_team") not in (None, "") else None
            res = task_partition_generator(
                total_tasks=total,
                num_teams=num_teams,
                min_tasks_per_team=min_t,
                max_tasks_per_team=max_t,
            )
            return jsonify(res)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid partition input parameters."}), 400

    @app.route("/api/partition/tasks/apply", methods=["POST"])
    @teacher_required
    def api_partition_tasks_apply() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            event_id = int(data["event_id"])
            parts = [int(x) for x in data["parts"] if int(x) > 0]
            if not parts:
                return jsonify({"error": "Partition cannot be empty."}), 400
            n = sum(parts)
            explanation = data.get("explanation") or explain_partition(parts, context="task")
            models.save_partition_record(
                user_id=g.user["id"],
                event_id=event_id,
                partition_type="task",
                input_n=n,
                unit_value=1,
                unrestricted_count=partition_count_dp(n),
                constrained_count=int(data.get("constrained_count", 1)),
                constraints=data.get("constraints", {}),
                chosen_partition=parts,
                explanation=explanation,
            )
            updated = models.apply_task_partition_to_groups(event_id, parts)
            return jsonify(
                {
                    "ok": True,
                    "tasks_assigned": updated,
                    "message": f"Distributed {updated} task(s) across teams using partition {' + '.join(map(str, parts))}.",
                }
            )
        except (KeyError, ValueError, TypeError):
            return jsonify({"error": "Invalid partition payload."}), 400

    @app.route("/api/partition/compare", methods=["POST"])
    def api_partition_compare() -> Any:
        data = request.get_json(silent=True) or {}
        try:
            partitions = data.get("partitions", [])
            unit_value = int(data.get("unit_value", 1))
            labels = data.get("labels")
            names = data.get("names")
            result = compare_partitions(partitions, unit_value=unit_value, labels=labels, names=names)
            return jsonify(result)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid partition input parameters."}), 400

    # ------------------------------------------------------------------
    # DOWNLOADABLE REPORTS & PRINT SUMMARIES
    # ------------------------------------------------------------------

    @app.route("/reports/budget/<int:event_id>")
    @teacher_required
    def export_budget_report(event_id: int) -> Response:
        event = models.get_event_by_id(event_id)
        if not event:
            abort(404)
        budget = models.get_event_budget(event_id)
        expenses = models.get_event_expenses(event_id)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["EVENTMATE - Ramanujan Budget Allocation Report"])
        writer.writerow(["Event", event["title"]])
        writer.writerow(["Category", event["category"], "Date", event["event_date"]])
        writer.writerow(["Total Budget (INR)", event["available_budget"]])
        if budget:
            writer.writerow(["Mathematical Unit (INR)", budget["unit_size"], "Partition Notes", budget["notes"]])
        writer.writerow([])
        writer.writerow(["Expense Category", "Allocated (INR)", "Actual Spent (INR)", "Remaining (INR)", "Share (%)", "Description"])

        total_alloc = sum(e["allocated_amount"] for e in expenses) or event["available_budget"] or 1
        for ex in expenses:
            rem = ex["allocated_amount"] - ex["actual_amount"]
            pct = round((ex["allocated_amount"] / total_alloc) * 100, 1)
            writer.writerow([ex["category"], ex["allocated_amount"], ex["actual_amount"], rem, f"{pct}%", ex["description"]])

        writer.writerow([])
        writer.writerow([
            "TOTAL",
            sum(e["allocated_amount"] for e in expenses),
            sum(e["actual_amount"] for e in expenses),
            sum(e["allocated_amount"] - e["actual_amount"] for e in expenses),
            "100%",
            "",
        ])

        csv_data = output.getvalue()
        # Persist report copy into /reports/
        report_filename = f"budget_report_event_{int(event_id)}.csv"
        reports_root = os.path.realpath(app.config["REPORTS_DIR"])
        report_path = os.path.realpath(os.path.join(reports_root, report_filename))
        if not report_path.startswith(reports_root + os.sep):
            abort(400)
        with open(report_path, "w", encoding="utf-8", newline="") as f:
            f.write(csv_data)

        return Response(
            csv_data,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={report_filename}"},
        )

    @app.route("/reports/volunteers")
    @teacher_required
    def export_volunteers_report() -> Response:
        event_id = request.args.get("event_id", type=int)
        vols = models.list_volunteers(event_id=event_id)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["EVENTMATE - Volunteer Roster & Partition Group Report"])
        writer.writerow(["Volunteer Name", "Email", "Department", "Phone", "Event", "Assigned Group", "Skills", "Availability", "Status"])
        for v in vols:
            writer.writerow([
                v["full_name"],
                v["email"],
                v["department"],
                v["phone"],
                v["event_title"],
                v["group_name"] or "Unassigned",
                v["skills"],
                v["availability"],
                v["status"],
            ])

        csv_data = output.getvalue()
        filename = f"volunteers_report_{int(event_id) if event_id is not None else 'all'}.csv"
        reports_root = os.path.realpath(app.config["REPORTS_DIR"])
        report_path = os.path.realpath(os.path.join(reports_root, filename))
        if not report_path.startswith(reports_root + os.sep):
            abort(400)
        with open(report_path, "w", encoding="utf-8", newline="") as f:
            f.write(csv_data)

        return Response(
            csv_data,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(debug=debug, host="0.0.0.0", port=port)
