import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.risk_engine import (
    _risk_profile,
    calculate_risk_score,
    compute_batch_risk_scores,
    init_db,
)


def _metrics_for_risk_score(score):
    return (
        [{"week_no": 1, "sessions_attended": 100 - score, "sessions_held": 100}],
        [{
            "week_no": 1,
            "assignment_score": 100 - score,
            "quiz_score": 100 - score,
        }],
        [{
            "week_no": 1,
            "forum_posts": 5 * (1 - score / 100),
            "late_submissions": 2 * score / 100,
        }],
    )


class RiskEngineTests(unittest.TestCase):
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
                    enrolled_on TEXT,
                    email TEXT
                )
            """)
            conn.executemany(
                """
                INSERT INTO students_identity (student_code, full_name, batch_id, enrolled_on)
                VALUES (?, ?, ?, ?)
                """,
                [
                    ("STU-101", "Student One", "PY-2026-03", "2026-01-01"),
                    ("STU-102", "Student Two", "PY-2026-03", "2026-01-01"),
                ],
            )
            conn.commit()
        finally:
            conn.close()

        init_db(self.db_path)
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executemany(
                """
                INSERT INTO attendance_weekly
                    (student_code, week_no, sessions_attended, sessions_held)
                VALUES (?, ?, ?, ?)
                """,
                [("STU-101", 1, 4, 5), ("STU-101", 2, 3, 5)],
            )
            conn.executemany(
                """
                INSERT INTO assessment_weekly
                    (student_code, week_no, assignment_score, quiz_score)
                VALUES (?, ?, ?, ?)
                """,
                [("STU-101", 1, 80, 80), ("STU-101", 2, 60, 60)],
            )
            conn.executemany(
                """
                INSERT INTO engagement_weekly
                    (student_code, week_no, forum_posts, late_submissions)
                VALUES (?, ?, ?, ?)
                """,
                [("STU-101", 1, 5, 0), ("STU-101", 2, 0, 2)],
            )
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_calculates_latest_risk_and_band_based_trend(self):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            attendance = [
                dict(row)
                for row in conn.execute(
                    "SELECT week_no, sessions_attended, sessions_held "
                    "FROM attendance_weekly WHERE student_code = ? ORDER BY week_no",
                    ("STU-101",),
                )
            ]
            assessment = [
                dict(row)
                for row in conn.execute(
                    "SELECT week_no, assignment_score, quiz_score "
                    "FROM assessment_weekly WHERE student_code = ? ORDER BY week_no",
                    ("STU-101",),
                )
            ]
            engagement = [
                dict(row)
                for row in conn.execute(
                    "SELECT week_no, forum_posts, late_submissions "
                    "FROM engagement_weekly WHERE student_code = ? ORDER BY week_no",
                    ("STU-101",),
                )
            ]
        finally:
            conn.close()

        score, band, declining, week, _ = calculate_risk_score(
            attendance, assessment, engagement
        )

        self.assertEqual((score, band, declining, week), (52.0, "Medium", False, 2))
        result = compute_batch_risk_scores("PY-2026-03", self.db_path)
        student = next(
            row for row in result["students"] if row["student_code"] == "STU-101"
        )
        self.assertEqual(student["trend_status"], "Watch")

    def test_assigns_bands_and_trends_at_score_boundaries(self):
        for score, expected_band, expected_trend, expected_warning in (
            (45, "Low", "Stable", False),
            (45.1, "Medium", "Watch", False),
            (70, "Medium", "Watch", False),
            (70.1, "High", "Declining", True),
        ):
            with self.subTest(score=score):
                attendance, assessment, engagement = _metrics_for_risk_score(score)
                profile = _risk_profile(attendance, assessment, engagement)

                self.assertEqual(profile["risk_band"], expected_band)
                self.assertEqual(profile["trend_status"], expected_trend)
                self.assertEqual(profile["trend_warning"], expected_warning)

    def test_marks_students_without_metrics_as_no_data(self):
        result = compute_batch_risk_scores("PY-2026-03", self.db_path)
        students = {row["student_code"]: row for row in result["students"]}

        self.assertIsNone(students["STU-102"]["risk_score"])
        self.assertEqual(students["STU-102"]["risk_band"], "No data")
        self.assertEqual(students["STU-102"]["trend_status"], "No data")
        self.assertEqual(students["STU-101"]["trend_status"], "Watch")


if __name__ == "__main__":
    unittest.main()
