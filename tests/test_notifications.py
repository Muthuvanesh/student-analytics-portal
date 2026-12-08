import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.notifications import (
    compute_metric_batch_risks,
    ensure_workflow_tables,
    process_risk_alerts,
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
        conn = sqlite3.connect(self.db_path)
        try:
            alert_count = conn.execute(
                "SELECT COUNT(*) FROM high_risk_alerts"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(alert_count, 2)


if __name__ == "__main__":
    unittest.main()
