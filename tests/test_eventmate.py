"""
Comprehensive Test Suite for EVENTMATE.

Verifies:
1. Mathematical correctness of p(n) (p(1)=1..p(5)=7, p(10)=42, p(50)=204226, p(100)=190569292)
2. Constrained partition DP exactness vs enumeration
3. Budget, Volunteer, Task partitioners & Partition Comparison Engine
4. User registration, hashed passwords, login, logout & RBAC
5. Event creation, admin approval, student registration & confirmation codes
6. Database persistence across all 11 tables
7. All routes, JSON APIs, and downloadable CSV reports
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from algorithms.constrained_partition import (
    compare_partitions,
    count_constrained_partitions,
    generate_constrained_partitions,
    smart_budget_partitioner,
    task_partition_generator,
    volunteer_group_partitioner,
)
from algorithms.partition import (
    analyze_integer_n,
    check_ramanujan_congruences,
    conjugate_partition,
    generate_partitions,
    partition_count_dp,
    partition_count_table,
)
# The sample accounts take their passwords from the environment; fix them for the whole suite.
os.environ.setdefault("EVENTMATE_SECRET_KEY", "test-only-not-a-real-secret")  # importing `app` builds the module-level app
os.environ.setdefault("EVENTMATE_TEACHER_PASSWORD", "Teacher@123")
os.environ.setdefault("EVENTMATE_STUDENT_PASSWORD", "Student@123")

from unittest import mock

from app import create_app
from config import TestConfig


class TestRamanujanMathematics(unittest.TestCase):
    def test_verified_partition_counts(self) -> None:
        expected = {
            0: 1,
            1: 1,
            2: 2,
            3: 3,
            4: 5,
            5: 7,
            6: 11,
            7: 15,
            8: 22,
            10: 42,
            20: 627,
            50: 204226,
            100: 190569292,
        }
        table = partition_count_table(50)
        for n, val in expected.items():
            self.assertEqual(partition_count_dp(n), val, f"Mismatch for p({n})")
            if n <= 50:
                self.assertEqual(table[n], val, f"DP table mismatch for p({n})")

    def test_exact_seven_partitions_of_five(self) -> None:
        parts = generate_partitions(5)
        self.assertEqual(
            parts,
            [
                [5],
                [4, 1],
                [3, 2],
                [3, 1, 1],
                [2, 2, 1],
                [2, 1, 1, 1],
                [1, 1, 1, 1, 1],
            ],
        )

    def test_conjugate_involution(self) -> None:
        for p in generate_partitions(8):
            self.assertEqual(conjugate_partition(conjugate_partition(p)), p)

    def test_ramanujan_congruences(self) -> None:
        c4 = check_ramanujan_congruences(4)
        self.assertTrue(any(c["modulus"] == 5 and c["holds"] for c in c4))
        c5 = check_ramanujan_congruences(5)
        self.assertTrue(any(c["modulus"] == 7 and c["holds"] for c in c5))
        c6 = check_ramanujan_congruences(6)
        self.assertTrue(any(c["modulus"] == 11 and c["holds"] for c in c6))

    def test_constrained_dp_matches_enumeration(self) -> None:
        res = generate_constrained_partitions(n=12, min_part=2, max_part=5, num_parts=4, limit=500)
        self.assertEqual(res["unrestricted_count"], 77)
        self.assertEqual(res["constrained_count"], len(res["partitions"]))
        self.assertGreater(res["unrestricted_count"], res["constrained_count"])
        for p in res["partitions"]:
            self.assertEqual(sum(p), 12)
            self.assertEqual(len(p), 4)
            self.assertGreaterEqual(min(p), 2)
            self.assertLessEqual(max(p), 5)

    def test_smart_budget_partitioner(self) -> None:
        cats = ["Food", "Decoration", "Certificates", "Transportation", "Miscellaneous"]
        res = smart_budget_partitioner(
            total_budget=5000,
            categories=cats,
            min_per_category=500,
            max_per_category=2000,
            unit_size=500,
        )
        self.assertEqual(res["n_units"], 10)
        self.assertEqual(res["unrestricted_count"], 42)
        self.assertGreater(res["constrained_count"], 0)
        self.assertLess(res["constrained_count"], res["unrestricted_count"])
        for alloc in res["allocations"]:
            self.assertEqual(sum(alloc["amounts"]), 5000)
            self.assertEqual(len(alloc["amounts"]), 5)

    def test_budget_priorities_and_labelled_count(self) -> None:
        # ₹10,000 in ₹1,000 units over 3 named categories: 8 shapes, C(9,2) = 36 labelled plans
        res = smart_budget_partitioner(10000, ["Prizes", "Food", "Decor"], unit_size=1000)
        self.assertEqual(res["constrained_count"], 8)
        self.assertEqual(res["labelled_count"], 36)
        self.assertEqual(sum(a["arrangements"] for a in res["allocations"]), 36)
        self.assertFalse(res["ranking_partial"])

        # A lower-listed category with a higher priority must be able to get the most money
        res = smart_budget_partitioner(10000, ["Prizes:1", "Food:1", "Decor:3"], unit_size=1000)
        self.assertEqual(res["categories"], ["Prizes", "Food", "Decor"])
        self.assertEqual(res["priority_weights"], [1, 1, 3])
        self.assertEqual(res["allocations"][0]["amounts"], [2000, 2000, 6000])
        self.assertEqual(res["allocations"][0]["priority_fit"], 100.0)
        fits = [a["priority_fit"] for a in res["allocations"]]
        self.assertEqual(fits, sorted(fits, reverse=True))

        with self.assertRaises(ValueError):
            smart_budget_partitioner(10000, ["Prizes:high", "Food"], unit_size=1000)
        with self.assertRaises(ValueError):
            smart_budget_partitioner(10000, ["Prizes:0", "Food"], unit_size=1000)

    def test_volunteer_and_task_partitioners(self) -> None:
        v_res = volunteer_group_partitioner(8, min_group_size=2, max_group_size=5, min_groups=2, max_groups=4)
        self.assertEqual(v_res["unrestricted_count"], 22)
        self.assertGreater(v_res["constrained_count"], 0)
        for plan in v_res["plans"]:
            self.assertEqual(sum(plan["parts"]), 8)

        t_res = task_partition_generator(6, num_teams=3, min_tasks_per_team=1, max_tasks_per_team=4)
        self.assertEqual(t_res["unrestricted_count"], 11)
        self.assertEqual(t_res["constrained_count"], 3)  # [4,1,1], [3,2,1], [2,2,2]

    def test_partition_comparison(self) -> None:
        cmp_res = compare_partitions([[4, 3, 2, 1], [3, 3, 2, 2]], unit_value=500)
        self.assertEqual(len(cmp_res["options"]), 2)
        self.assertEqual(cmp_res["most_balanced"], "Option B")


class TestEventMateWebApp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_file = os.path.join(self.tmp_dir.name, "test_eventmate.db")

        class LocalTestConfig(TestConfig):
            DATABASE_PATH = self.db_file
            REPORTS_DIR = os.path.join(self.tmp_dir.name, "reports")

        self.app = create_app(LocalTestConfig)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def login_teacher(self, email: str = "teacher@eventmate.edu", password: str = "Teacher@123"):
        return self.client.post(
            "/login/teacher",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def login_student(self, email: str = "student@eventmate.edu", password: str = "Student@123"):
        return self.client.post(
            "/login/student",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def test_public_pages_render(self) -> None:
        for path in [
            "/",
            "/login",
            "/login/teacher",
            "/login/student",
            "/register",
            "/partition-calculator",
            "/partition-visualizer",
            "/ramanujan",
        ]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Failed on {path}")

    def test_separate_portals_and_strict_student_access_control(self) -> None:
        # 1. Student cannot log into Teacher Portal
        wrong_teacher = self.login_teacher("student@eventmate.edu", "Student@123")
        self.assertIn(b"Student Login Portal", wrong_teacher.data)

        # 2. Teacher cannot log into Student Portal
        wrong_student = self.login_student("teacher@eventmate.edu", "Teacher@123")
        self.assertIn(b"Teacher Login Portal", wrong_student.data)

        # 3. Student logs into Student Portal (Limited Access)
        s_resp = self.login_student()
        self.assertEqual(s_resp.status_code, 200)
        self.assertIn(b"STUDENT PORTAL", s_resp.data)

        # 4. Student can access allowed pages
        for allowed in ["/dashboard", "/events", "/events/1", "/volunteers", "/tasks", "/notifications", "/profile"]:
            r = self.client.get(allowed)
            self.assertEqual(r.status_code, 200, f"Student blocked from allowed route {allowed}")

        # 5. Student is strictly blocked from Teacher-only routes & APIs
        for blocked_page in ["/budget", "/events/create", "/venues", "/admin", "/reports/budget/1", "/reports/volunteers"]:
            r = self.client.get(blocked_page, follow_redirects=True)
            self.assertIn(b"Access denied", r.data, f"Student was NOT blocked from {blocked_page}")

        for blocked_api, payload in [
            ("/api/partition/budget", {"total_budget": 5000, "unit_size": 500}),
            ("/api/partition/volunteers", {"total_volunteers": 8}),
            ("/api/partition/tasks", {"total_tasks": 6}),
            ("/api/partition/volunteers/apply", {"event_id": 1, "parts": [4, 4]}),
            ("/api/partition/tasks/apply", {"event_id": 1, "parts": [3, 3]}),
        ]:
            r = self.client.post(blocked_api, json=payload)
            self.assertEqual(r.status_code, 403, f"Student API access was not 403 on {blocked_api}")

    def test_register_login_logout_and_password_hashing(self) -> None:
        resp = self.client.post(
            "/register",
            data={
                "full_name": "Test Ramanujan Student",
                "email": "newstudent@eventmate.edu",
                "password": "StrongPassword123",
                "confirm_password": "StrongPassword123",
                "role": "student",
                "department": "Mathematics",
                "phone": "9999988888",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Test Ramanujan Student", resp.data)

        # Verify password is NOT stored in plaintext
        with self.app.app_context():
            from database.models import get_user_by_email

            u = get_user_by_email("newstudent@eventmate.edu")
            self.assertIsNotNone(u)
            self.assertNotEqual(u["password_hash"], "StrongPassword123")

        # Student must be blocked from Teacher Control Center
        admin_resp = self.client.get("/admin", follow_redirects=True)
        self.assertIn(b"Access denied", admin_resp.data)

        # Logout
        out_resp = self.client.post("/logout", follow_redirects=True)
        self.assertIn(b"safely signed out", out_resp.data)

    def test_end_to_end_teacher_full_access_and_student_flow(self) -> None:
        # 1. Login via Teacher Portal (Full Access) and create event
        t_login = self.login_teacher()
        self.assertIn(b"TEACHER PORTAL", t_login.data)

        create_resp = self.client.post(
            "/events/create",
            data={
                "title": "Ramanujan Math Fest 2026",
                "description": "Campus mathematical modeling and hackathon celebration.",
                "category": "Technical Event",
                "event_date": "2026-12-28",
                "start_time": "09:30",
                "end_time": "16:30",
                "venue_id": "1",
                "expected_participants": "150",
                "available_budget": "6000",
                "required_volunteers": "8",
                "registration_deadline": "2026-12-25",
            },
            follow_redirects=True,
        )
        self.assertEqual(create_resp.status_code, 200)
        self.assertIn(b"Ramanujan Math Fest 2026", create_resp.data)

        # 2. Save budget partition via API
        b_save = self.client.post(
            "/api/partition/budget/save",
            json={
                "event_id": 1,
                "total_budget": 5000,
                "unit_size": 500,
                "categories": ["Food", "Decoration", "Certificates", "Transportation", "Miscellaneous"],
                "amounts": [1500, 1000, 1000, 1000, 500],
                "unit_partition": [3, 2, 2, 2, 1],
                "unrestricted_count": 42,
                "constrained_count": 7,
                "explanation": "Balanced 5-category partition",
            },
        )
        self.assertEqual(b_save.status_code, 200)
        self.assertTrue(b_save.get_json()["ok"])

        # 3. Apply volunteer partition via API
        v_apply = self.client.post(
            "/api/partition/volunteers/apply",
            json={"event_id": 1, "parts": [4, 4], "unrestricted_count": 22, "constrained_count": 5},
        )
        self.assertEqual(v_apply.status_code, 200)
        self.assertEqual(v_apply.get_json()["group_count"], 2)

        # 4. Apply task partition via API
        t_apply = self.client.post(
            "/api/partition/tasks/apply",
            json={"event_id": 1, "parts": [3, 3], "constrained_count": 3},
        )
        self.assertEqual(t_apply.status_code, 200)
        self.assertGreater(t_apply.get_json()["tasks_assigned"], 0)

        # 5. Export CSV reports
        rep_b = self.client.get("/reports/budget/1")
        self.assertEqual(rep_b.status_code, 200)
        self.assertIn(b"EVENTMATE - Ramanujan Budget Allocation Report", rep_b.data)

        rep_v = self.client.get("/reports/volunteers?event_id=1")
        self.assertEqual(rep_v.status_code, 200)
        self.assertIn(b"EVENTMATE - Volunteer Roster", rep_v.data)

        # 6. Teacher can access ALL authenticated views including /admin
        for path in [
            "/dashboard",
            "/events",
            "/events/1",
            "/budget",
            "/volunteers",
            "/tasks",
            "/venues",
            "/notifications",
            "/admin",
            "/profile",
        ]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Teacher view failed: {path}")

        # 7. Switch to Student Portal and register for event 2
        self.client.post("/logout")
        self.login_student()
        reg_resp = self.client.post("/events/2/register", follow_redirects=True)
        self.assertEqual(reg_resp.status_code, 200)
        self.assertIn(b"EVTM-", reg_resp.data)

    def test_math_apis(self) -> None:
        # Public math APIs
        r1 = self.client.post("/api/partition/analyze", json={"n": 5})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.get_json()["p_n"], 7)

        r2 = self.client.post("/api/partition/constrained", json={"n": 10, "min_part": 1, "max_part": 4, "num_parts": 4})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.get_json()["unrestricted_count"], 42)

        r6 = self.client.post("/api/partition/compare", json={"partitions": [[4, 3, 2, 1], [3, 3, 2, 2]], "unit_value": 500})
        self.assertEqual(r6.status_code, 200)
        self.assertEqual(r6.get_json()["most_balanced"], "Option B")

        # Teacher-only partition APIs
        self.login_teacher()
        r3 = self.client.post("/api/partition/budget", json={"total_budget": 5000, "unit_size": 500})
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.get_json()["n_units"], 10)

        r4 = self.client.post("/api/partition/volunteers", json={"total_volunteers": 8, "min_group_size": 2})
        self.assertEqual(r4.status_code, 200)
        self.assertEqual(r4.get_json()["unrestricted_count"], 22)

        r5 = self.client.post("/api/partition/tasks", json={"total_tasks": 6, "num_teams": 3})
        self.assertEqual(r5.status_code, 200)
        self.assertEqual(r5.get_json()["constrained_count"], 3)

    def test_csrf_protection_with_production_config(self) -> None:
        import re
        from config import Config

        tmp_csrf = tempfile.TemporaryDirectory()
        try:
            class CsrfProdConfig(Config):
                DATABASE_PATH = os.path.join(tmp_csrf.name, "csrf_test.db")
                REPORTS_DIR = os.path.join(tmp_csrf.name, "reports")
                WTF_CSRF_ENABLED = True

            csrf_app = create_app(CsrfProdConfig)
            client = csrf_app.test_client()

            login_page = client.get("/login/teacher")
            self.assertEqual(login_page.status_code, 200)
            m = re.search(r'name="csrf_token" value="([0-9a-f]+)"', login_page.data.decode("utf-8"))
            self.assertIsNotNone(m)
            tok = m.group(1)

            # Login via Teacher Portal with valid CSRF token
            logged_in = client.post(
                "/login/teacher",
                data={"csrf_token": tok, "email": "teacher@eventmate.edu", "password": "Teacher@123"},
                follow_redirects=True,
            )
            self.assertEqual(logged_in.status_code, 200)
            self.assertIn(b"Dr. Meenakshi Raman", logged_in.data)

            # Fetch updated meta csrf-token after login session regeneration
            budget_page = client.get("/budget")
            m2 = re.search(r'name="csrf-token" content="([0-9a-f]+)"', budget_page.data.decode("utf-8"))
            self.assertIsNotNone(m2)
            tok2 = m2.group(1)

            # JSON API succeeds with valid header token and rejects invalid token
            bad_api = client.post("/api/partition/budget", json={"total_budget": 5000}, headers={"X-CSRF-Token": "wrong"})
            self.assertEqual(bad_api.status_code, 400)

            good_api = client.post(
                "/api/partition/budget",
                json={"total_budget": 5000, "unit_size": 500},
                headers={"X-CSRF-Token": tok2},
            )
            self.assertEqual(good_api.status_code, 200)
            self.assertEqual(good_api.get_json()["unrestricted_count"], 42)
        finally:
            tmp_csrf.cleanup()

    def test_command_palette_events_requires_login(self) -> None:
        self.assertEqual(self.client.get("/api/palette").status_code, 302)
        self.login_student()
        resp = self.client.get("/api/palette")
        self.assertEqual(resp.status_code, 200)
        rows = resp.get_json()
        self.assertTrue(rows and {"id", "title", "category", "date"} <= set(rows[0]))

    def test_refuses_to_start_without_secret_key(self) -> None:
        class NoKey(TestConfig):
            SECRET_KEY = None

        with mock.patch.dict(os.environ, {"FLASK_DEBUG": "false"}):
            with self.assertRaises(RuntimeError):
                create_app(NoKey)

    def test_demo_panel_hidden_outside_dev_and_env_password_applies(self) -> None:
        class Prod(TestConfig):
            TESTING = False
            DATABASE_PATH = self.db_file
            REPORTS_DIR = os.path.join(self.tmp_dir.name, "reports")

        with mock.patch.dict(os.environ, {"FLASK_DEBUG": "false", "EVENTMATE_TEACHER_PASSWORD": "New-Teacher-Pass-77"}):
            app = create_app(Prod)  # existing sample DB gets the env password applied
            client = app.test_client()
            page = client.get("/login/teacher").get_data(as_text=True)
            self.assertNotIn("Demo Teacher Credentials", page)
            self.assertNotIn("Teacher@123", page)
            ok = client.post("/login/teacher", data={"email": "teacher@eventmate.edu", "password": "New-Teacher-Pass-77", "csrf_token": ""}, follow_redirects=True)
            self.assertIn(b"Teacher Dashboard", ok.data)
            old = app.test_client().post("/login/teacher", data={"email": "teacher@eventmate.edu", "password": "Teacher@123"}, follow_redirects=True)
            self.assertNotIn(b"Teacher Dashboard", old.data)

    def test_demo_panel_shows_current_env_password_when_switched_on(self) -> None:
        class Prod(TestConfig):
            TESTING = False
            DATABASE_PATH = self.db_file
            REPORTS_DIR = os.path.join(self.tmp_dir.name, "reports")

        env = {"FLASK_DEBUG": "false", "EVENTMATE_SHOW_DEMO_LOGINS": "true", "EVENTMATE_STUDENT_PASSWORD": "Show-Me-Student-42"}
        with mock.patch.dict(os.environ, env):
            page = create_app(Prod).test_client().get("/login/student").get_data(as_text=True)
        self.assertIn("Demo Student Credentials", page)
        self.assertIn("Show-Me-Student-42", page)
        self.assertNotIn("Student@123", page)

    def test_self_signup_cannot_choose_teacher_role(self) -> None:
        self.client.post(
            "/register",
            data={
                "full_name": "Sneaky Student",
                "email": "sneaky@eventmate.edu",
                "password": "StrongPassword123",
                "confirm_password": "StrongPassword123",
                "role": "teacher",  # tampered form field must be ignored
            },
            follow_redirects=True,
        )
        with self.app.app_context():
            from database.models import get_user_by_email

            self.assertEqual(get_user_by_email("sneaky@eventmate.edu")["role"], "student")
        self.assertIn(b"Access denied", self.client.get("/admin", follow_redirects=True).data)
        self.assertNotIn(b'value="teacher"', self.client.get("/register").data)

    def test_audit_log_records_approvals_role_changes_and_edits(self) -> None:
        self.login_teacher()
        with self.app.app_context():
            from database.models import get_event_by_id, get_user_by_email

            status_before = get_event_by_id(1)["status"]
            student_id = get_user_by_email("student@eventmate.edu")["id"]

        self.client.post("/events/1/status", data={"status": "rejected"})
        self.client.post("/admin", data={"action": "update_user", "user_id": student_id, "role": "teacher"})
        self.client.post("/profile", data={"action": "change_password", "current_password": "Teacher@123",
                                          "new_password": "Teacher@456"})
        self.client.post("/api/partition/budget", json={"total_budget": 5000, "unit_size": 500})  # preview only

        with self.app.app_context():
            from database.models import list_audit_logs

            logs = {entry["action"]: entry for entry in list_audit_logs()}

        approval = logs["change_event_status"]
        self.assertEqual(approval["user_email"], "teacher@eventmate.edu")
        self.assertEqual(approval["details"]["status_before"], status_before)
        self.assertEqual(approval["details"]["fields"]["status"], "rejected")
        self.assertEqual(approval["details"]["event_id"], 1)

        role_change = logs["admin_panel"]
        self.assertEqual(role_change["details"]["target_email"], "student@eventmate.edu")
        self.assertEqual(role_change["details"]["role_before"], "student")
        self.assertEqual(role_change["details"]["fields"]["role"], "teacher")

        pw_change = logs["profile_page"]["details"]["fields"]
        self.assertEqual(pw_change["current_password"], "[redacted]")
        self.assertEqual(pw_change["new_password"], "[redacted]")
        self.assertNotIn("api_partition_budget", logs)

        admin_page = self.client.get("/admin").data.decode("utf-8")
        self.assertIn("Audit Log", admin_page)
        self.assertNotIn("Teacher@456", admin_page)


if __name__ == "__main__":
    unittest.main()
