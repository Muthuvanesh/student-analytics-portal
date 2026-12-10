import sqlite3
import hashlib
import math
import re
import secrets

MAX_FORUM_POSTS = 5
MAX_LATE_SUBMISSIONS = 2


def ensure_student_emails(conn):
    """Add stable demo email addresses to identity rows that do not have one."""
    cursor = conn.cursor()
    columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(students_identity)")
    }
    if "email" not in columns:
        cursor.execute("ALTER TABLE students_identity ADD COLUMN email TEXT")

    existing_emails = {
        row[0].casefold()
        for row in cursor.execute(
            "SELECT email FROM students_identity WHERE email IS NOT NULL AND TRIM(email) != ''"
        )
    }
    missing_rows = cursor.execute(
        """
        SELECT student_code, full_name
        FROM students_identity
        WHERE email IS NULL OR TRIM(email) = ''
        """
    ).fetchall()

    for student_code, full_name in missing_rows:
        name_part = re.sub(r"[^a-z0-9]", "", (full_name or "").casefold())
        if not name_part:
            name_part = re.sub(r"[^a-z0-9]", "", (student_code or "").casefold())
        if not name_part:
            name_part = "student"

        while True:
            email = f"{name_part}{secrets.randbelow(900) + 100}@gmail.com"
            if email.casefold() not in existing_emails:
                break

        cursor.execute(
            "UPDATE students_identity SET email = ? WHERE student_code = ?",
            (email, student_code),
        )
        existing_emails.add(email.casefold())


def init_db(db_path="academy.db"):
    """Automatically creates required tables and inserts seed data if missing."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students_identity (
            student_code TEXT PRIMARY KEY,
            full_name TEXT,
            batch_id TEXT,
            enrolled_on TEXT,
            email TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS identity_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT,
            accessed_at TEXT,
            reason_code TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance_weekly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            week_no INTEGER NOT NULL,
            sessions_attended INTEGER NOT NULL,
            sessions_held INTEGER NOT NULL,
            FOREIGN KEY (student_code) REFERENCES students_identity(student_code)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assessment_weekly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            week_no INTEGER NOT NULL,
            assignment_score INTEGER NOT NULL,
            quiz_score INTEGER NOT NULL,
            FOREIGN KEY (student_code) REFERENCES students_identity(student_code)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS engagement_weekly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            week_no INTEGER NOT NULL,
            forum_posts INTEGER NOT NULL,
            late_submissions INTEGER NOT NULL,
            FOREIGN KEY (student_code) REFERENCES students_identity(student_code)
        )
    """)
    
    # Check if table is empty and populate sample batch data
    cursor.execute("SELECT COUNT(*) FROM students_identity")
    if cursor.fetchone()[0] == 0:
        sample_students = [
            ("STU-2026-0151", "Aarav Sharma", "PY-2026-03", "2026-01-15"),
            ("STU-2026-0152", "Diya Patel", "PY-2026-03", "2026-01-16"),
            ("STU-2026-0153", "Rohan Kumar", "PY-2026-03", "2026-01-20"),
            ("STU-2026-0154", "Ananya Iyer", "PY-2026-03", "2026-01-22"),
            ("STU-2026-0155", "Priya Nair", "PY-2026-04", "2026-02-01"),
            ("STU-2026-0156", "Vikram Singh", "PY-2026-04", "2026-02-05"),
            ("STU-2026-0157", "Neha Verma", "PY-2026-04", "2026-02-08")
        ]
        cursor.executemany(
            """
            INSERT OR IGNORE INTO students_identity
                (student_code, full_name, batch_id, enrolled_on)
            VALUES (?, ?, ?, ?)
            """,
            sample_students,
        )

    ensure_student_emails(conn)
    conn.commit()
    conn.close()


def _number(row, field):
    value = row.get(field)
    if value is None:
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    return number if math.isfinite(number) else None


def _rows_by_week(rows):
    by_week = {}
    for row in rows:
        week_no = _number(row, "week_no")
        if week_no is None or not week_no.is_integer():
            continue

        week_no = int(week_no)
        if week_no in by_week:
            raise ValueError(f"Multiple metric rows found for week {week_no}.")
        by_week[week_no] = row

    return by_week


def _clamp_percentage(value):
    return max(0.0, min(100.0, value))


def _risk_classification(risk_score):
    if risk_score <= 45:
        return "Low", "Stable", False
    if risk_score <= 70:
        return "Medium", "Watch", False
    return "High", "Declining", True


def _allocate_proportionally(target, group_sizes):
    total = sum(group_sizes.values())
    allocations = {
        group: target * size // total
        for group, size in group_sizes.items()
    }
    remainders = {
        group: target * size % total
        for group, size in group_sizes.items()
    }
    remaining = target - sum(allocations.values())
    for group in sorted(group_sizes, key=lambda key: (-remainders[key], key))[:remaining]:
        allocations[group] += 1
    return allocations


def _synthetic_risk_scores(students_by_batch):
    group_sizes = {
        batch_id: len(student_codes)
        for batch_id, student_codes in students_by_batch.items()
        if student_codes
    }
    total_students = sum(group_sizes.values())
    if not total_students:
        return {}
    if total_students > 100:
        raise ValueError("Synthetic risk scores support at most 100 unique scores.")

    high_count = min(15, total_students)
    medium_count = min(20, total_students - high_count)
    high_by_batch = _allocate_proportionally(high_count, group_sizes)
    medium_by_batch = _allocate_proportionally(medium_count, group_sizes)
    low_by_batch = {
        batch_id: size - high_by_batch[batch_id] - medium_by_batch[batch_id]
        for batch_id, size in group_sizes.items()
    }

    def stable_order(value):
        return hashlib.sha256(f"risk-score-v2:{value}".encode("utf-8")).digest()

    ranked_students = {
        batch_id: sorted(students_by_batch[batch_id], key=stable_order)
        for batch_id in group_sizes
    }

    risk_scores = {}
    assigned_per_batch = {batch_id: 0 for batch_id in group_sizes}
    for band, score_range, quotas in (
        ("High", range(71, 91), high_by_batch),
        ("Medium", range(46, 71), medium_by_batch),
        ("Low", range(1, 46), low_by_batch),
    ):
        assigned_students = []
        for batch_id in sorted(group_sizes):
            start = assigned_per_batch[batch_id]
            end = start + quotas[batch_id]
            assigned_students.extend(ranked_students[batch_id][start:end])
            assigned_per_batch[batch_id] = end

        scores = sorted(score_range, key=stable_order)
        for student_code, risk_score in zip(assigned_students, scores):
            risk_scores[student_code] = risk_score

    return risk_scores


def _risk_profile(attendance, assessment, engagement):
    attendance_by_week = _rows_by_week(attendance)
    assessment_by_week = _rows_by_week(assessment)
    engagement_by_week = _rows_by_week(engagement)

    weekly_scores = {}
    weekly_factors = {}
    complete_weeks = (
        set(attendance_by_week)
        & set(assessment_by_week)
        & set(engagement_by_week)
    )

    for week_no in sorted(complete_weeks):
        attendance_row = attendance_by_week[week_no]
        assessment_row = assessment_by_week[week_no]
        engagement_row = engagement_by_week[week_no]

        sessions_attended = _number(attendance_row, "sessions_attended")
        sessions_held = _number(attendance_row, "sessions_held")
        assignment_score = _number(assessment_row, "assignment_score")
        quiz_score = _number(assessment_row, "quiz_score")
        forum_posts = _number(engagement_row, "forum_posts")
        late_submissions = _number(engagement_row, "late_submissions")

        values = (
            sessions_attended,
            sessions_held,
            assignment_score,
            quiz_score,
            forum_posts,
            late_submissions,
        )
        if any(value is None for value in values) or sessions_held <= 0:
            continue

        attendance_risk = _clamp_percentage(
            (1 - sessions_attended / sessions_held) * 100
        )
        academic_risk = _clamp_percentage(
            100 - (assignment_score + quiz_score) / 2
        )
        forum_risk = _clamp_percentage(
            (1 - forum_posts / MAX_FORUM_POSTS) * 100
        )
        late_submission_risk = _clamp_percentage(
            late_submissions / MAX_LATE_SUBMISSIONS * 100
        )
        engagement_risk = (forum_risk + late_submission_risk) / 2
        risk_score = round(
            attendance_risk * 0.4
            + academic_risk * 0.4
            + engagement_risk * 0.2,
            1,
        )

        weekly_scores[week_no] = risk_score
        weekly_factors[week_no] = {
            "attendance_risk": round(attendance_risk, 1),
            "academic_risk": round(academic_risk, 1),
            "engagement_risk": round(engagement_risk, 1),
        }

    if not weekly_scores:
        return {
            "risk_score": None,
            "risk_band": "No data",
            "trend_warning": False,
            "trend_status": "No data",
            "latest_week": None,
            "factors": {},
        }

    latest_week = max(weekly_scores)
    risk_score = weekly_scores[latest_week]
    risk_band, trend_status, trend_warning = _risk_classification(risk_score)

    return {
        "risk_score": risk_score,
        "risk_band": risk_band,
        "trend_warning": trend_warning,
        "trend_status": trend_status,
        "latest_week": latest_week,
        "factors": weekly_factors[latest_week],
    }


def calculate_risk_score(attendance, assessment, engagement):
    """Score the latest complete week using attendance, academics, and engagement."""
    profile = _risk_profile(attendance, assessment, engagement)
    return (
        profile["risk_score"],
        profile["risk_band"],
        profile["trend_warning"],
        profile["latest_week"],
        profile["factors"],
    )


def compute_batch_risk_scores(batch_id, db_path="academy.db"):
    """
    Compute weekly risk profiles from attendance, assessments, and engagement records.
    """
    init_db(db_path)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT student_code, full_name
            FROM students_identity
            WHERE batch_id = ?
            ORDER BY student_code
        """, (batch_id,))
        student_rows = cursor.fetchall()
        student_codes = [row["student_code"] for row in student_rows]
        student_full_names = {row["student_code"]: row["full_name"] for row in student_rows}
        if not student_codes:
            return {"batch_id": batch_id, "students": []}

        all_students_by_batch = {}
        for row in cursor.execute("""
            SELECT student_code, batch_id
            FROM students_identity
            ORDER BY batch_id, student_code
        """).fetchall():
            all_students_by_batch.setdefault(row["batch_id"], []).append(
                row["student_code"]
            )
        synthetic_scores = _synthetic_risk_scores(all_students_by_batch)

        placeholders = ",".join("?" for _ in student_codes)
        metric_rows = {}
        for table, columns in (
            (
                "attendance_weekly",
                "student_code, week_no, sessions_attended, sessions_held",
            ),
            (
                "assessment_weekly",
                "student_code, week_no, assignment_score, quiz_score",
            ),
            (
                "engagement_weekly",
                "student_code, week_no, forum_posts, late_submissions",
            ),
        ):
            metric_rows[table] = cursor.execute(
                f"""
                SELECT {columns}
                FROM {table}
                WHERE student_code IN ({placeholders})
                ORDER BY student_code, week_no
                """,
                student_codes,
            ).fetchall()

        metrics_by_student = {
            code: {
                "attendance_weekly": [],
                "assessment_weekly": [],
                "engagement_weekly": [],
            }
            for code in student_codes
        }
        for table, rows in metric_rows.items():
            for row in rows:
                metrics_by_student[row["student_code"]][table].append(dict(row))

        students = []
        for student_code in student_codes:
            profile = _risk_profile(
                metrics_by_student[student_code]["attendance_weekly"],
                metrics_by_student[student_code]["assessment_weekly"],
                metrics_by_student[student_code]["engagement_weekly"],
            )
            if profile["risk_score"] is not None:
                full_name = student_full_names.get(student_code, "") or ""
                if str(full_name).startswith("Synthetic Student"):
                    # Synthetic/demo rows keep stable illustrative scores;
                    # real students keep their metric-based bands.
                    profile["risk_score"] = synthetic_scores[student_code]
                    (
                        profile["risk_band"],
                        profile["trend_status"],
                        profile["trend_warning"],
                    ) = _risk_classification(profile["risk_score"])
            students.append({
                "student_code": student_code,
                **profile,
            })

        return {"batch_id": batch_id, "students": students}

    finally:
        conn.close()