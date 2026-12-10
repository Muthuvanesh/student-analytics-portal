import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.notifications import (
    _unique_one_decimal_values,
    complete_staff_action,
    compute_metric_batch_risks,
    create_student_referral,
    ensure_workflow_tables,
    get_student_support_statuses,
    high_risk_review_students,
    process_risk_alerts,
    record_counselor_decision,
)


class RiskNotificationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "academy.db")
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("""
                CREATE TABLE students_identity (
                    student_code TEXT PRIMARY KEY,
                    full_name TEXT,
                    batch_id TEXT,
                    enrolled_on TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE attendance_weekly (
                    student_code TEXT,
                    week_no INTEGER,
                    sessions_attended INTEGER,
                    sessions_held INTEGER
                )
            """)
            conn.execute("""
                CREATE TABLE assessment_weekly (
                    student_code TEXT,
                    week_no INTEGER,
                    assignment_score INTEGER,
                    quiz_score INTEGER
                )
            """)
            conn.execute("""
                CREATE TABLE engagement_weekly (
                    student_code TEXT,
                    week_no INTEGER,
                    forum_posts INTEGER,
                    late_submissions INTEGER
                )
            """)
            conn.execute(
                """
                INSERT INTO students_identity
                    (student_code, full_name, batch_id, enrolled_on)
                VALUES ('STU-1', 'Student One', 'BATCH-1', '2026-01-01')
                """
            )
            conn.execute(
                """
                INSERT INTO attendance_weekly VALUES ('STU-1', 1, 0, 5)
                """
            )
            conn.execute(
                """
                INSERT INTO assessment_weekly VALUES ('STU-1', 1, 20, 20)
                """
            )
            conn.execute(
                """
                INSERT INTO engagement_weekly VALUES ('STU-1', 1, 0, 2)
                """
            )
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_metric_risk_uses_latest_actual_metrics(self):
        student = compute_metric_batch_risks("BATCH-1", self.db_path)[0]

        self.assertEqual(student["student_code"], "STU-1")
        self.assertEqual(student["latest_week"], 1)
        self.assertEqual(student["risk_band"], "High")
        self.assertGreater(student["risk_score"], 70)
        self.assertFalse(student["illustrative_variation"])

    def test_synthetic_display_values_are_unique_to_one_decimal(self):
        raw_values = {
            (f"STU-{index // 4:03d}", index % 4 + 1): 50.0
            for index in range(200)
        }

        assigned = _unique_one_decimal_values(raw_values)

        self.assertEqual(len(assigned), 200)
        self.assertEqual(len(set(assigned.values())), 200)
        self.assertTrue(
            all(0 <= value <= 100 and round(value, 1) == value
                for value in assigned.values())
        )
        self.assertEqual(assigned, _unique_one_decimal_values(raw_values))

    def test_synthetic_metric_risk_is_marked_illustrative(self):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO students_identity
                    (student_code, full_name, batch_id, enrolled_on)
                VALUES ('STU-2', 'Synthetic Student 2', 'BATCH-1', '2026-01-01')
                """
            )
            conn.execute(
                """
                INSERT INTO students_identity
                    (student_code, full_name, batch_id, enrolled_on)
                VALUES ('STU-3', 'Synthetic Student 3', 'BATCH-1', '2026-01-01')
                """
            )
            conn.execute(
                """
                INSERT INTO attendance_weekly VALUES ('STU-2', 1, 4, 5)
                """
            )
            conn.execute(
                """
                INSERT INTO assessment_weekly VALUES ('STU-2', 1, 80, 80)
                """
            )
            conn.execute(
                """
                INSERT INTO engagement_weekly VALUES ('STU-2', 1, 5, 0)
                """
            )
            conn.execute(
                """
                INSERT INTO attendance_weekly VALUES ('STU-3', 1, 4, 5)
                """
            )
            conn.execute(
                """
                INSERT INTO assessment_weekly VALUES ('STU-3', 1, 80, 80)
                """
            )
            conn.execute(
                """
                INSERT INTO engagement_weekly VALUES ('STU-3', 1, 5, 0)
                """
            )
            conn.commit()
        finally:
            conn.close()

        students = {
            student["student_code"]: student
            for student in compute_metric_batch_risks("BATCH-1", self.db_path)
        }

        self.assertFalse(students["STU-1"]["illustrative_variation"])
        self.assertTrue(students["STU-2"]["illustrative_variation"])
        self.assertTrue(students["STU-3"]["illustrative_variation"])
        for field in ("risk_score", "attendance_risk", "academic_risk", "engagement_risk"):
            values = [
                students[code]["risk_score"]
                if field == "risk_score"
                else students[code]["factors"][field]
                for code in ("STU-2", "STU-3")
            ]
            self.assertEqual(len(set(values)), 2, field)

    def test_high_risk_review_includes_metric_and_dashboard_high_students(self):
        students = [
            {"student_code": "METRIC-HIGH", "batch_id": "BATCH-1"},
            {"student_code": "DASHBOARD-HIGH", "batch_id": "BATCH-1"},
            {"student_code": "BOTH-HIGH", "batch_id": "BATCH-1"},
            {"student_code": "LOW", "batch_id": "BATCH-1"},
        ]
        metric_by_code = {
            "METRIC-HIGH": {"risk_band": "High", "risk_score": 81.2},
            "DASHBOARD-HIGH": {"risk_band": "Low", "risk_score": 32.4},
            "BOTH-HIGH": {"risk_band": "High", "risk_score": 77.1},
            "LOW": {"risk_band": "Low", "risk_score": 20.0},
        }
        dashboard_by_code = {
            "METRIC-HIGH": {"risk_band": "Low", "risk_score": 30},
            "DASHBOARD-HIGH": {"risk_band": "High", "risk_score": 84},
            "BOTH-HIGH": {"risk_band": "High", "risk_score": 75},
            "LOW": {"risk_band": "Low", "risk_score": 15},
        }

        review_students = high_risk_review_students(
            students,
            metric_by_code,
            dashboard_by_code,
        )

        self.assertEqual(
            [student["student_code"] for student in review_students],
            ["METRIC-HIGH", "DASHBOARD-HIGH", "BOTH-HIGH"],
        )
        self.assertEqual(
            [student["risk_source"] for student in review_students],
            ["Metric", "Dashboard demo", "Metric and dashboard"],
        )
        self.assertEqual(
            [student["review_score"] for student in review_students],
            [81.2, 84, 77.1],
        )

    def test_existing_followups_gain_action_field_without_losing_records(self):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("""
                CREATE TABLE counselor_followups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_code TEXT NOT NULL,
                    counselor_username TEXT NOT NULL,
                    note TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute(
                """
                INSERT INTO counselor_followups
                    (student_code, counselor_username, note, outcome, created_at)
                VALUES ('STU-1', 'counselor1', 'Initial check-in', 'Contact attempted', '2026-01-01')
                """
            )
            ensure_workflow_tables(conn)
            row = conn.execute(
                """
                SELECT counselor_username, action_taken, note, outcome
                FROM counselor_followups
                WHERE student_code = 'STU-1'
                """
            ).fetchone()
        finally:
            conn.close()

        self.assertEqual(
            row,
            ("counselor1", "", "Initial check-in", "Contact attempted"),
        )

    def test_alerts_only_send_on_entry_to_high_and_retry_failures(self):
        student = {
            "student_code": "STU-1",
            "risk_score": 80.0,
            "risk_band": "High",
            "latest_week": 1,
        }
        settings = {
            "RISK_ALERT_EMAIL_TO": "counselor@example.org",
            "SMTP_HOST": "smtp.example.org",
            "SMTP_FROM": "alerts@example.org",
            "SLACK_WEBHOOK_URL": "https://hooks.slack.invalid/test",
        }
        with patch.dict("os.environ", settings, clear=True):
            with patch(
                "app.notifications._send_email_alert",
                side_effect=[OSError("temporary"), None],
            ) as email_sender, patch(
                "app.notifications._send_slack_alert"
            ) as slack_sender:
                first = process_risk_alerts(
                    "BATCH-1", [student], self.db_path
                )
                self.assertEqual(first["created"], 1)
                self.assertTrue(first["failures"])

                repeated = process_risk_alerts(
                    "BATCH-1", [student], self.db_path
                )
                self.assertEqual(repeated["created"], 0)
                self.assertFalse(repeated["failures"])

                self.assertEqual(email_sender.call_count, 2)
                self.assertEqual(slack_sender.call_count, 1)
                self.assertEqual(
                    email_sender.call_args_list[0].args[0]["student_code"],
                    "STU-1",
                )

                conn = sqlite3.connect(self.db_path)
                try:
                    alert_count = conn.execute(
                        "SELECT COUNT(*) FROM high_risk_alerts"
                    ).fetchone()[0]
                    statuses = conn.execute(
                        "SELECT email_status, slack_status FROM high_risk_alerts"
                    ).fetchone()
                finally:
                    conn.close()
                self.assertEqual(alert_count, 1)
                self.assertEqual(statuses, ("sent", "sent"))

    def test_reentering_high_after_medium_creates_a_new_alert(self):
        with patch.dict("os.environ", {}, clear=True):
            high = {
                "student_code": "STU-1",
                "risk_score": 80.0,
                "risk_band": "High",
                "latest_week": 1,
            }
            medium = {**high, "risk_score": 60.0, "risk_band": "Medium"}
            process_risk_alerts("BATCH-1", [high], self.db_path)
            process_risk_alerts("BATCH-1", [medium], self.db_path)
            summary = process_risk_alerts("BATCH-1", [high], self.db_path)

        self.assertEqual(summary["created"], 1)
        self.assertEqual(summary["failures"], [])
        conn = sqlite3.connect(self.db_path)
        try:
            alert_count = conn.execute(
                "SELECT COUNT(*) FROM high_risk_alerts"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(alert_count, 2)

    def test_referral_counselor_decision_and_staff_completion_flow(self):
        conn = sqlite3.connect(self.db_path)
        try:
            self.assertEqual(
                get_student_support_statuses(conn, ["STU-1"]),
                {"STU-1": "Not referred"},
            )

            ok, _ = create_student_referral(
                conn,
                "STU-1",
                "staff_admin",
                "Missed two consecutive sessions",
                "2026-12-09 10:00:00 IST",
            )
            self.assertTrue(ok)
            duplicate_ok, _ = create_student_referral(
                conn,
                "STU-1",
                "staff_admin",
                "Duplicate referral",
                "2026-12-09 10:05:00 IST",
            )
            self.assertFalse(duplicate_ok)
            self.assertEqual(
                get_student_support_statuses(conn, ["STU-1"]),
                {"STU-1": "Pending Counselor"},
            )

            decided_ok, _ = record_counselor_decision(
                conn,
                "STU-1",
                "counselor1",
                "Attendance Recovery Plan",
                "Approve 5-day extension and schedule weekly check-in",
                "Academic support plan agreed",
                "Private counseling detail not for staff",
                True,
                "2026-12-09 10:15:00 IST",
            )
            self.assertTrue(decided_ok)
            referral_status = conn.execute(
                "SELECT status, resolved_by FROM student_referrals WHERE student_code = 'STU-1'"
            ).fetchone()
            self.assertEqual(referral_status, ("Decision Issued", "counselor1"))
            self.assertEqual(
                get_student_support_statuses(conn, ["STU-1"]),
                {"STU-1": "Action pending: Attendance Recovery Plan"},
            )

            followup_id = conn.execute(
                "SELECT id FROM counselor_followups WHERE student_code = 'STU-1' ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
            completed_ok, _ = complete_staff_action(
                conn,
                followup_id,
                "staff_admin",
                "Extension granted and check-in scheduled",
                "2026-12-09 10:30:00 IST",
            )
            self.assertTrue(completed_ok)
            self.assertEqual(
                get_student_support_statuses(conn, ["STU-1"]),
                {"STU-1": "Completed: Attendance Recovery Plan"},
            )
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
