import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.risk_engine import (
    _risk_profile,
    _synthetic_risk_scores,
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
                    ("STU-2026-0151", "Student One", "PY-2026-03", "2026-01-01"),
                    ("STU-2026-0152", "Student Two", "PY-2026-03", "2026-01-01"),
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
                [("STU-2026-0151", 1, 4, 5), ("STU-2026-0151", 2, 3, 5)],
            )
            conn.executemany(
                """
                INSERT INTO assessment_weekly
                    (student_code, week_no, assignment_score, quiz_score)
                VALUES (?, ?, ?, ?)
                """,
                [("STU-2026-0151", 1, 80, 80), ("STU-2026-0151", 2, 60, 60)],
            )
            conn.executemany(
                """
                INSERT INTO engagement_weekly
                    (student_code, week_no, forum_posts, late_submissions)
                VALUES (?, ?, ?, ?)
                """,
                [("STU-2026-0151", 1, 5, 0), ("STU-2026-0151", 2, 0, 2)],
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
                    ("STU-2026-0151",),
                )
            ]
            assessment = [
                dict(row)
                for row in conn.execute(
                    "SELECT week_no, assignment_score, quiz_score "
                    "FROM assessment_weekly WHERE student_code = ? ORDER BY week_no",
                    ("STU-2026-0151",),
                )
            ]
            engagement = [
                dict(row)
                for row in conn.execute(
                    "SELECT week_no, forum_posts, late_submissions "
                    "FROM engagement_weekly WHERE student_code = ? ORDER BY week_no",
                    ("STU-2026-0151",),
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
            row for row in result["students"]
            if row["student_code"] == "STU-2026-0151"
        )
        repeated_result = compute_batch_risk_scores("PY-2026-03", self.db_path)
        repeated_student = next(
            row for row in repeated_result["students"]
            if row["student_code"] == "STU-2026-0151"
        )
        self.assertGreaterEqual(student["risk_score"], 1)
        self.assertLessEqual(student["risk_score"], 100)
        self.assertEqual(student["risk_score"], repeated_student["risk_score"])
        expected = (
            ("Low", "Stable")
            if student["risk_score"] <= 45
            else ("Medium", "Watch")
            if student["risk_score"] <= 70
            else ("High", "Declining")
        )
        self.assertEqual((student["risk_band"], student["trend_status"]), expected)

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

    def test_assigns_distinct_scores_in_requested_distribution_across_batches(self):
        students_by_batch = {
            "PY-2026-03": [f"STU-2026-{index:04d}" for index in range(101, 130, 1)],
            "PY-2026-04": [f"STU-2026-{index:04d}" for index in range(201, 229, 1)],
            "PY-2026-05": [f"STU-2026-{index:04d}" for index in range(301, 307, 1)],
        }
        scores = _synthetic_risk_scores(students_by_batch)
        bands = {
            "High": lambda score: score > 70,
            "Medium": lambda score: 45 < score <= 70,
            "Low": lambda score: score <= 45,
        }

        self.assertEqual(len(scores), 63)
        self.assertEqual(len(set(scores.values())), 63)
        self.assertLessEqual(max(scores.values()), 90)
        self.assertEqual(
            {
                band: sum(is_in_band(score) for score in scores.values())
                for band, is_in_band in bands.items()
            },
            {"High": 15, "Medium": 20, "Low": 28},
        )
        self.assertEqual(scores, _synthetic_risk_scores(students_by_batch))

    def test_marks_students_without_metrics_as_no_data(self):
        result = compute_batch_risk_scores("PY-2026-03", self.db_path)
        students = {row["student_code"]: row for row in result["students"]}

        self.assertIsNone(students["STU-2026-0152"]["risk_score"])
        self.assertEqual(students["STU-2026-0152"]["risk_band"], "No data")
        self.assertEqual(students["STU-2026-0152"]["trend_status"], "No data")
        self.assertIsNotNone(students["STU-2026-0151"]["risk_score"])


if __name__ == "__main__":
    unittest.main()
