import json
import logging
import os
import smtplib
import sqlite3
from email.message import EmailMessage
from email.utils import formataddr
from urllib.request import Request, urlopen

from app.risk_engine import calculate_risk_score


logger = logging.getLogger(__name__)


def ensure_workflow_tables(conn):
    """Create and migrate alert, referral, and counselor follow-up tables."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS risk_alert_state (
            student_code TEXT PRIMARY KEY,
            batch_id TEXT NOT NULL,
            risk_band TEXT NOT NULL,
            latest_week INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS high_risk_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            batch_id TEXT NOT NULL,
            risk_score REAL NOT NULL,
            latest_week INTEGER NOT NULL,
            email_status TEXT NOT NULL,
            slack_status TEXT NOT NULL,
            last_error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS student_referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            referred_by TEXT NOT NULL,
            referral_reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending Counselor Review',
            referred_at TEXT NOT NULL,
            resolved_by TEXT NOT NULL DEFAULT '',
            resolved_at TEXT NOT NULL DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS counselor_followups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            counselor_username TEXT NOT NULL,
            action_taken TEXT NOT NULL DEFAULT '',
            decision_category TEXT NOT NULL DEFAULT '',
            staff_instruction TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL,
            outcome TEXT NOT NULL,
            is_final_decision INTEGER NOT NULL DEFAULT 0,
            staff_status TEXT NOT NULL DEFAULT 'Not Required',
            staff_action_by TEXT NOT NULL DEFAULT '',
            staff_action_note TEXT NOT NULL DEFAULT '',
            staff_completed_at TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    followup_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(counselor_followups)")
    }
    migrations = (
        ("action_taken", "TEXT NOT NULL DEFAULT ''"),
        ("decision_category", "TEXT NOT NULL DEFAULT ''"),
        ("staff_instruction", "TEXT NOT NULL DEFAULT ''"),
        ("is_final_decision", "INTEGER NOT NULL DEFAULT 0"),
        ("staff_status", "TEXT NOT NULL DEFAULT 'Not Required'"),
        ("staff_action_by", "TEXT NOT NULL DEFAULT ''"),
        ("staff_action_note", "TEXT NOT NULL DEFAULT ''"),
        ("staff_completed_at", "TEXT NOT NULL DEFAULT ''"),
    )
    for column_name, column_def in migrations:
        if column_name not in followup_columns:
            conn.execute(
                f"ALTER TABLE counselor_followups ADD COLUMN {column_name} {column_def}"
            )


def create_student_referral(conn, student_code, referred_by, referral_reason, referred_at):
    """Create a pending referral for Counselor review when one is not already open."""
    clean_reason = (referral_reason or "").strip()
    if not clean_reason:
        return False, "Enter a reason before referring this student."

    ensure_workflow_tables(conn)
    exists = conn.execute(
        "SELECT 1 FROM students_identity WHERE student_code = ?",
        (student_code,),
    ).fetchone()
    if exists is None:
        return False, "Selected student record was not found."

    pending = conn.execute(
        """
        SELECT 1
        FROM student_referrals
        WHERE student_code = ? AND status = 'Pending Counselor Review'
        """,
        (student_code,),
    ).fetchone()
    if pending is not None:
        return False, "This student already has a pending referral for Counselor review."

    conn.execute(
        """
        INSERT INTO student_referrals
            (student_code, referred_by, referral_reason, status, referred_at)
        VALUES (?, ?, ?, 'Pending Counselor Review', ?)
        """,
        (student_code, referred_by, clean_reason, referred_at),
    )
    conn.commit()
    return True, "Student referred to Counselor for review."


def record_counselor_decision(
    conn,
    student_code,
    counselor_username,
    decision_category,
    staff_instruction,
    outcome,
    private_note,
    is_final_decision,
    created_at,
):
    """Save a Counselor follow-up note and optionally issue a final decision for Staff."""
    clean_category = (decision_category or "").strip()
    clean_instruction = (staff_instruction or "").strip()
    clean_note = (private_note or "").strip()
    if not clean_category:
        return False, "Select a support decision category."
    if is_final_decision and not clean_instruction:
        return False, "Describe the shared instruction for Staff before issuing a final decision."
    if not clean_note:
        return False, "Enter a private counseling note before saving."

    ensure_workflow_tables(conn)
    exists = conn.execute(
        "SELECT 1 FROM students_identity WHERE student_code = ?",
        (student_code,),
    ).fetchone()
    if exists is None:
        return False, "Selected student record was not found."

    action_taken = (
        f"{clean_category}: {clean_instruction}"
        if clean_instruction
        else clean_category
    )
    if not is_final_decision:
        staff_status = "Not Required"
    elif clean_category == "No Action Needed (Monitor)":
        staff_status = "No Action Needed"
    else:
        staff_status = "Pending Staff Action"

    conn.execute(
        """
        INSERT INTO counselor_followups
            (student_code, counselor_username, action_taken, decision_category,
             staff_instruction, note, outcome, is_final_decision, staff_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_code,
            counselor_username,
            action_taken,
            clean_category,
            clean_instruction,
            clean_note,
            outcome,
            1 if is_final_decision else 0,
            staff_status,
            created_at,
        ),
    )
    if is_final_decision:
        conn.execute(
            """
            UPDATE student_referrals
            SET status = 'Decision Issued',
                resolved_by = ?,
                resolved_at = ?
            WHERE student_code = ? AND status = 'Pending Counselor Review'
            """,
            (counselor_username, created_at, student_code),
        )
    conn.commit()
    return (
        True,
        "Final decision issued for Staff." if is_final_decision else "Follow-up note saved.",
    )


def complete_staff_action(conn, followup_id, staff_username, staff_action_note, completed_at):
    """Mark a Counselor's final decision as executed by Admin/Staff."""
    ensure_workflow_tables(conn)
    cursor = conn.execute(
        """
        UPDATE counselor_followups
        SET staff_status = 'Completed',
            staff_action_by = ?,
            staff_action_note = ?,
            staff_completed_at = ?
        WHERE id = ?
          AND is_final_decision = 1
          AND staff_status = 'Pending Staff Action'
        """,
        (staff_username, (staff_action_note or "").strip(), completed_at, followup_id),
    )
    if cursor.rowcount != 1:
        conn.rollback()
        return False, "This decision is no longer pending staff action."
    conn.commit()
    return True, "Staff action marked as completed."


def get_student_support_statuses(conn, student_codes):
    """Return a concise workflow status string keyed by student_code."""
    if not student_codes:
        return {}

    ensure_workflow_tables(conn)
    placeholders = ",".join("?" for _ in student_codes)
    pending_codes = {
        row[0]
        for row in conn.execute(
            f"""
            SELECT DISTINCT student_code
            FROM student_referrals
            WHERE student_code IN ({placeholders})
              AND status = 'Pending Counselor Review'
            """,
            student_codes,
        ).fetchall()
    }
    latest_decisions = {}
    for row in conn.execute(
        f"""
        SELECT student_code, decision_category, action_taken, staff_status
        FROM counselor_followups
        WHERE student_code IN ({placeholders})
          AND is_final_decision = 1
        ORDER BY id DESC
        """,
        student_codes,
    ).fetchall():
        code = row[0]
        if code not in latest_decisions:
            latest_decisions[code] = {
                "category": row[1] or row[2] or "Decision",
                "staff_status": row[3],
            }

    statuses = {}
    for code in student_codes:
        if code in pending_codes:
            statuses[code] = "Pending Counselor"
        elif code in latest_decisions:
            decision = latest_decisions[code]
            category = decision["category"]
            staff_status = decision["staff_status"]
            if staff_status == "Pending Staff Action":
                statuses[code] = f"Action pending: {category}"
            elif staff_status == "Completed":
                statuses[code] = f"Completed: {category}"
            else:
                statuses[code] = f"Decided: {category}"
        else:
            statuses[code] = "Not referred"
    return statuses


def _unique_one_decimal_values(raw_values):
    ordered_values = sorted(
        (
            int(round(float(value) * 10)),
            key,
        )
        for key, value in raw_values.items()
    )
    for max_distance in range(1001):
        used_values = set()
        assigned_values = {}
        for center, key in ordered_values:
            candidate = None
            for distance in range(max_distance + 1):
                candidates = (
                    (center,)
                    if distance == 0
                    else (center - distance, center + distance)
                )
                candidate = next(
                    (
                        value
                        for value in candidates
                        if 0 <= value <= 1000 and value not in used_values
                    ),
                    None,
                )
                if candidate is not None:
                    break
            if candidate is None:
                break
            used_values.add(candidate)
            assigned_values[key] = candidate / 10
        else:
            return assigned_values
    raise ValueError("Unable to assign unique one-decimal synthetic values")


def compute_metric_batch_risks(batch_id, db_path):
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        students = conn.execute(
            """
            SELECT student_code
            FROM students_identity
            WHERE batch_id = ?
            ORDER BY student_code
            """,
            (batch_id,),
        ).fetchall()
        synthetic_codes = [
            row["student_code"]
            for row in conn.execute(
                """
                SELECT student_code
                FROM students_identity
                WHERE full_name LIKE 'Synthetic Student %'
                ORDER BY student_code
                """
            )
        ]
        student_codes = sorted(
            set(synthetic_codes)
            | {row["student_code"] for row in students}
        )
        metrics_by_code = {}
        for student_code in student_codes:
            metrics = {}
            for table, columns in (
                (
                    "attendance_weekly",
                    "week_no, sessions_attended, sessions_held",
                ),
                (
                    "assessment_weekly",
                    "week_no, assignment_score, quiz_score",
                ),
                (
                    "engagement_weekly",
                    "week_no, forum_posts, late_submissions",
                ),
            ):
                metrics[table] = [
                    dict(row)
                    for row in conn.execute(
                        f"""
                        SELECT {columns}
                        FROM {table}
                        WHERE student_code = ?
                        ORDER BY week_no
                        """,
                        (student_code,),
                    )
                ]
            metrics_by_code[student_code] = metrics

        synthetic_codes = set(synthetic_codes)
        raw_synthetic_values = {
            "risk_score": {},
            "attendance_risk": {},
            "academic_risk": {},
            "engagement_risk": {},
        }
        for student_code in synthetic_codes:
            metrics = metrics_by_code[student_code]
            attendance_by_week = {
                row["week_no"]: row
                for row in metrics["attendance_weekly"]
            }
            assessment_by_week = {
                row["week_no"]: row
                for row in metrics["assessment_weekly"]
            }
            engagement_by_week = {
                row["week_no"]: row
                for row in metrics["engagement_weekly"]
            }
            complete_weeks = (
                set(attendance_by_week)
                & set(assessment_by_week)
                & set(engagement_by_week)
            )
            for week in sorted(complete_weeks):
                score, _, _, _, factors = calculate_risk_score(
                    [attendance_by_week[week]],
                    [assessment_by_week[week]],
                    [engagement_by_week[week]],
                )
                if score is None:
                    continue
                record_key = (student_code, week)
                raw_synthetic_values["risk_score"][record_key] = score
                for factor_name, value in factors.items():
                    raw_synthetic_values[factor_name][record_key] = value

        unique_synthetic_values = {
            name: _unique_one_decimal_values(values)
            for name, values in raw_synthetic_values.items()
        }
        results = []
        for student in students:
            student_code = student["student_code"]
            metrics = metrics_by_code[student_code]
            score, band, warning, week, factors = calculate_risk_score(
                metrics["attendance_weekly"],
                metrics["assessment_weekly"],
                metrics["engagement_weekly"],
            )
            illustrative = student_code in synthetic_codes
            if (
                illustrative
                and week is not None
                and (student_code, week) in unique_synthetic_values["risk_score"]
            ):
                record_key = (student_code, week)
                score = unique_synthetic_values["risk_score"][record_key]
                factors = {
                    name: unique_synthetic_values[name][record_key]
                    for name in factors
                }
            results.append({
                "student_code": student_code,
                "risk_score": score,
                "risk_band": band,
                "trend_warning": warning,
                "latest_week": week,
                "factors": factors,
                "illustrative_variation": illustrative,
            })
        return results
    finally:
        conn.close()


def high_risk_review_students(students, metric_by_code, dashboard_by_code):
    review_students = []
    for student in students:
        student_code = student["student_code"]
        metric = metric_by_code.get(student_code, {})
        dashboard = dashboard_by_code.get(student_code, {})
        metric_high = metric.get("risk_band") == "High"
        dashboard_high = dashboard.get("risk_band") == "High"
        if not metric_high and not dashboard_high:
            continue

        if metric_high and dashboard_high:
            risk_source = "Metric and dashboard"
        elif metric_high:
            risk_source = "Metric"
        else:
            risk_source = "Dashboard demo"

        score_source = metric if metric_high else dashboard
        review_students.append({
            **dict(student),
            "risk_source": risk_source,
            "review_score": score_source["risk_score"],
        })
    return review_students


def _insert_band_transition(conn, batch_id, student):
    student_code = student["student_code"]
    band = student["risk_band"]
    conn.execute("BEGIN IMMEDIATE")
    try:
        previous = conn.execute(
            "SELECT risk_band FROM risk_alert_state WHERE student_code = ?",
            (student_code,),
        ).fetchone()
        entered_high = band == "High" and (
            previous is None or previous["risk_band"] != "High"
        )
        alert_id = None
        if entered_high:
            email_configured = bool(
                os.getenv("RISK_ALERT_EMAIL_TO", "").strip()
                and os.getenv("SMTP_HOST", "").strip()
                and (os.getenv("SMTP_FROM") or os.getenv("SMTP_USER", "")).strip()
            )
            slack_configured = bool(os.getenv("SLACK_WEBHOOK_URL", "").strip())
            cursor = conn.execute(
                """
                INSERT INTO high_risk_alerts
                    (student_code, batch_id, risk_score, latest_week,
                     email_status, slack_status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    student_code,
                    batch_id,
                    student["risk_score"],
                    student["latest_week"],
                    "pending" if email_configured else "not_configured",
                    "pending" if slack_configured else "not_configured",
                ),
            )
            alert_id = cursor.lastrowid

        conn.execute(
            """
            INSERT INTO risk_alert_state
                (student_code, batch_id, risk_band, latest_week, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(student_code) DO UPDATE SET
                batch_id = excluded.batch_id,
                risk_band = excluded.risk_band,
                latest_week = excluded.latest_week,
                updated_at = CURRENT_TIMESTAMP
            """,
            (student_code, batch_id, band, student["latest_week"]),
        )
        conn.commit()
        return alert_id
    except Exception:
        conn.rollback()
        raise


def _alert_message(alert):
    return (
        "A student has entered the High risk band.\n"
        f"Student code: {alert['student_code']}\n"
        f"Batch: {alert['batch_id']}\n"
        f"Risk score: {alert['risk_score']:.1f}/100\n"
        f"Latest metric week: {alert['latest_week']}\n"
        "Please review and arrange appropriate follow-up."
    )


def _send_email_alert(alert):
    recipients = [
        address.strip()
        for address in os.getenv("RISK_ALERT_EMAIL_TO", "").replace(";", ",").split(",")
        if address.strip()
    ]
    host = os.getenv("SMTP_HOST", "").strip()
    sender = (os.getenv("SMTP_FROM") or os.getenv("SMTP_USER", "")).strip()
    if not recipients or not host or not sender:
        raise RuntimeError("Email alert settings are incomplete.")

    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").replace(" ", "")
    message = EmailMessage()
    message["Subject"] = (
        f"High-risk student alert: {alert['student_code']} ({alert['batch_id']})"
    )
    message["From"] = formataddr(
        (os.getenv("SMTP_FROM_NAME", "Student Support Alerts"), sender)
    )
    message["To"] = ", ".join(recipients)
    message.set_content(_alert_message(alert))

    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15) as smtp:
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            if username:
                smtp.login(username, password)
            smtp.send_message(message)


def _send_slack_alert(alert):
    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        raise RuntimeError("Slack webhook is not configured.")
    request = Request(
        webhook_url,
        data=json.dumps({"text": _alert_message(alert)}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        if response.status < 200 or response.status >= 300:
            raise RuntimeError("Slack webhook returned a non-success status.")


def _deliver_alerts(conn, batch_id):
    alerts = conn.execute(
        """
        SELECT *
        FROM high_risk_alerts
        WHERE batch_id = ?
          AND (
              email_status IN ('pending', 'failed', 'not_configured')
              OR slack_status IN ('pending', 'failed', 'not_configured')
          )
        ORDER BY id
        """,
        (batch_id,),
    ).fetchall()
    failures = []
    sent = 0
    for alert_row in alerts:
        alert = dict(alert_row)
        errors = []
        configured_failure = False
        for channel, sender in (
            ("email", _send_email_alert),
            ("slack", _send_slack_alert),
        ):
            status = alert[f"{channel}_status"]
            if status not in {"pending", "failed", "not_configured"}:
                continue
            try:
                sender(alert)
                alert[f"{channel}_status"] = "sent"
                sent += 1
            except Exception as error:
                error_name = type(error).__name__
                configured = (
                    bool(
                        os.getenv("RISK_ALERT_EMAIL_TO", "").strip()
                        and os.getenv("SMTP_HOST", "").strip()
                        and (
                            os.getenv("SMTP_FROM")
                            or os.getenv("SMTP_USER", "")
                        ).strip()
                    )
                    if channel == "email"
                    else bool(os.getenv("SLACK_WEBHOOK_URL", "").strip())
                )
                alert[f"{channel}_status"] = "failed" if configured else "not_configured"
                if configured:
                    configured_failure = True
                    errors.append(f"{channel}: {error_name}")
                    logger.warning(
                        "High-risk %s alert %s failed (%s).",
                        channel,
                        alert["id"],
                        error_name,
                    )
                else:
                    errors.append(f"{channel}: not configured")

        conn.execute(
            """
            UPDATE high_risk_alerts
            SET email_status = ?, slack_status = ?, last_error = ?
            WHERE id = ?
            """,
            (
                alert["email_status"],
                alert["slack_status"],
                "; ".join(errors),
                alert["id"],
            ),
        )
        conn.commit()
        if configured_failure:
            failures.append({
                "student_code": alert["student_code"],
                "message": "; ".join(errors),
            })

    return sent, failures


def process_risk_alerts(batch_id, students, db_path):
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        ensure_workflow_tables(conn)
        conn.commit()
        created = 0
        for student in students:
            if student["risk_band"] not in {"High", "Medium", "Low", "No data"}:
                raise ValueError(f"Unknown risk band: {student['risk_band']}")
            alert_id = _insert_band_transition(conn, batch_id, student)
            if alert_id is not None:
                created += 1

        sent, failures = _deliver_alerts(conn, batch_id)
        return {
            "created": created,
            "sent": sent,
            "failures": failures,
        }
    finally:
        conn.close()
