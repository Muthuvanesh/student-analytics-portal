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
        CREATE TABLE IF NOT EXISTS counselor_followups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL,
            counselor_username TEXT NOT NULL,
            action_taken TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL,
            outcome TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    followup_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(counselor_followups)")
    }
    if "action_taken" not in followup_columns:
        conn.execute(
            "ALTER TABLE counselor_followups "
            "ADD COLUMN action_taken TEXT NOT NULL DEFAULT ''"
        )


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
        results = []
        for student in students:
            student_code = student["student_code"]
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

            score, band, warning, week, factors = calculate_risk_score(
                metrics["attendance_weekly"],
                metrics["assessment_weekly"],
                metrics["engagement_weekly"],
            )
            results.append({
                "student_code": student_code,
                "risk_score": score,
                "risk_band": band,
                "trend_warning": warning,
                "latest_week": week,
                "factors": factors,
            })
        return results
    finally:
        conn.close()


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
        if errors:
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
