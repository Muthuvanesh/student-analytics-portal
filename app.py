import streamlit as st
import sqlite3
import pandas as pd
import base64
import hashlib
import hmac
import os
import secrets
import smtplib
import time
from email.message import EmailMessage
from email.utils import formataddr
from dotenv import load_dotenv


import importlib
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


import app.notifications as _notifications_module
if not hasattr(_notifications_module, "complete_staff_action"):
    _notifications_module = importlib.reload(_notifications_module)

from app.notifications import (
    complete_staff_action,
    compute_metric_batch_risks,
    create_student_referral,
    ensure_workflow_tables,
    get_student_support_statuses,
    process_risk_alerts,
    record_counselor_decision,
)
from app.risk_engine import compute_batch_risk_scores


load_dotenv()


# =====================================================
# 1. PAGE CONFIGURATION
# =====================================================


st.set_page_config(
    page_title="Student Intelligence Portal",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("ACADEMY_DB_PATH", str(BASE_DIR / "academy.db")))

SIDEBAR_IMAGE_DATA = base64.b64encode(
    (BASE_DIR / "assets" / "library-background.jpg").read_bytes()
).decode("ascii")


# =====================================================
# 2. PROFESSIONAL ENTERPRISE UI & SHOOTING STAR CSS
# =====================================================


st.markdown("""
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}


.stApp {
    background: linear-gradient(135deg, #090d16 0%, #0f172a 100%);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}


.block-container {
    max-width: 1440px;
    padding-top: 2.5rem;
    padding-bottom: 3rem;
}


.brand-panel {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
    padding: 50px 40px;
    border-radius: 24px;
    color: white;
    min-height: 580px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-shadow: 0 20px 50px rgba(15, 23, 42, 0.3);
    border: 1px solid rgba(255, 255, 255, 0.1);
}


.brand-logo {
    font-size: 38px;
    font-weight: 800;
    letter-spacing: -0.5px;
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    gap: 12px;
}


.brand-logo span {
    color: #38bdf8;
}


.brand-subtitle {
    font-size: 16px;
    font-weight: 500;
    color: #94a3b8;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    margin-bottom: 30px;
}


.brand-description {
    color: #cbd5e1;
    line-height: 1.7;
    font-size: 15px;
    margin-bottom: 35px;
}


.brand-feature-container {
    display: flex;
    flex-direction: column;
    gap: 14px;
}


.brand-feature {
    font-size: 14px;
    font-weight: 500;
    color: #f8fafc;
    display: flex;
    align-items: center;
    gap: 12px;
    background: rgba(255, 255, 255, 0.05);
    padding: 10px 14px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.04);
}


.stApp:has(.brand-panel) [data-testid="column"]:nth-of-type(2) {
    position: relative;
    overflow: hidden;
    background: linear-gradient(135deg, #111827 0%, #0f172a 100%);
    padding: 40px 40px !important;
    border-radius: 24px !important;
    box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
    border: 1px solid rgba(56, 189, 248, 0.2);
    min-height: 580px;
    display: flex;
    flex-direction: column;
    justify-content: center;
}


.stApp:has(.brand-panel) [data-testid="column"]:nth-of-type(2)::before {
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    background-image:
        radial-gradient(2px 2px at 20px 30px, #ffffff, rgba(0,0,0,0)),
        radial-gradient(2px 2px at 40px 70px, #38bdf8, rgba(0,0,0,0)),
        radial-gradient(1px 1px at 90px 40px, #ffffff, rgba(0,0,0,0)),
        radial-gradient(2px 2px at 160px 120px, #38bdf8, rgba(0,0,0,0));
    background-repeat: repeat;
    background-size: 200px 200px;
    opacity: 0.3;
}


.shooting-star {
    position: absolute;
    height: 2px;
    background: linear-gradient(90deg, #38bdf8, transparent);
    border-radius: 50%;
    animation: fall 3s linear infinite;
    opacity: 0;
    z-index: 1;
}


.shooting-star:nth-child(1) {
    top: 0%;
    left: 20%;
    animation-delay: 0s;
    animation-duration: 2.5s;
}


.shooting-star:nth-child(2) {
    top: 0%;
    left: 70%;
    animation-delay: 1.2s;
    animation-duration: 3.2s;
}


.shooting-star:nth-child(3) {
    top: 0%;
    left: 40%;
    animation-delay: 2.1s;
    animation-duration: 2.8s;
}


@keyframes fall {
    0% {
        transform: rotate(215deg) translateX(0);
        opacity: 1;
        width: 0px;
    }
    20% {
        width: 100px;
    }
    100% {
        transform: rotate(215deg) translateX(-400px);
        opacity: 0;
        width: 0px;
    }
}


div.stForm {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    box-shadow: none !important;
    position: relative;
    z-index: 2;
}


h1, h2, h3 {
    color: #ffffff;
    letter-spacing: -0.025em;
    font-weight: 700;
}


.login-header-container {
    text-align: center;
    margin-bottom: 20px;
    position: relative;
    z-index: 2;
}

.login-logo-icon {
    width: 64px;
    height: 64px;
    margin: 0 auto 12px;
    display: grid;
    place-items: center;
    color: #38bdf8;
    background: rgba(56, 189, 248, 0.1);
    border: 1px solid rgba(56, 189, 248, 0.24);
    border-radius: 18px;
}


.login-heading {
    color: #ffffff;
    font-size: 28px;
    font-weight: 800;
    letter-spacing: -0.5px;
    margin-bottom: 8px;
}


.login-description {
    color: #94a3b8;
    font-size: 14px;
}


div[data-testid="stTextInput"] label,
div[data-testid="stSelectbox"] label {
    color: #e2e8f0;
    font-weight: 600;
    font-size: 13.5px;
}

div[data-testid="stPills"] label,
.stApp:has(.brand-panel) div[data-testid="stPills"] label,
.stApp:has(.brand-panel) div[data-testid="stPills"] label p {
    color: #e2e8f0 !important;
    font-weight: 600;
    font-size: 13.5px;
}


.stApp:has(.brand-panel) div[data-testid="stTextInput"] input {
    border-radius: 10px;
    min-height: 48px;
    border: 1px solid rgba(56, 189, 248, 0.4) !important;
    background-color: #172b50 !important;
    color: #f8fafc !important;
    transition: all 0.2s ease;
}

.stApp:has(.brand-panel) div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
    border-radius: 10px;
    min-height: 48px;
    border: 1px solid rgba(56, 189, 248, 0.4) !important;
    background-color: #172b50 !important;
    color: #f8fafc !important;
    transition: all 0.2s ease;
}

.stApp:has(.brand-panel) div[data-testid="stSelectbox"] div[data-baseweb="select"] div,
.stApp:has(.brand-panel) div[data-testid="stSelectbox"] div[data-baseweb="select"] span,
.stApp:has(.brand-panel) div[data-testid="stSelectbox"] svg {
    color: #f8fafc !important;
    fill: #f8fafc !important;
}

.stApp:has(.brand-panel) div[data-testid="stSelectbox"] div[data-baseweb="select"]:focus-within > div,
.stApp:has(.brand-panel) div[data-testid="stSelectbox"] div[data-baseweb="select"]:hover > div {
    background-color: #1e3a8a !important;
    border-color: #38bdf8 !important;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
}


.stApp:has(.brand-panel) div[data-testid="stTextInput"] input::placeholder {
    color: #b6c8df !important;
    opacity: 1;
}


.stApp:has(.brand-panel) div[data-testid="stTextInput"] input:focus {
    background-color: #1e3a8a !important;
    border-color: #38bdf8 !important;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
}


div[data-testid="stFormSubmitButton"] button {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: white;
    border: none;
    border-radius: 10px;
    height: 48px;
    font-size: 14.5px;
    font-weight: 600;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.4);
    transition: all 0.2s ease;
}


div[data-testid="stFormSubmitButton"] button:hover {
    background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%);
    box-shadow: 0 6px 16px rgba(37, 99, 235, 0.6);
    color: white;
}


.security-note {
    background: rgba(6, 95, 70, 0.3);
    color: #34d399;
    border: 1px solid rgba(52, 211, 153, 0.3);
    padding: 14px;
    border-radius: 10px;
    text-align: center;
    font-size: 12.5px;
    font-weight: 500;
    margin-top: 15px;
    position: relative;
    z-index: 2;
}


[data-testid="stMetric"] {
    background: #ffffff;
    padding: 22px 26px;
    border-radius: 16px;
    border: 1px solid #e2e8f0;
    box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.04), 0 8px 10px -6px rgba(15, 23, 42, 0.04);
    transition: all 0.3s ease;
}


[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 20px 30px -10px rgba(37, 99, 235, 0.08);
    border-color: #cbd5e1;
}


[data-testid="stMetricLabel"] {
    font-size: 12.5px;
    font-weight: 700;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.08em;
}


[data-testid="stMetricValue"] {
    font-size: 32px;
    font-weight: 800;
    color: #0f172a;
}


[data-testid="stDataFrame"] {
    border-radius: 14px;
    border: 1px solid #e2e8f0;
    overflow: hidden;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.03);
}


div[data-testid="stVerticalBlock"] > div[data-testid="stContainer"] {
    border-radius: 16px;
    border: 1px solid #e2e8f0;
    background-color: #ffffff;
    padding: 1.5rem;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.02);
}


</style>
""", unsafe_allow_html=True)


# =====================================================
# 3. DATABASE CONNECTION
# =====================================================


def get_db_connection():
    conn = sqlite3.connect(
        str(DB_PATH),
        timeout=30
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


# =====================================================
# 4. TABLE INITIALIZATION
# =====================================================


def initialize_database():
    conn = get_db_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS identity_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_username TEXT,
                student_code TEXT NOT NULL,
                accessed_at TEXT NOT NULL,
                reason_code TEXT NOT NULL
            )
        """)


        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(identity_audit_log)"
            ).fetchall()
        }


        if "admin_username" not in columns:
            conn.execute("""
                ALTER TABLE identity_audit_log
                ADD COLUMN admin_username TEXT
            """)


        conn.execute("""
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                code_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


        conn.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                full_name TEXT,
                email TEXT,
                role TEXT DEFAULT 'Admin',
                approval_status TEXT NOT NULL DEFAULT 'Approved',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


        admin_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(admin_users)"
            ).fetchall()
        }


        if "full_name" not in admin_columns:
            conn.execute(
                "ALTER TABLE admin_users ADD COLUMN full_name TEXT"
            )


        if "email" not in admin_columns:
            conn.execute(
                "ALTER TABLE admin_users ADD COLUMN email TEXT"
            )

        if "approval_status" not in admin_columns:
            conn.execute(
                "ALTER TABLE admin_users ADD COLUMN approval_status TEXT NOT NULL DEFAULT 'Approved'"
            )

        conn.execute(
            "UPDATE admin_users SET role = 'Admin' "
            "WHERE lower(trim(role)) = 'super admin'"
        )

        ensure_workflow_tables(conn)

        conn.commit()

    finally:
        conn.close()


# =====================================================
# 5. AUTHENTICATION HELPERS
# =====================================================


def verify_db_user(username_or_email, password):
    conn = get_db_connection()

    try:
        user = conn.execute(
            """
            SELECT
                username,
                password_hash,
                salt,
                role,
                approval_status
            FROM admin_users
            WHERE lower(username) = lower(?)
               OR lower(email) = lower(?)
            ORDER BY CASE
                WHEN lower(username) = lower(?) THEN 0
                ELSE 1
            END
            LIMIT 1
            """,
            (
                username_or_email.strip(),
                username_or_email.strip(),
                username_or_email.strip()
            )
        ).fetchone()


        if not user:
            return None


        salt = bytes.fromhex(user["salt"])


        entered_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            600000
        ).hex()


        if hmac.compare_digest(
            entered_hash,
            user["password_hash"]
        ):
            return {
                "username": user["username"],
                "role": user["role"],
                "approval_status": user["approval_status"],
            }


        return None

    finally:
        conn.close()


def register_new_user(
    username,
    password,
    full_name,
    email,
    requested_role="Admin",
):
    clean_user = username.strip()
    clean_full_name = full_name.strip()
    clean_email = email.strip()

    if requested_role not in {"Admin", "Counselor"}:
        return False, "Choose a valid account type."

    if not clean_user or not password:
        return False, "Username and password cannot be empty."


    if not clean_full_name:
        return False, "Please enter your full name."


    if not clean_email or "@" not in clean_email:
        return False, "Please enter a valid email address."


    if len(password) < 8:
        return False, "Password must be at least 8 characters long."


    conn = get_db_connection()

    try:
        existing = conn.execute(
            """
            SELECT id
            FROM admin_users
            WHERE lower(username) = lower(?)
               OR lower(email) = lower(?)
            """,
            (clean_user, clean_email)
        ).fetchone()


        if existing:
            return False, "That username or email address is already registered."


        salt = os.urandom(16)
        salt_hex = salt.hex()


        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            600000
        ).hex()


        conn.execute(
            """
            INSERT INTO admin_users
                (
                    username,
                    password_hash,
                    salt,
                    full_name,
                    email,
                    role,
                    approval_status
                )
            VALUES (?, ?, ?, ?, ?, ?, 'Pending')
            """,
            (
                clean_user,
                password_hash,
                salt_hex,
                clean_full_name,
                clean_email,
                requested_role,
            )
        )


        conn.commit()
        return (
            True,
            f"{requested_role} access requested. A moderator must approve it before you can sign in.",
        )

    except sqlite3.IntegrityError:
        return False, f"Username '{clean_user}' is already taken."

    except Exception:
        return False, "Unable to create the account. Please try again."

    finally:
        conn.close()


def create_auth_session(username):
    token = secrets.token_urlsafe(32)
    conn = get_db_connection()

    try:
        conn.execute(
            "DELETE FROM auth_sessions WHERE username = ?",
            (username,)
        )
        conn.execute(
            "INSERT INTO auth_sessions (token, username) VALUES (?, ?)",
            (token, username)
        )
        conn.commit()
        return token
    finally:
        conn.close()


def restore_auth_session(token):
    if not token:
        return None

    conn = get_db_connection()

    try:
        row = conn.execute(
            "SELECT username FROM auth_sessions WHERE token = ?",
            (token,)
        ).fetchone()
        return row["username"] if row else None
    finally:
        conn.close()


def clear_auth_session(token=None, username=None):
    conn = get_db_connection()

    try:
        if token:
            conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
        elif username:
            conn.execute("DELETE FROM auth_sessions WHERE username = ?", (username,))
        conn.commit()
    finally:
        conn.close()


def get_user_account(username):
    conn = get_db_connection()

    try:
        row = conn.execute(
            """
            SELECT username, role, approval_status
            FROM admin_users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_smtp_setting(name, default=""):
    value = os.getenv(name) or os.getenv(name.upper()) or os.getenv(name.lower())
    if value:
        return value
    try:
        smtp_settings = st.secrets.get("smtp", {})
        short_name = name.lower().replace("smtp_", "")
        return str(
            smtp_settings.get(name.lower(),
                smtp_settings.get(name.upper(),
                    smtp_settings.get(name,
                        smtp_settings.get(short_name, default))))
        )
    except Exception:
        return default


def send_password_reset_email(email, code):
    host = get_smtp_setting("SMTP_HOST")
    port = int(get_smtp_setting("SMTP_PORT", "587") or "587")
    username = get_smtp_setting("SMTP_USER").strip()
    password = get_smtp_setting("SMTP_PASSWORD").replace(" ", "")
    sender = get_smtp_setting("SMTP_FROM", username).strip()
    sender_name = get_smtp_setting("SMTP_FROM_NAME", "Student Portal (No-Reply)").strip()
    reply_to = get_smtp_setting("SMTP_REPLY_TO", "no-reply@studentportal.edu").strip()

    if not host or not sender:
        raise RuntimeError("Email service is not configured.")

    message = EmailMessage()
    message["Subject"] = f"{sender_name} - Password Reset Code"
    message["From"] = formataddr((sender_name, sender))
    message["Reply-To"] = formataddr((sender_name, reply_to))
    message["To"] = email

    # Plain text fallback
    text_content = (
        f"Hello,\n\n"
        f"You requested a password reset for your {sender_name} account.\n\n"
        f"Your 6-digit reset code is: {code}\n\n"
        f"This code will expire in 10 minutes.\n"
        f"If you did not request this reset, please ignore this email.\n\n"
        f"Note: This is an automated email from an unattended mailbox. Please do not reply.\n\n"
        f"Regards,\n"
        f"{sender_name} Team"
    )
    message.set_content(text_content)

    # HTML formatted email
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"></head>
    <body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #0f172a; color: #f8fafc; padding: 24px; margin: 0;">
        <div style="max-width: 480px; margin: 0 auto; background: #1e293b; border-radius: 12px; padding: 28px; border: 1px solid rgba(255,255,255,0.12);">
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;">
                <span style="font-size: 11px; text-transform: uppercase; letter-spacing: 1.5px; color: #94a3b8; font-weight: 600;">
                    Automated Notification • No-Reply
                </span>
            </div>
            <h2 style="margin-top: 4px; color: #60a5fa; font-size: 20px;">🎓 Password Reset Code</h2>
            <p style="color: #cbd5e1; font-size: 14px; line-height: 1.6;">
                We received a request to reset your password for <strong>{sender_name}</strong>. Use the verification code below to set a new password:
            </p>
            <div style="margin: 22px 0; text-align: center;">
                <span style="display: inline-block; font-size: 30px; font-weight: 700; letter-spacing: 6px; color: #ffffff; background: #2563eb; padding: 12px 24px; border-radius: 8px;">
                    {code}
                </span>
            </div>
            <p style="color: #94a3b8; font-size: 13px; line-height: 1.5;">
                ⏱️ This code will expire in <strong>10 minutes</strong>.<br>
                If you did not request this, you can safely ignore this email.
            </p>
            <hr style="border: none; border-top: 1px solid rgba(255,255,255,0.1); margin: 20px 0;">
            <p style="color: #64748b; font-size: 11px; line-height: 1.5; margin-bottom: 0;">
                ℹ️ <strong>Please do not reply:</strong> This email was sent from an automated, unmonitored notification address (<span style="color:#94a3b8;">{reply_to}</span>). Replies to this email cannot be received or answered.<br><br>
                {sender_name} • Automated Security System
            </p>
        </div>
    </body>
    </html>
    """
    message.add_alternative(html_content, subtype="html")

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


def request_password_reset(email):
    clean_email = email.strip().lower()
    if "@" not in clean_email:
        return False, "Please enter a valid email address."

    conn = get_db_connection()
    try:
        user = conn.execute(
            """
            SELECT username
            FROM admin_users
            WHERE lower(email) = ?
            """,
            (clean_email,)
        ).fetchone()
    finally:
        conn.close()

    if not user:
        return True, "If an account exists for that email, a reset code will be sent."

    code = f"{secrets.randbelow(1000000):06d}"
    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
    expires_at = (datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(minutes=10)).isoformat()

    conn = get_db_connection()
    try:
        conn.execute(
            "DELETE FROM password_reset_codes WHERE username = ?",
            (user["username"],)
        )
        conn.execute(
            """
            INSERT INTO password_reset_codes
                (username, code_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (user["username"], code_hash, expires_at)
        )
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        return False, "Unable to create a password reset request."
    finally:
        conn.close()

    try:
        send_password_reset_email(clean_email, code)
        return True, "A password reset code was sent to your email."
    except RuntimeError:
        # Dev fallback when SMTP is not configured
        print(f"[AUTH DEV] Password reset code for {clean_email}: {code}")
        return True, f"Email service is not configured. For testing, your reset code is: {code}"
    except Exception as exc:
        conn = get_db_connection()
        try:
            conn.execute(
                "DELETE FROM password_reset_codes WHERE username = ?",
                (user["username"],)
            )
            conn.commit()
        finally:
            conn.close()
        return False, f"Unable to send the reset email ({exc}). Please verify your SMTP settings and try again."


def reset_password(email, code, new_password, confirm_password):
    clean_email = email.strip().lower()
    clean_code = code.strip()

    if len(new_password) < 8:
        return False, "Password must be at least 8 characters long."
    if new_password != confirm_password:
        return False, "Passwords do not match."
    if not clean_code.isdigit() or len(clean_code) != 6:
        return False, "Enter the 6-digit reset code."

    conn = get_db_connection()
    try:
        user = conn.execute(
            """
            SELECT username
            FROM admin_users
            WHERE lower(email) = ?
            """,
            (clean_email,)
        ).fetchone()
        if not user:
            return False, "Invalid reset request."

        reset = conn.execute(
            """
            SELECT code_hash, expires_at, attempts
            FROM password_reset_codes
            WHERE username = ?
            """,
            (user["username"],)
        ).fetchone()
        if not reset:
            return False, "Reset code expired or not found."

        expires_at = datetime.fromisoformat(reset["expires_at"])
        if datetime.now(expires_at.tzinfo) > expires_at:
            conn.execute(
                "DELETE FROM password_reset_codes WHERE username = ?",
                (user["username"],)
            )
            conn.commit()
            return False, "Reset code expired."

        if reset["attempts"] >= 5:
            return False, "Too many invalid attempts. Request a new reset code."

        code_hash = hashlib.sha256(clean_code.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(code_hash, reset["code_hash"]):
            conn.execute(
                """
                UPDATE password_reset_codes
                SET attempts = attempts + 1
                WHERE username = ?
                """,
                (user["username"],)
            )
            conn.commit()
            return False, "Invalid reset code."

        salt = os.urandom(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            new_password.encode("utf-8"),
            salt,
            600000
        ).hex()

        conn.execute(
            """
            UPDATE admin_users
            SET password_hash = ?, salt = ?
            WHERE username = ?
            """,
            (password_hash, salt.hex(), user["username"])
        )
        conn.execute(
            "DELETE FROM password_reset_codes WHERE username = ?",
            (user["username"],)
        )
        conn.execute(
            "DELETE FROM auth_sessions WHERE username = ?",
            (user["username"],)
        )
        conn.commit()
        return True, "Password changed successfully."
    except sqlite3.Error:
        conn.rollback()
        return False, "Unable to reset the password. Please try again."
    finally:
        conn.close()


# =====================================================
# 6. SESSION STATE
# =====================================================


# Do not restore login state from URL query parameters.
# URL parameters are visible, editable, and shareable.


st.session_state.setdefault("logged_in", False)
st.session_state.setdefault("admin_username", None)
st.session_state.setdefault("admin_role", None)
st.session_state.setdefault("auth_page", "Sign In")
st.session_state.setdefault("registration_success", False)
st.session_state.setdefault("auth_token", None)
st.session_state.setdefault("account_menu_open", False)
st.session_state.setdefault("reset_email", "")
st.session_state.setdefault("reset_email_resend_deadline", 0.0)
st.session_state.setdefault("reset_email_feedback", "")
st.session_state.setdefault("reset_email_feedback_is_error", False)
st.session_state.setdefault("reset_email_feedback_address", "")
st.session_state.setdefault("clear_signup_passwords", False)
st.session_state.setdefault("signup_password_error", "")


def set_auth_page(page_name):
    st.session_state["auth_page"] = page_name


def clear_registration_passwords(message):
    st.session_state["clear_signup_passwords"] = True
    st.session_state["signup_password_error"] = message
    st.rerun()


@st.fragment(run_every="1s")
def render_password_reset_request(email):
    remaining = max(
        0,
        int(st.session_state["reset_email_resend_deadline"] - time.monotonic() + 0.999),
    )
    button_label = (
        f"Resend code in {remaining}s"
        if remaining
        else "Send code again"
        if st.session_state["reset_email"]
        else "Send reset code"
    )

    if st.button(
        button_label,
        use_container_width=True,
        type="primary",
        disabled=remaining > 0 or not email.strip(),
        key="send_password_reset_code",
    ):
        success, message = request_password_reset(email)
        st.session_state["reset_email_feedback"] = message
        st.session_state["reset_email_feedback_is_error"] = not success
        st.session_state["reset_email_feedback_address"] = email.strip().lower()
        if success:
            st.session_state["reset_email"] = email.strip().lower()
            st.session_state["reset_email_resend_deadline"] = (
                time.monotonic() + 30
            )
        st.rerun()

    if (
        st.session_state["reset_email_feedback"]
        and st.session_state["reset_email_feedback_address"] == email.strip().lower()
    ):
        if st.session_state["reset_email_feedback_is_error"]:
            st.error(st.session_state["reset_email_feedback"])
        else:
            st.success(st.session_state["reset_email_feedback"])


# =====================================================
# 7. INITIALIZE DATABASE
# =====================================================


try:
    initialize_database()
except sqlite3.Error:
    st.error("Unable to initialize the database.")
    st.stop()


if not st.session_state["logged_in"] and not st.session_state["auth_token"]:
    query_token = st.query_params.get("auth")
    restored_username = restore_auth_session(query_token)

    if restored_username:
        restored_user = get_user_account(restored_username)
        if (
            restored_user
            and restored_user["approval_status"] == "Approved"
            and restored_user["role"] in ["Admin", "Moderator", "Counselor"]
        ):
            st.session_state["logged_in"] = True
            st.session_state["admin_username"] = restored_username
            st.session_state["admin_role"] = restored_user["role"]
            st.session_state["auth_token"] = query_token


# =====================================================
# 8. LOGIN & REGISTRATION INTERFACE
# =====================================================


if not st.session_state["logged_in"]:

    st.markdown("""
    <style>
    div[data-testid="stButton"] > button {
        background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
        color: #ffffff !important;
        border: 1px solid #2563eb !important;
        border-radius: 10px;
        -webkit-tap-highlight-color: transparent;
        transition: background 0.2s ease, box-shadow 0.2s ease;
    }

    div[data-testid="stButton"] > button:hover,
    div[data-testid="stButton"] > button:focus,
    div[data-testid="stButton"] > button:focus-visible,
    div[data-testid="stButton"] > button:active {
        background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%) !important;
        color: #ffffff !important;
        border-color: #1d4ed8 !important;
        outline: none !important;
        box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.25) !important;
    }
    </style>
    """, unsafe_allow_html=True)

    left, right = st.columns(
        [1.1, 1],
        gap="large"
    )


    with left:
        raw_html = """
        <div class="brand-panel">
            <div class="brand-subtitle">Student Success Platform</div>
            <div class="brand-logo">
                <span>Student</span><span>Intelligence</span>
            </div>
            <h2 style="font-size:24px; font-weight:700; margin-bottom:15px; letter-spacing:-0.5px;">
                Monitor. Predict. Support.
            </h2>
            <p class="brand-description">
                Track academic progress, spot emerging concerns, and coordinate timely student support.
            </p>
            <div class="brand-feature-container">
                <div class="brand-feature">
                    &#128202; &nbsp; Real-time Performance & Attendance Tracking
                </div>
                <div class="brand-feature">
                    &#128737; &nbsp; Predictive Student At-Risk Analysis
                </div>
                <div class="brand-feature">
                    &#129309; &nbsp; Streamlined Faculty Intervention Workflows
                </div>
                <div class="brand-feature">
                    &#128274; &nbsp; Fully Audited Secure Identity Access
                </div>
            </div>
        </div>
        """


        cleaned_html = "\n".join(
            line.strip()
            for line in raw_html.strip().splitlines()
        )


        st.markdown(cleaned_html, unsafe_allow_html=True)


    with right:
        st.markdown("""
        <div class="shooting-star"></div>
        <div class="shooting-star"></div>
        <div class="shooting-star"></div>
        """, unsafe_allow_html=True)

        login_header_title = "Welcome back"
        login_header_description = "Sign in to your account"
        if st.session_state["auth_page"] == "Forgot Password":
            login_header_title = "Reset password"
            login_header_description = "Use the verification code sent to your email"
        elif st.session_state["auth_page"] != "Sign In":
            login_header_title = "Request account access"
            login_header_description = "A moderator must approve your account"

        raw_header_html = f"""
        <div class="login-header-container">
            <div class="login-logo-icon" role="img" aria-label="Graduation cap">
                <svg width="36" height="36" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                    <path d="M4 17L24 7L44 17L24 27L4 17Z" stroke="currentColor" stroke-width="2.8" stroke-linejoin="round"/>
                    <path d="M12 21V31C19 36 29 36 36 31V21" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>
                    <path d="M44 17V29" stroke="currentColor" stroke-width="2.8" stroke-linecap="round"/>
                    <circle cx="44" cy="31" r="2" fill="currentColor"/>
                </svg>
            </div>
            <div class="login-heading">{login_header_title}</div>
            <div class="login-description">{login_header_description}</div>
        </div>
        """


        st.markdown(
            "\n".join(
                line.strip()
                for line in raw_header_html.strip().splitlines()
            ),
            unsafe_allow_html=True
        )


        if st.session_state.get("registration_success"):
            st.toast(
                "Access request submitted. Please wait for moderator approval."
            )
            st.session_state["registration_success"] = False


        if st.session_state["auth_page"] == "Sign In":
            with st.form("professional_login"):
                username = st.text_input(
                    "Username or email",
                    placeholder="Enter your username or email address",
                    key="login_user"
                )


                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                    key="login_pass"
                )


                st.markdown(
                    "<div style='height: 5px;'></div>",
                    unsafe_allow_html=True
                )


                submit = st.form_submit_button(
                    "Sign In to Console",
                    use_container_width=True
                )


                if submit:
                    if not username.strip() or not password:
                        st.error("Please enter your username or email and password.")
                    else:
                        user = verify_db_user(username, password)


                        if user:
                            if user["approval_status"] == "Pending":
                                st.info("Your account is awaiting moderator approval.")
                            elif user["approval_status"] == "Blocked":
                                st.error("This account has been blocked by a moderator.")
                            elif user["approval_status"] != "Approved":
                                st.error("This account has not been approved for access.")
                            else:
                                st.session_state["logged_in"] = True
                                st.session_state["admin_username"] = user["username"]
                                st.session_state["admin_role"] = user["role"]
                                st.session_state["auth_token"] = create_auth_session(user["username"])
                                st.query_params["auth"] = st.session_state["auth_token"]
                                st.rerun()
                        else:
                            st.error("Invalid username, email, or password.")


            st.button(
                "Forgot password?",
                use_container_width=True,
                on_click=set_auth_page,
                args=("Forgot Password",)
            )


            st.markdown(
                "<div style='text-align:center; color:#94a3b8; font-size:13px; margin-top:18px;'>"
                "Don't have an account?"
                "</div>",
                unsafe_allow_html=True
            )
            st.button(
                "Create new account",
                use_container_width=True,
                on_click=set_auth_page,
                args=("Create Account",)
            )

        elif st.session_state["auth_page"] == "Forgot Password":
            reset_email = st.text_input(
                "Email address",
                value=st.session_state["reset_email"],
                placeholder="Enter your registered email address",
                key="reset_email_input"
            )

            render_password_reset_request(reset_email)

            if st.session_state["reset_email"]:
                with st.form("reset_password_form"):
                    reset_code = st.text_input(
                        "6-digit reset code",
                        placeholder="Enter the code from your email",
                        key="reset_code"
                    )
                    reset_password_value = st.text_input(
                        "New password",
                        type="password",
                        placeholder="Enter a new password",
                        key="reset_new_password"
                    )
                    reset_confirm_password = st.text_input(
                        "Confirm new password",
                        type="password",
                        placeholder="Re-enter the new password",
                        key="reset_confirm_password"
                    )
                    reset_submit = st.form_submit_button(
                        "Change password",
                        use_container_width=True
                    )

                    if reset_submit:
                        success, message = reset_password(
                            st.session_state["reset_email"],
                            reset_code,
                            reset_password_value,
                            reset_confirm_password
                        )
                        if success:
                            st.session_state["reset_email"] = ""
                            st.session_state["reset_email_resend_deadline"] = 0.0
                            st.session_state["reset_email_feedback"] = ""
                            st.session_state["reset_email_feedback_address"] = ""
                            st.session_state["auth_page"] = "Sign In"
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

            st.button(
                "Back to sign in",
                use_container_width=True,
                on_click=set_auth_page,
                args=("Sign In",)
            )

        else:
            if st.session_state["clear_signup_passwords"]:
                st.session_state["signup_pass"] = ""
                st.session_state["signup_confirm"] = ""
                st.session_state["clear_signup_passwords"] = False

            if st.session_state["signup_password_error"]:
                st.error(st.session_state["signup_password_error"])
                st.session_state["signup_password_error"] = ""

            with st.form("facebook_style_signup", clear_on_submit=False):
                full_name = st.text_input(
                    "Full name",
                    placeholder="Enter your full name",
                    key="signup_full_name"
                )


                new_username = st.text_input(
                    "Username",
                    placeholder="Choose a username",
                    key="signup_user"
                )


                email = st.text_input(
                    "Email address",
                    placeholder="Enter your email address",
                    key="signup_email"
                )

                st.markdown(
                    '<div style="color:#e2e8f0;font-weight:600;font-size:13.5px;'
                    'margin-bottom:6px;">Account type</div>',
                    unsafe_allow_html=True
                )
                selected_account_type = st.pills(
                    "Account type",
                    ["Administrator", "Counselor"],
                    selection_mode="single",
                    default="Administrator",
                    key="signup_role",
                    label_visibility="collapsed",
                )
                requested_role = (
                    "Admin" if selected_account_type == "Administrator" else "Counselor"
                )

                col_pass, col_confirm = st.columns(2)


                with col_pass:
                    new_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Create a password",
                        key="signup_pass"
                    )


                with col_confirm:
                    confirm_password = st.text_input(
                        "Confirm password",
                        type="password",
                        placeholder="Re-enter password",
                        key="signup_confirm"
                    )


                st.info(
                    "A moderator must approve your request before you can sign in."
                )


                st.markdown(
                    """
                    <div style="
                        color:#64748b;
                        font-size:12px;
                        margin-top:10px;
                        text-align:center;
                    ">
                        By creating an account, you agree to follow your institution’s
                        data-access and compliance policies.
                    </div>
                    """,
                    unsafe_allow_html=True
                )


                st.markdown(
                    "<div style='height: 8px;'></div>",
                    unsafe_allow_html=True
                )


                submit_signup = st.form_submit_button(
                    "Submit access request",
                    use_container_width=True
                )


                if submit_signup:
                    if not full_name.strip():
                        st.error("Please enter your full name.")


                    elif not new_username.strip():
                        st.error("Please choose a username.")


                    elif not email.strip() or "@" not in email:
                        st.error("Please enter a valid email address.")


                    elif not new_password:
                        clear_registration_passwords("Please create a password.")


                    elif len(new_password) < 8:
                        clear_registration_passwords(
                            "Password must be at least 8 characters long."
                        )


                    elif new_password != confirm_password:
                        clear_registration_passwords("Passwords do not match.")


                    else:
                        success, message = register_new_user(
                            new_username,
                            new_password,
                            full_name,
                            email,
                            requested_role,
                        )


                        if success:
                            st.session_state["registration_success"] = True
                            st.session_state["auth_page"] = "Sign In"
                        else:
                            st.error(f"{message}")

            st.button(
                "Back to sign in",
                use_container_width=True,
                on_click=set_auth_page,
                args=("Sign In",)
            )


    st.stop()


# =====================================================
# =====================================================================
# PASTE THIS BLOCK IN PLACE OF EVERYTHING FROM
#   "# 9. AUTHORIZATION CHECK"   down to the end of your file.
# Sections 1-8 (page config, CSS, database, auth helpers, session
# state, login and registration UI) stay exactly as they are.
# =====================================================================

import html


# =====================================================
# 9. AUTHORIZATION CHECK
# =====================================================


current_username = st.session_state["admin_username"]
current_account = get_user_account(current_username) if current_username else None
current_role = current_account["role"] if current_account else None

ADMIN_ROLES = {"Admin"}
MODERATOR_ROLES = {"Moderator"}
COUNSELOR_ROLES = {"Counselor"}
FULL_ACCESS_ROLES = ADMIN_ROLES | MODERATOR_ROLES | COUNSELOR_ROLES
APPROVER_ROLES = MODERATOR_ROLES
FOLLOWUP_ROLES = MODERATOR_ROLES | COUNSELOR_ROLES

if (
    not current_username
    or not current_account
    or current_account["approval_status"] != "Approved"
    or current_role not in FULL_ACCESS_ROLES
):
    clear_auth_session(token=st.session_state.get("auth_token"))
    st.session_state["logged_in"] = False
    st.session_state["admin_username"] = None
    st.session_state["admin_role"] = None
    st.session_state["auth_token"] = None

    if "auth" in st.query_params:
        del st.query_params["auth"]

    st.error("Your account is not authorized to access this console.")
    st.stop()


# =====================================================
# 10. DASHBOARD THEME
# =====================================================


DASHBOARD_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

:root {
    --ink: #0f172a;
    --muted: #5b6b82;
    --line: #e3e9f1;
    --surface: #ffffff;
    --canvas: #f5f7fa;
    --accent: #0369a1;
    --accent-soft: #e0f2fe;
    --high: #dc2626;
    --med: #f59e0b;
    --low: #22c55e;
}

.stApp,
.stApp p,
.stApp label,
.stApp input,
.stApp button,
.stApp [data-testid="stMarkdownContainer"] {
    font-family: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
}

.stApp {
    background: var(--canvas) !important;
}

header {
    visibility: visible !important;
    background: transparent !important;
}

[data-testid="stToolbar"] {
    display: flex !important;
}

[data-testid="stSidebarCollapseButton"],
[data-testid="collapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    position: relative;
    z-index: 1001;
}

[data-testid="stSidebarCollapseButton"] button,
[data-testid="collapsedControl"] button {
    width: 34px;
    height: 34px;
    min-width: 34px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--surface);
    color: var(--accent);
}

section[data-testid="stMain"] .block-container,
.block-container {
    max-width: 1380px;
    padding: 1.2rem 2rem 2rem !important;

}

/* ---------- Sidebar ---------- */

[data-testid="stSidebar"] {
    min-width: 260px;
    max-width: 260px;
}

.stApp:has(button[aria-label="Expand sidebar"]) [data-testid="stSidebar"] {
    width: 0 !important;
    min-width: 0 !important;
    max-width: 0 !important;
    flex-basis: 0 !important;
}

section[data-testid="stSidebar"] {
    background: #eef4fa;
    border-right: 1px solid var(--line);
}

section[data-testid="stSidebar"] > div {
    padding-top: 1.25rem;
}

.side-brand {
    margin: 0 4px 18px;
    padding: 16px 16px 15px;
    border-radius: 10px;
    background: #0f172a;
}

.side-brand-title {
    color: #ffffff;
    font-size: 17px;
    font-weight: 600;
    line-height: 1.25;
}

.side-brand-sub {
    color: #7dd3fc;
    font-size: 12.5px;
    margin-top: 4px;
}

.workspace-section-label {
    margin: 0 6px 6px;
    padding: 9px 10px 8px;
    border-bottom: 1px solid #d5e0eb;
    color: var(--muted);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}

section[data-testid="stSidebar"] [data-testid="stRadio"] label {
    min-height: 46px;
    margin: 2px 0;
    padding: 9px 12px;
    border-radius: 8px;
    color: var(--ink);
    font-size: 14.5px;
    font-weight: 500;
    border: 1px solid transparent;
}

section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: rgba(3, 105, 161, 0.07);
}

section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background: #ffffff;
    color: var(--ink);
    font-weight: 600;
    border-color: #bfdbfe;
    box-shadow: inset 3px 0 0 var(--accent);
}

section[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 2px;
}

section[data-testid="stSidebar"] [role="radio"] {
    display: none;
}

.side-user {
    margin: 22px 4px 0;
    padding-top: 14px;
    border-top: 1px solid #cfe0f1;
    display: flex;
    align-items: center;
    gap: 10px;
}

.side-user-avatar {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: var(--accent);
    color: #ffffff;
    font-size: 13px;
    font-weight: 600;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.side-user-name {
    color: var(--ink);
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.2;
}

.side-user-role {
    color: var(--muted);
    font-size: 12px;
}

.side-version {
    margin: 14px 4px 0;
    color: var(--muted);
    font-size: 11.5px;
}

/* ---------- Typography ---------- */

.stApp h1,
.stApp h2,
.stApp h3,
.stApp [data-testid="stWidgetLabel"] * {
    color: var(--ink) !important;
}

.stApp h3 {
    font-size: 18px;
    font-weight: 600;
    letter-spacing: -0.01em;
}

.page-title {
    color: var(--ink);
    font-size: 27px;
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.2;
}

.page-subtitle {
    color: var(--muted);
    font-size: 14px;
    margin-top: 4px;
}

.meta-row {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 14px;
}

.meta-date {
    color: var(--muted);
    font-size: 13px;
}

.pill {
    background: var(--accent-soft);
    color: #075985;
    font-size: 13px;
    font-weight: 600;
    padding: 5px 12px;
    border-radius: 999px;
}

.section-note {
    color: var(--muted);
    font-size: 13.5px;
    margin: -4px 0 14px;
}

/* ---------- Summary strip and composition bar ---------- */

.summary-panel {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 22px 26px 20px;
    margin-bottom: 20px;
}

.stat-strip {
    display: flex;
    align-items: stretch;
}

.stat {
    flex: 1;
    padding: 0 26px;
    border-left: 1px solid var(--line);
}

.stat:first-child {
    padding-left: 0;
    border-left: none;
}

.stat-label {
    color: var(--muted);
    font-size: 13.5px;
    font-weight: 500;
}

.stat-value {
    color: var(--ink);
    font-size: 38px;
    font-weight: 600;
    line-height: 1.15;
    margin: 4px 0 2px;
    font-variant-numeric: tabular-nums;
}

.stat-value.high { color: #b91c1c; }
.stat-value.med { color: #b45309; }
.stat-value.low { color: #15803d; }

.stat-note {
    color: var(--muted);
    font-size: 12.5px;
}

.comp-bar {
    display: flex;
    height: 14px;
    border-radius: 7px;
    overflow: hidden;
    background: #e5e9f0;
    margin-top: 22px;
    gap: 2px;
}

.seg-high { background: var(--high); }
.seg-med { background: var(--med); }
.seg-low { background: var(--low); }
.seg-other { background: #94a3b8; }

.comp-legend {
    display: flex;
    gap: 22px;
    margin-top: 10px;
    color: var(--muted);
    font-size: 13px;
}

.comp-legend span {
    display: inline-flex;
    align-items: center;
    gap: 7px;
}

.dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    display: inline-block;
}

/* ---------- Watchlist ---------- */

.watch-head {
    color: var(--ink);
    font-size: 17px;
    font-weight: 600;
    margin-bottom: 2px;
}

.watch-sub {
    color: var(--muted);
    font-size: 13px;
    margin-bottom: 12px;
}

.watch-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 11px 0;
    border-top: 1px solid var(--line);
}

.watch-code {
    color: var(--ink);
    font-size: 14.5px;
    font-weight: 600;
}

.watch-meta {
    color: var(--muted);
    font-size: 12.5px;
    margin-top: 2px;
}

.trend-icon {
    width: 26px;
    height: 26px;
    vertical-align: middle;
    margin-left: 4px;
}

.trend-status {
    margin-left: 4px;
    font-weight: 600;
    vertical-align: middle;
}

.trend-declining {
    color: #dc2626;
}

.trend-watch {
    color: #d97706;
}

.trend-stable {
    color: #16a34a;
}

@keyframes trend-shine {
    from {
        opacity: 0.72;
        text-shadow: 0 0 0 transparent;
        filter: drop-shadow(0 0 0 transparent);
    }
    to {
        opacity: 1;
        text-shadow: 0 0 7px currentColor;
        filter: drop-shadow(0 0 5px currentColor);
    }
}

.trend-icon.trend-declining,
.trend-status.trend-declining {
    animation: trend-shine 1.3s ease-in-out infinite alternate;
}

@media (prefers-reduced-motion: reduce) {
    .trend-icon.trend-declining,
    .trend-status.trend-declining {
        animation: none;
    }
}

.watch-score {
    color: var(--ink);
    font-size: 20px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
}

.chip {
    display: inline-block;
    font-size: 12px;
    font-weight: 600;
    padding: 2px 9px;
    border-radius: 999px;
    margin-right: 6px;
}

.chip-high { background: #fee2e2; color: #991b1b; }
.chip-medium { background: #fef3c7; color: #92400e; }
.chip-low { background: #dcfce7; color: #166534; }
.chip-no-data { background: #e2e8f0; color: #475569; }

/* ---------- Identity result ---------- */

.id-card-top {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 16px;
}

.id-avatar {
    width: 52px;
    height: 52px;
    border-radius: 50%;
    background: var(--accent-soft);
    color: #075985;
    font-size: 19px;
    font-weight: 600;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.id-name {
    color: var(--ink);
    font-size: 21px;
    font-weight: 600;
    line-height: 1.2;
}

.id-code {
    color: var(--muted);
    font-size: 13.5px;
    margin-top: 2px;
}

.id-row {
    display: flex;
    justify-content: space-between;
    padding: 10px 0;
    border-top: 1px solid var(--line);
    font-size: 14px;
}

.id-row span:first-child {
    color: var(--muted);
}

.id-row span:last-child {
    color: var(--ink);
    font-weight: 500;
}

.id-row .id-email {
    overflow-wrap: anywhere;
    text-align: right;
}

.empty-state {
    padding: 34px 10px;
    text-align: center;
    color: var(--muted);
    font-size: 14px;
    line-height: 1.6;
}

.empty-state strong {
    display: block;
    color: var(--ink);
    font-size: 16px;
    margin-bottom: 4px;
}

/* ---------- Widgets ---------- */

[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--surface);
    border-color: var(--line) !important;
    border-radius: 10px !important;
}

.stApp [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
.stApp [data-testid="stTextInput"] input,
.stApp [data-testid="stMultiSelect"] div[data-baseweb="select"] > div {
    background: #ffffff !important;
    border-color: var(--line) !important;
    border-radius: 8px !important;
}

.stApp:has(.brand-panel) [data-testid="stSelectbox"] div[data-baseweb="select"],
.stApp:has(.brand-panel) [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
.stApp:has(.brand-panel) [data-testid="stSelectbox"] [role="combobox"] {
    background: #172b50 !important;
    border: 1px solid rgba(56, 189, 248, 0.4) !important;
    border-radius: 10px !important;
    min-height: 48px !important;
    color: #f8fafc !important;
}

.stApp:has(.brand-panel) [data-testid="stSelectbox"] div[data-baseweb="select"] div {
    background: #172b50 !important;
    color: #f8fafc !important;
}

.stApp:has(.brand-panel) [data-testid="stSelectbox"] * {
    background-color: #172b50 !important;
    color: #f8fafc !important;
}

.stApp:has(.brand-panel) [data-testid="stSelectbox"] button,
.stApp:has(.brand-panel) [data-testid="stSelectbox"] svg {
    background: transparent !important;
    fill: #f8fafc !important;
}

.stApp:has(.brand-panel) [data-testid="stSelectbox"] [role="combobox"] *,
.stApp:has(.brand-panel) [data-testid="stSelectbox"] svg {
    color: #f8fafc !important;
    fill: #f8fafc !important;
}

.stApp:has(.brand-panel) [data-testid="stSelectbox"] div[data-baseweb="select"]:focus-within,
.stApp:has(.brand-panel) [data-testid="stSelectbox"] div[data-baseweb="select"]:hover {
    background: #1e3a8a !important;
    border-color: #38bdf8 !important;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
}

.stApp:has(.brand-panel) [data-testid="stRadio"] label {
    color: #e2e8f0 !important;
    background: transparent !important;
    border: none !important;
    border-radius: 8px !important;
    min-height: 48px;
    display: flex;
    align-items: center;
    padding: 0 16px;
}

.stApp:has(.brand-panel) [data-testid="stRadio"] label:has(input:checked) {
    background: rgba(56, 189, 248, 0.12) !important;
    color: #ffffff !important;
}

.stApp:has(.brand-panel) [data-testid="stRadio"] [role="radiogroup"] {
    width: 100%;
    min-height: 48px;
    background: #172b50 !important;
    border: 1px solid rgba(56, 189, 248, 0.4) !important;
    border-radius: 10px !important;
    padding: 4px;
    gap: 4px;
}

.stApp:has(.brand-panel) [data-testid="stPills"] {
    width: 100%;
    min-height: 48px;
    background: #172b50 !important;
    border: 1px solid rgba(56, 189, 248, 0.4) !important;
    border-radius: 10px !important;
    padding: 4px;
}

.stApp:has(.brand-panel) [data-testid="stPills"] button {
    min-height: 38px;
    border: none !important;
    border-radius: 8px !important;
    color: #ffffff !important;
    background: transparent !important;
}

.stApp:has(.brand-panel) [data-testid="stPills"] button p,
.stApp:has(.brand-panel) [data-testid="stPills"] button span,
.stApp:has(.brand-panel) [data-testid="stPills"] button div {
    color: #ffffff !important;
    opacity: 1 !important;
    visibility: visible !important;
}

.stApp:has(.brand-panel) [data-testid="stPills"] button[aria-pressed="true"] {
    background: #1e3a8a !important;
    color: #ffffff !important;
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.35);
}

.stApp [data-testid="stTextInput"] input {
    color: var(--ink) !important;
}

.stApp button[kind="primary"] {
    background: var(--accent);
    border: 1px solid var(--accent);
    border-radius: 8px;
    color: #ffffff;
    font-weight: 600;
}

.stApp button[kind="primary"]:hover {
    background: #075985;
    border-color: #075985;
    color: #ffffff;
}

.stApp button[kind="secondary"] {
    border-radius: 8px;
    border: 1px solid #cbd5e1;
    background: #ffffff;
    color: var(--ink);
}

.stApp [data-testid="stDataFrame"] {
    background: #ffffff;
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: none;
}

.stApp [data-testid="stCaptionContainer"] {
    color: var(--muted);
}

hr {
    border-color: var(--line);
}

.footer-note {
    text-align: center;
    color: var(--muted);
    font-size: 12.5px;
    padding: 6px 0 12px;
}

/* ---------- Account avatar popover ---------- */

[data-testid="stPopover"] button svg,
[data-testid="stPopover"] button [aria-label="expand_more"],
[data-testid="stPopover"] button [aria-label="expand_less"],
[data-testid="stPopover"] button [aria-label="expand_more"] + *,
[data-testid="stPopover"] button [aria-label="expand_less"] + * {
    display: none !important;
}

[data-testid="stPopover"] button {
    width: 38px !important;
    min-width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    max-height: 38px !important;
    padding: 0 !important;
    position: relative !important;
    border: 2px solid #ffffff !important;
    border-radius: 50% !important;
    background: var(--accent) !important;
    color: #ffffff !important;
    box-shadow: 0 0 0 1px var(--line) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    line-height: 38px !important;
    font-size: 14px !important;
    font-weight: 600 !important;
}

[data-testid="stPopover"] button > div > div:last-child,
[data-testid="stPopover"] button > div > span:last-child,
[data-testid="stPopover"] button > div > svg:last-child {
    display: none !important;
}

[data-testid="stPopover"] button p {
    display: flex !important;
    position: absolute !important;
    inset: 0 !important;
    width: 38px !important;
    height: 38px !important;
    margin: 0 !important;
    padding: 0 !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    line-height: 38px !important;
    font-size: 14px !important;
    color: #ffffff !important;
}

.pop-name {
    color: var(--ink);
    font-size: 14px;
    font-weight: 600;
}

.pop-role {
    color: var(--muted);
    font-size: 12.5px;
    margin: 2px 0 10px;
}
</style>
"""

st.markdown(DASHBOARD_CSS, unsafe_allow_html=True)


# =====================================================
# 11. HELPERS
# =====================================================


BAND_ORDER = ["High", "Medium", "Low", "No data"]

REASON_LABELS = {
    "COUNSELOR_REFERRAL": "Counselor referral review",
    "COUNSELING_ASSESSMENT": "Counseling assessment",
    "COUNSELING_INTERVENTION": "Counseling intervention",
    "ACADEMIC_ADVISING": "Academic advising",
    "PARENT_MEETING": "Parent meeting",
}

DECISION_CATEGORIES = [
    "1-on-1 Academic Mentoring",
    "Attendance Recovery Plan",
    "Assignment / Quiz Deadline Extension",
    "Parent / Guardian Outreach",
    "Peer Tutoring / Extra Lab",
    "Counseling Check-in",
    "No Action Needed (Monitor)",
]


def now_ist():
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def esc(value):
    return "" if value is None else html.escape(str(value))


def trend_image(declining):
    if declining:
        symbol = '<path d="M16 4h8v18h10L20 36 6 22h10z" fill="#dc2626"/>'
    else:
        symbol = '<path d="M5 16h27m-8-8 8 8-8 8" stroke="#16a34a" stroke-width="4"/>'
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" '
        'viewBox="0 0 40 40" fill="none">'
        f'<g stroke-linecap="round" stroke-linejoin="round">{symbol}</g>'
        '</svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(
        svg.encode("utf-8")
    ).decode("ascii")


def reason_label(code):
    return REASON_LABELS.get(code, str(code).replace("_", " ").capitalize())


def render_html(raw):
    # Single-line HTML so Markdown never treats indentation as a code block.
    st.markdown(
        "".join(line.strip() for line in raw.strip().splitlines()),
        unsafe_allow_html=True
    )


def initials(name):
    parts = [part for part in str(name or "").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:1].upper()
    return (parts[0][:1] + parts[-1][:1]).upper()


@st.cache_data(ttl=60, show_spinner="Loading cohort data...")
def load_cohort(batch, db_path):
    results = compute_batch_risk_scores(batch, db_path=db_path)
    metric_students = compute_metric_batch_risks(batch, db_path)
    alert_summary = process_risk_alerts(batch, metric_students, db_path)
    students = [
        {**student, "batch_id": batch}
        for student in results.get("students", [])
    ]
    return students, now_ist().strftime("%d %b %Y, %H:%M IST"), alert_summary


def risk_analytics_code_map(df, batch_order):
    code_map = {}

    for batch_index, batch_id in enumerate(batch_order, start=1):
        codes = sorted(
            df.loc[df["batch_id"] == batch_id, "student_code"]
            .dropna()
            .astype(str)
            .unique()
        )
        if len(codes) > 100:
            raise ValueError(
                f"Batch {batch_id} has more than 100 students; "
                "the risk analytics code range would overlap the next batch."
            )

        first_number = batch_index * 100
        code_map.update({
            (batch_id, code): f"STU-2026-{first_number + offset:03d}"
            for offset, code in enumerate(codes)
        })

    return code_map


def get_batch_ids():
    conn = get_db_connection()

    try:
        rows = conn.execute(
            """
            SELECT DISTINCT batch_id
            FROM students_identity
            WHERE batch_id IS NOT NULL AND TRIM(batch_id) != ''
            ORDER BY batch_id
            """
        ).fetchall()
    finally:
        conn.close()

    return sorted({row["batch_id"] for row in rows} | {"PY-2026-05"})


def band_chip(band):
    css = {
        "High": "chip-high",
        "Medium": "chip-medium",
        "Low": "chip-low",
        "No data": "chip-no-data",
    }.get(band, "chip-no-data")
    return f'<span class="chip {css}">{esc(band)}</span>'


def highlight_risk(value):
    if value == "High":
        return "background-color:#fee2e2; color:#991b1b; font-weight:600;"
    if value == "Medium":
        return "background-color:#fef3c7; color:#92400e; font-weight:600;"
    if value == "Low":
        return "background-color:#dcfce7; color:#166534; font-weight:600;"
    return "background-color:#e2e8f0; color:#475569; font-weight:600;"


def highlight_trend(value):
    if value.startswith("↓"):
        return "color:#dc2626; font-weight:700;"
    if value.startswith("◉"):
        return "color:#d97706; font-weight:700;"
    if value.startswith("→"):
        return "color:#16a34a; font-weight:700;"
    return "color:#64748b; font-weight:600;"


# =====================================================
# 12. SIDEBAR
# =====================================================


portal_label = (
    "Administration portal"
    if current_role in ADMIN_ROLES
    else "Moderator portal"
    if current_role in MODERATOR_ROLES
    else "Counselor portal"
)

render_html(f"""
<div class="side-brand" style="background-image:linear-gradient(180deg,rgba(15,23,42,.18),rgba(15,23,42,.82)),url('data:image/jpeg;base64,{SIDEBAR_IMAGE_DATA}');background-size:cover;background-position:center 58%;">
    <div class="side-brand-title">Student Intelligence</div>
    <div class="side-brand-sub">{esc(portal_label)}</div>
</div>
""")

with st.sidebar:
    st.markdown(
        '<div class="workspace-section-label" aria-hidden="true">Workspace</div>',
        unsafe_allow_html=True
    )

NAV_LABELS = {
    "Risk Analytics": "Risk Analytics",
    "Identity Lookup": "Identity Lookup",
    "Compliance Audit": "Compliance Audit",
    "Counselor Follow-up": "Counselor Follow-up",
    "User Approvals": "User Approvals",
}
ALL_BATCHES = "All batches"
admin_views = [
    "Risk Analytics",
    "Identity Lookup",
    "Compliance Audit",
]
moderator_views = [
    "Risk Analytics",
    "Identity Lookup",
    "Compliance Audit",
    "Counselor Follow-up",
    "User Approvals",
]
available_views = (
    moderator_views
    if current_role in MODERATOR_ROLES
    else admin_views
    if current_role in ADMIN_ROLES
    else ["Counselor Follow-up", "Identity Lookup", "Compliance Audit"]
)

active_view = st.sidebar.radio(
    "Workspace",
    available_views,
    format_func=lambda key: NAV_LABELS[key],
    label_visibility="collapsed",
    key=f"workspace_{current_role}"
)

if active_view == "User Approvals" and current_role not in APPROVER_ROLES:
    st.error("Your role does not have permission to approve account requests.")
    st.stop()
if active_view == "Counselor Follow-up" and current_role not in FOLLOWUP_ROLES:
    st.error("Your role does not have permission to access counselor follow-up records.")
    st.stop()

batch_ids = get_batch_ids()
batch_id = st.sidebar.selectbox(
    "Cohort",
    [ALL_BATCHES, *batch_ids],
    index=0,
    key="cohort_selector"
)
is_overall = batch_id == ALL_BATCHES

if st.sidebar.button("Refresh data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

with st.sidebar:
    render_html(f"""
    <div class="side-user">
        <div class="side-user-avatar">{esc(current_username[:1].upper())}</div>
        <div>
            <div class="side-user-name">{esc(current_username)}</div>
            <div class="side-user-role">{esc(current_role)}</div>
        </div>
    </div>
    <div class="side-version">Enterprise console v1.1</div>
    """)


# =====================================================
# 13. PAGE HEADER
# =====================================================


VIEW_TITLES = {
    "Risk Analytics": ("Risk analytics", "Review cohort risk, refer students to counselors, and act on counselor decisions."),
    "Identity Lookup": ("Identity lookup", "Reveal a student's identity for an approved purpose. Every lookup is logged."),
    "Compliance Audit": ("Compliance audit", "Review identity access and shared student-support decisions."),
    "Counselor Follow-up": ("Counselor follow-up", "Review referrals and high-risk alerts, decide support actions, and log private notes."),
    "User Approvals": ("User approvals", "Review and manage Admin and Counselor access."),
}
page_title, page_subtitle = VIEW_TITLES[active_view]
cohort_label = "Overall" if is_overall else f"Cohort {batch_id}"

header_left, header_mid, header_right = st.columns(
    [6, 3.4, 0.8],
    vertical_alignment="center"
)

with header_left:
    render_html(f"""
    <div style="margin: 2px 0 18px;">
        <div class="page-title">{esc(page_title)}</div>
        <div class="page-subtitle">{esc(page_subtitle)}</div>
    </div>
    """)

with header_mid:
    render_html(f"""
    <div class="meta-row" style="margin-bottom:16px;">
        <span class="pill">{esc(cohort_label)}</span>
        <span class="meta-date">{esc(now_ist().strftime("%A, %d %B %Y"))}</span>
    </div>
    """)

with header_right:
    with st.popover(current_username[:1].upper(), use_container_width=False):
        render_html(f"""
        <div style="min-width:160px;">
            <div class="pop-name">{esc(current_username)}</div>
            <div class="pop-role">{esc(current_role)}</div>
        </div>
        """)

        if st.button("Log out", key="header_logout", use_container_width=True):
            clear_auth_session(token=st.session_state.get("auth_token"))
            st.session_state["logged_in"] = False
            st.session_state["admin_username"] = None
            st.session_state["admin_role"] = None
            st.session_state["auth_token"] = None

            if "auth" in st.query_params:
                del st.query_params["auth"]

            st.rerun()


# =====================================================
# 14. RISK ANALYTICS
# =====================================================


if active_view == "Risk Analytics":
    try:
        batch_breakdown = []
        alert_summaries = []
        if is_overall:
            students = []
            loaded_at = now_ist().strftime("%d %b %Y, %H:%M IST")

            for cohort_id in batch_ids:
                cohort_students, loaded_at, alert_summary = load_cohort(
                    cohort_id, str(DB_PATH)
                )
                students.extend(cohort_students)
                alert_summaries.append(alert_summary)
                cohort_df = pd.DataFrame(
                    cohort_students,
                    columns=["risk_band", "trend_warning"]
                )
                batch_breakdown.append({
                    "Batch": cohort_id,
                    "Status": "Active" if cohort_students else "No data yet",
                    "Students": len(cohort_students),
                    "High risk": int((cohort_df["risk_band"] == "High").sum()),
                    "Medium risk": int((cohort_df["risk_band"] == "Medium").sum()),
                    "Low risk": int((cohort_df["risk_band"] == "Low").sum()),
                    "Declining trend": int(cohort_df["trend_warning"].sum()),
                })
        else:
            students, loaded_at, alert_summary = load_cohort(batch_id, str(DB_PATH))
            alert_summaries.append(alert_summary)

        sent_alerts = sum(summary["sent"] for summary in alert_summaries)
        alert_failures = [
            failure
            for summary in alert_summaries
            for failure in summary["failures"]
        ]
        if sent_alerts:
            st.success(f"Sent {sent_alerts} high-risk alert notification(s).")
        if alert_failures:
            st.warning(
                f"{len(alert_failures)} high-risk alert notification(s) need attention. "
                "Configure SMTP/Slack delivery or check the application logs."
            )

        if not students:
            if is_overall:
                st.warning("No student data found in any batch.")
            else:
                st.warning(f"No student data found for batch {batch_id}.")
        else:
            df = pd.DataFrame(students)

            required_columns = [
                "batch_id",
                "student_code",
                "risk_score",
                "risk_band",
                "trend_warning",
                "trend_status",
            ]

            missing_columns = [c for c in required_columns if c not in df.columns]

            if missing_columns:
                st.error(
                    "Risk data is missing required columns: "
                    + ", ".join(missing_columns)
                )
            else:
                df = df[required_columns].copy()
                df["risk_score"] = pd.to_numeric(df["risk_score"], errors="coerce")
                df["trend_warning"] = df["trend_warning"].fillna(False).astype(bool)
                display_code_map = risk_analytics_code_map(df, batch_ids)
                df["display_student_code"] = [
                    display_code_map[(batch, str(code))]
                    for batch, code in zip(df["batch_id"], df["student_code"])
                ]
                support_conn = get_db_connection()
                try:
                    support_statuses = get_student_support_statuses(
                        support_conn,
                        df["student_code"].astype(str).tolist(),
                    )
                except sqlite3.Error:
                    support_statuses = {}
                finally:
                    support_conn.close()
                df["support_status"] = [
                    support_statuses.get(str(code), "Not referred")
                    for code in df["student_code"]
                ]

                total = len(df)
                high_count = int((df["risk_band"] == "High").sum())
                med_count = int((df["risk_band"] == "Medium").sum())
                low_count = int((df["risk_band"] == "Low").sum())
                no_data_count = int((df["risk_band"] == "No data").sum())
                declining_count = int(df["trend_warning"].sum())

                percentage_scope = "of all students" if is_overall else "of cohort"
                watchlist_scope = "across all batches" if is_overall else "in this cohort"

                def pct(count):
                    return f"{count / total:.0%} {percentage_scope}" if total else "No students"

                segments = ""
                for label, count, css in (
                    ("High", high_count, "seg-high"),
                    ("Medium", med_count, "seg-med"),
                    ("Low", low_count, "seg-low"),
                    ("No data", no_data_count, "seg-other"),
                ):
                    if count:
                        segments += (
                            f'<div class="{css}" style="flex:{count};" '
                            f'title="{label}: {count}"></div>'
                        )

                render_html(f"""
                <div class="summary-panel">
                    <div class="stat-strip">
                        <div class="stat">
                            <div class="stat-label">
                                {"Students across batches" if is_overall else "Students in cohort"}
                            </div>
                            <div class="stat-value">{total}</div>
                            <div class="stat-note">Loaded {esc(loaded_at)}</div>
                        </div>
                        <div class="stat">
                            <div class="stat-label">High risk</div>
                            <div class="stat-value high">{high_count}</div>
                            <div class="stat-note">{pct(high_count)}, act now</div>
                        </div>
                        <div class="stat">
                            <div class="stat-label">Medium risk</div>
                            <div class="stat-value med">{med_count}</div>
                            <div class="stat-note">{pct(med_count)}, keep watching</div>
                        </div>
                        <div class="stat">
                            <div class="stat-label">Low risk</div>
                            <div class="stat-value low">{low_count}</div>
                            <div class="stat-note">{pct(low_count)}, stable</div>
                        </div>
                        <div class="stat">
                            <div class="stat-label">Declining trend</div>
                            <div class="stat-value">{declining_count}</div>
                            <div class="stat-note">{pct(declining_count)}</div>
                        </div>
                        <div class="stat">
                            <div class="stat-label">No data</div>
                            <div class="stat-value">{no_data_count}</div>
                            <div class="stat-note">Missing complete weekly metrics</div>
                        </div>
                    </div>
                    <div class="comp-bar">{segments}</div>
                    <div class="comp-legend">
                        <span><i class="dot seg-high"></i>High {high_count}</span>
                        <span><i class="dot seg-med"></i>Medium {med_count}</span>
                        <span><i class="dot seg-low"></i>Low {low_count}</span>
                        <span><i class="dot seg-other"></i>No data {no_data_count}</span>
                    </div>
                </div>
                """)

                if is_overall:
                    st.subheader("Batch-by-batch breakdown")
                    st.dataframe(
                        pd.DataFrame(batch_breakdown),
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Batch": st.column_config.TextColumn("Batch"),
                            "Status": st.column_config.TextColumn("Status"),
                            "Students": st.column_config.NumberColumn("Students"),
                            "High risk": st.column_config.NumberColumn("High risk"),
                            "Medium risk": st.column_config.NumberColumn("Medium risk"),
                            "Low risk": st.column_config.NumberColumn("Low risk"),
                            "Declining trend": st.column_config.NumberColumn("Declining trend"),
                        }
                    )

                table_col, watch_col = st.columns([2.3, 1], gap="large")

                # ----- Student table with filters -----
                with table_col:
                    with st.container(border=True):
                        table_title = (
                            "Students across all batches"
                            if is_overall
                            else f"Students in {batch_id}"
                        )
                        st.subheader(table_title)
                        st.markdown(
                            "<div class='section-note'>Filter the students, then click a column header to sort.</div>",
                            unsafe_allow_html=True
                        )

                        f1, f2, f3 = st.columns([1.3, 1.5, 1], vertical_alignment="bottom")

                        with f1:
                            search_text = st.text_input(
                                "Search",
                                placeholder="Student code",
                                key=f"risk_search_{batch_id}"
                            )

                        with f2:
                            present_bands = [b for b in BAND_ORDER if b in set(df["risk_band"])]
                            chosen_bands = st.multiselect(
                                "Risk band",
                                present_bands,
                                default=present_bands,
                                key=f"risk_bands_{batch_id}_{'_'.join(present_bands)}"
                            )

                        with f3:
                            declining_only = st.toggle(
                                "Declining trend only",
                                key=f"risk_declining_{batch_id}"
                            )

                        filtered = df[df["risk_band"].isin(chosen_bands)]

                        if search_text.strip():
                            search_term = search_text.strip()
                            matches_source_code = (
                                filtered["student_code"]
                                .astype(str)
                                .str.contains(
                                    search_term,
                                    case=False,
                                    na=False,
                                    regex=False
                                )
                            )
                            matches_display_code = (
                                filtered["display_student_code"]
                                .astype(str)
                                .str.contains(
                                    search_term,
                                    case=False,
                                    na=False,
                                    regex=False
                                )
                            )
                            filtered = filtered[
                                matches_source_code | matches_display_code
                            ]

                        if declining_only:
                            filtered = filtered[filtered["trend_warning"]]

                        filtered = filtered.sort_values(
                            "risk_score", ascending=False, na_position="last"
                        )

                        if filtered.empty:
                            st.info("No students match these filters. Clear a filter to see more.")
                        else:
                            display_columns = [
                                "student_code",
                                "risk_score",
                                "risk_band",
                            ]
                            if is_overall:
                                display_columns.insert(0, "batch_id")
                            display_df = filtered[display_columns].copy()
                            display_df["student_code"] = filtered["display_student_code"]
                            display_df["trend_status"] = filtered["trend_status"].map({
                                "Declining": "↓ Declining",
                                "Watch": "◉ Watch",
                                "Stable": "→ Stable",
                                "Insufficient history": "— Insufficient history",
                                "No data": "— No data",
                            })
                            display_df["support_status"] = filtered["support_status"]
                            download_df = filtered.drop(
                                columns=["display_student_code"]
                            ).copy()
                            download_df["student_code"] = filtered["display_student_code"]
                            download_df["trend_warning"] = download_df["trend_status"]
                            download_df = download_df.drop(columns=["trend_status"])
                            if not is_overall:
                                download_df = download_df.drop(columns=["batch_id"])

                            score_max = df["risk_score"].max()
                            scale = 100.0 if pd.notna(score_max) and score_max > 1 else 1.0

                            st.dataframe(
                                display_df.style
                                .map(highlight_risk, subset=["risk_band"])
                                .map(highlight_trend, subset=["trend_status"]),
                                use_container_width=True,
                                hide_index=True,
                                column_config={
                                    "batch_id": st.column_config.TextColumn("Batch"),
                                    "student_code": st.column_config.TextColumn("Student code"),
                                    "risk_score": st.column_config.ProgressColumn(
                                        "Risk score",
                                        min_value=0.0,
                                        max_value=scale,
                                        format="%.1f"
                                    ),
                                    "risk_band": st.column_config.TextColumn("Risk band"),
                                    "trend_status": st.column_config.TextColumn("Trend"),
                                    "support_status": st.column_config.TextColumn("Support status"),
                                }
                            )

                            foot_left, foot_right = st.columns([3, 1], vertical_alignment="center")

                            with foot_left:
                                st.caption(f"Showing {len(filtered)} of {total} students")

                            with foot_right:
                                st.download_button(
                                    "Download CSV",
                                    data=download_df.to_csv(index=False).encode("utf-8"),
                                    file_name=(
                                        "risk_all_batches.csv"
                                        if is_overall
                                        else f"risk_{batch_id}.csv"
                                    ),
                                    mime="text/csv",
                                    use_container_width=True
                                )

                # ----- Watchlist -----
                with watch_col:
                    with st.container(border=True):
                        scored_students = df[df["risk_score"].notna()]
                        top_students = scored_students.sort_values(
                            ["trend_warning", "risk_score"],
                            ascending=[False, False],
                            na_position="last"
                        ).head(5)

                        rows = ""
                        for _, row in top_students.iterrows():
                            score_text = "" if pd.isna(row["risk_score"]) else f"{row['risk_score']:.1f}"
                            trend_label = row["trend_status"]
                            trend_text = f"{trend_label} trend"
                            trend_class = {
                                "Declining": "trend-declining",
                                "Watch": "trend-watch",
                                "Stable": "trend-stable",
                            }.get(trend_label, "")
                            trend_icon_html = ""
                            if trend_label in {"Declining", "Stable"}:
                                trend_icon = trend_image(row["trend_warning"])
                                trend_icon_html = (
                                    f'<img class="trend-icon {trend_class}" '
                                    f'src="{trend_icon}" alt="{esc(trend_text)}" '
                                    f'title="{esc(trend_text)}">'
                                )
                            rows += f"""
                            <div class="watch-row">
                                <div>
                                    <div class="watch-code">{esc(row['display_student_code'])}</div>
                                    <div class="watch-meta">{band_chip(row['risk_band'])}{trend_icon_html}<span class="trend-status {trend_class}">{esc(trend_label)}</span></div>
                                </div>
                                <div class="watch-score">{score_text}</div>
                            </div>
                            """

                        if not rows:
                            rows = """
                            <div class="empty-state">
                                Risk data is not available until complete weekly metrics are recorded.
                            </div>
                            """

                        render_html(f"""
                        <div class="watch-head">Needs attention first</div>
                        <div class="watch-sub">Declining trends first, then highest risk scores {watchlist_scope}.</div>
                        {rows}
                        """)

                # ----- Staff referral & Counselor final decision queue -----
                st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
                with st.container(border=True):
                    st.subheader("Support coordination: Referrals & Counselor decisions")
                    st.markdown(
                        "<div class='section-note'>Refer at-risk students to a Counselor, review shared final decisions, "
                        "and mark completed administrative actions. Private counseling notes stay hidden.</div>",
                        unsafe_allow_html=True,
                    )

                    if "staff_coord_flash" in st.session_state:
                        st.success(st.session_state.pop("staff_coord_flash"))

                    refer_tab, decisions_tab = st.tabs([
                        "Refer student to Counselor",
                        "Counselor final decisions (Staff action queue)",
                    ])

                    with refer_tab:
                        refer_candidates = df[df["risk_band"].isin(["Medium", "High"])].sort_values(
                            ["trend_warning", "risk_score"],
                            ascending=[False, False],
                            na_position="last",
                        )
                        candidate_codes = refer_candidates["student_code"].astype(str).tolist()
                        candidate_labels = {
                            str(row["student_code"]): (
                                f"{row['batch_id']} · {row['display_student_code']} "
                                f"· {row['risk_band']} ({row['support_status']})"
                            )
                            for _, row in refer_candidates.iterrows()
                        }
                        default_refer_code = st.session_state.get("pending_refer_code", None)

                        with st.form("refer_student_form", clear_on_submit=True):
                            refer_code = st.selectbox(
                                "Select student to refer",
                                candidate_codes,
                                format_func=lambda code: candidate_labels[code],
                                key=f"refer_select_{batch_id}",
                                index=candidate_codes.index(default_refer_code)
                                if default_refer_code in candidate_codes
                                else 0,
                            )
                            referral_reason = st.text_area(
                                "Observation / reason for Counselor review",
                                max_chars=1000,
                                placeholder="e.g. Attendance dropped in recent weeks; needs Counselor outreach.",
                            )
                            refer_submitted = st.form_submit_button(
                                "Refer to Counselor",
                                type="primary",
                            )

                        if refer_submitted:
                            conn = get_db_connection()
                            try:
                                ok, message = create_student_referral(
                                    conn,
                                    refer_code,
                                    current_username,
                                    referral_reason,
                                    now_ist().strftime("%Y-%m-%d %H:%M:%S IST"),
                                )
                            except sqlite3.Error:
                                conn.rollback()
                                ok, message = False, "Unable to save the referral. Please try again."
                            finally:
                                conn.close()

                            if ok:
                                st.toast(message)
                                st.session_state["staff_coord_flash"] = message
                                st.session_state["pending_refer_code"] = refer_code
                            else:
                                st.warning(message)

                    with decisions_tab:
                        scope_batches = batch_ids if is_overall else [batch_id]
                        placeholders = ",".join("?" for _ in scope_batches)
                        conn = get_db_connection()
                        try:
                            ensure_workflow_tables(conn)
                            conn.commit()
                            final_decisions = conn.execute(
                                f"""
                                SELECT
                                    f.id,
                                    i.batch_id,
                                    f.student_code,
                                    f.counselor_username,
                                    COALESCE(NULLIF(TRIM(f.decision_category), ''), f.action_taken) AS decision_category,
                                    COALESCE(NULLIF(TRIM(f.staff_instruction), ''), f.action_taken) AS staff_instruction,
                                    f.outcome,
                                    f.staff_status,
                                    f.staff_action_by,
                                    f.staff_completed_at,
                                    f.created_at
                                FROM counselor_followups AS f
                                JOIN students_identity AS i
                                    ON i.student_code = f.student_code
                                WHERE f.is_final_decision = 1
                                  AND i.batch_id IN ({placeholders})
                                ORDER BY
                                    CASE f.staff_status
                                        WHEN 'Pending Staff Action' THEN 0
                                        WHEN 'No Action Needed' THEN 1
                                        ELSE 2
                                    END,
                                    f.id DESC
                                """,
                                scope_batches,
                            ).fetchall()
                        except sqlite3.Error:
                            final_decisions = []
                            st.error("Unable to load Counselor decisions.")
                        finally:
                            conn.close()

                        if not final_decisions:
                            st.info("No Counselor final decisions have been issued for this cohort yet.")
                        else:
                            decision_rows = [
                                {
                                    "Batch": row["batch_id"],
                                    "Student code": (
                                        f"{display_code_map.get((row['batch_id'], row['student_code']), row['student_code'])} "
                                    ),
                                    "Final decision": row["decision_category"],
                                    "Instruction for staff": row["staff_instruction"],
                                    "Outcome": row["outcome"],
                                    "Decided by": row["counselor_username"],
                                    "Decided at": row["created_at"],
                                    "Staff status": row["staff_status"],
                                    "Completed by": row["staff_action_by"] or "—",
                                }
                                for row in final_decisions
                            ]
                            st.dataframe(
                                pd.DataFrame(decision_rows),
                                use_container_width=True,
                                hide_index=True,
                            )

                            pending_actions = [
                                row for row in final_decisions
                                if row["staff_status"] == "Pending Staff Action"
                            ]
                            if pending_actions:
                                pending_by_id = {row["id"]: row for row in pending_actions}
                                with st.form("complete_staff_action_form", clear_on_submit=True):
                                    selected_decision_id = st.selectbox(
                                        "Pending staff action to complete",
                                        list(pending_by_id),
                                        format_func=lambda fid: (
                                            f"{pending_by_id[fid]['batch_id']} · "
                                            f"{display_code_map.get((pending_by_id[fid]['batch_id'], pending_by_id[fid]['student_code']), pending_by_id[fid]['student_code'])} — "
                                            f"{pending_by_id[fid]['decision_category']}"
                                        ),
                                        key=f"pending_action_{batch_id}",
                                    )
                                    staff_action_note = st.text_input(
                                        "Staff completion note (optional)",
                                        max_chars=500,
                                        placeholder="e.g. Sent parent notification email and updated attendance plan.",
                                    )
                                    complete_submitted = st.form_submit_button(
                                        "Mark Staff Action Completed",
                                        type="primary",
                                    )

                                if complete_submitted:
                                    conn = get_db_connection()
                                    try:
                                        ok, message = complete_staff_action(
                                            conn,
                                            selected_decision_id,
                                            current_username,
                                            staff_action_note,
                                            now_ist().strftime("%Y-%m-%d %H:%M:%S IST"),
                                        )
                                    except sqlite3.Error:
                                        conn.rollback()
                                        ok, message = False, "Unable to update staff action status."
                                    finally:
                                        conn.close()

                                    if ok:
                                        st.toast(message)
                                        st.session_state["staff_coord_flash"] = message
                                        st.rerun()
                                    else:
                                        st.warning(message)

    except Exception as error:
        st.error("Error loading batch risk data.")
        st.exception(error)


# =====================================================
# 15. IDENTITY LOOKUP
# =====================================================


if active_view == "Identity Lookup":
    lookup_records = []
    try:
        lookup_batch_ids = batch_ids if is_overall else [batch_id]
        if lookup_batch_ids:
            placeholders = ",".join("?" for _ in lookup_batch_ids)
            conn = get_db_connection()
            try:
                lookup_records = conn.execute(
                    f"""
                SELECT student_code, full_name, email, batch_id, enrolled_on
                    FROM students_identity
                    WHERE batch_id IN ({placeholders})
                    ORDER BY full_name, email
                    """,
                    lookup_batch_ids,
                ).fetchall()
            finally:
                conn.close()
    except sqlite3.Error as error:
        st.error("Unable to load students for identity lookup.")
        st.exception(error)

    student_codes = [record["student_code"] for record in lookup_records]
    lookup_code_map = risk_analytics_code_map(
        pd.DataFrame(
            [
                {
                    "batch_id": record["batch_id"],
                    "student_code": record["student_code"],
                }
                for record in lookup_records
            ],
            columns=["batch_id", "student_code"],
        ),
        batch_ids,
    )
    identity_by_code = {
        record["student_code"]: record for record in lookup_records
    }
    student_labels = {
        record["student_code"]: (
            f"{lookup_code_map[(record['batch_id'], record['student_code'])]}"
        )
        for record in lookup_records
    }

    if not student_codes:
        if is_overall:
            st.info("No students available for lookup across any batch.")
        else:
            st.info("No students available for lookup in this batch.")
    else:
        form_col, result_col = st.columns([1, 1.25], gap="large")

        with form_col:
            with st.container(border=True):
                st.subheader("Request identity")
                st.markdown(
                    "<div class='section-note'>Choose a student code and the reason for this lookup. "
                    "Your username, the reason and the time are saved to the audit log.</div>",
                    unsafe_allow_html=True
                )

                selected_student = st.selectbox(
                    "Student",
                    student_codes,
                    format_func=lambda code: student_labels[code],
                )

                reason_code = st.selectbox(
                    "Reason for access",
                    list(REASON_LABELS.keys()),
                    format_func=reason_label
                )

                if st.button(
                    "Look up identity",
                    type="primary",
                    use_container_width=True
                ):
                    conn = get_db_connection()

                    try:
                        student_record = conn.execute(
                            """
                            SELECT
                                student_code,
                                full_name,
                                email,
                                batch_id,
                                enrolled_on
                            FROM students_identity
                            WHERE student_code = ?
                            """,
                            (selected_student,)
                        ).fetchone()

                        if student_record is None:
                            st.session_state.pop("identity_result", None)
                            st.error("No identity record exists for this student.")
                        else:
                            current_timestamp = now_ist().strftime("%Y-%m-%d %H:%M:%S IST")

                            conn.execute(
                                """
                                INSERT INTO identity_audit_log
                                    (
                                        admin_username,
                                        student_code,
                                        accessed_at,
                                        reason_code
                                    )
                                VALUES (?, ?, ?, ?)
                                """,
                                (
                                    current_username,
                                    selected_student,
                                    current_timestamp,
                                    reason_code
                                )
                            )

                            conn.commit()

                            st.session_state["identity_result"] = {
                                "student_code": student_record["student_code"],
                                "reason": reason_label(reason_code),
                                "accessed_at": current_timestamp,
                            }

                    except sqlite3.Error:
                        conn.rollback()
                        st.error("The lookup failed and nothing was recorded. Please try again.")

                    finally:
                        conn.close()

        with result_col:
            with st.container(border=True):
                result = st.session_state.get("identity_result")

                if result and result["student_code"] in student_codes:
                    identity = identity_by_code[result["student_code"]]
                    render_html(f"""
                    <div class="id-card-top">
                        <div class="id-avatar">{esc(initials(identity['full_name']))}</div>
                        <div>
                            <div class="id-name">{esc(identity['full_name'])}</div>
                        </div>
                    </div>
                    <div class="id-row"><span>Batch</span><span>{esc(identity['batch_id'])}</span></div>
                    <div class="id-row"><span>Email</span><span class="id-email">{esc(identity['email'])}</span></div>
                    <div class="id-row"><span>Enrolled on</span><span>{esc(identity['enrolled_on'])}</span></div>
                    <div class="id-row"><span>Reason for access</span><span>{esc(result['reason'])}</span></div>
                    <div class="id-row"><span>Logged at</span><span>{esc(result['accessed_at'])}</span></div>
                    """)
                else:
                    render_html("""
                    <div class="empty-state">
                        <strong>No identity revealed yet</strong>
                        Pick a student code and a reason, then select Look up identity.
                        The details appear here.
                    </div>
                    """)

        # ----- Recent lookups by this admin -----
        conn = get_db_connection()

        try:
            recent_df = pd.read_sql_query(
                """
                SELECT
                    l.accessed_at,
                    l.student_code,
                    l.reason_code
                FROM identity_audit_log AS l
                WHERE l.admin_username = ?
                ORDER BY l.id DESC
                LIMIT 5
                """,
                conn,
                params=(current_username,)
            )
        except sqlite3.Error:
            recent_df = pd.DataFrame()
        finally:
            conn.close()

        if not recent_df.empty:
            recent_df["reason_code"] = recent_df["reason_code"].map(reason_label)

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

            with st.container(border=True):
                st.subheader("Your recent lookups")
                st.dataframe(
                    recent_df,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "accessed_at": st.column_config.TextColumn("Accessed at"),
                        "student_code": st.column_config.TextColumn("Student code"),
                        "reason_code": st.column_config.TextColumn("Reason"),
                    }
                )


# =====================================================
# 16. COMPLIANCE AUDIT
# =====================================================


if active_view == "Compliance Audit" and current_role not in COUNSELOR_ROLES:
    conn = get_db_connection()

    try:
        audit_df = pd.read_sql_query(
            """
            SELECT
                id,
                admin_username,
                student_code,
                accessed_at,
                reason_code
            FROM identity_audit_log
            ORDER BY id DESC
            """,
            conn
        )

        if audit_df.empty:
            st.info(
                "No identity lookups have been logged yet. Entries appear here as soon as an admin looks up a student."
            )
        else:
            audit_df["admin_username"] = audit_df["admin_username"].fillna("Unknown")

            render_html(f"""
            <div class="summary-panel">
                <div class="stat-strip">
                    <div class="stat">
                        <div class="stat-label">Total lookups</div>
                        <div class="stat-value">{len(audit_df)}</div>
                        <div class="stat-note">All time</div>
                    </div>
                    <div class="stat">
                        <div class="stat-label">Admins</div>
                        <div class="stat-value">{audit_df['admin_username'].nunique()}</div>
                        <div class="stat-note">Who have accessed identities</div>
                    </div>
                    <div class="stat">
                        <div class="stat-label">Students accessed</div>
                        <div class="stat-value">{audit_df['student_code'].nunique()}</div>
                        <div class="stat-note">Distinct student codes</div>
                    </div>
                    <div class="stat">
                        <div class="stat-label">Latest lookup</div>
                        <div class="stat-value" style="font-size:20px; margin-top:12px;">{esc(audit_df.iloc[0]['accessed_at'])}</div>
                        <div class="stat-note">by {esc(audit_df.iloc[0]['admin_username'])}</div>
                    </div>
                </div>
            </div>
            """)

            with st.container(border=True):
                st.subheader("Access log")

                a1, a2, a3 = st.columns(3)

                with a1:
                    admin_filter = st.selectbox(
                        "Admin",
                        ["All admins"] + sorted(audit_df["admin_username"].unique().tolist()),
                        key="audit_admin"
                    )

                with a2:
                    reason_filter = st.selectbox(
                        "Reason",
                        ["All reasons"] + sorted(audit_df["reason_code"].unique().tolist()),
                        format_func=lambda v: v if v == "All reasons" else reason_label(v),
                        key="audit_reason"
                    )

                with a3:
                    code_filter = st.text_input(
                        "Student code",
                        placeholder="Search",
                        key="audit_code"
                    )

                audit_view = audit_df.copy()

                if admin_filter != "All admins":
                    audit_view = audit_view[audit_view["admin_username"] == admin_filter]

                if reason_filter != "All reasons":
                    audit_view = audit_view[audit_view["reason_code"] == reason_filter]

                if code_filter.strip():
                    audit_view = audit_view[
                        audit_view["student_code"].astype(str).str.contains(
                            code_filter.strip(), case=False, na=False, regex=False
                        )
                    ]

                if audit_view.empty:
                    st.info("No log entries match these filters. Clear a filter to see more.")
                else:
                    audit_view["reason_code"] = audit_view["reason_code"].map(reason_label)

                    st.dataframe(
                        audit_view,
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "id": st.column_config.NumberColumn("Entry", width="small"),
                            "admin_username": st.column_config.TextColumn("Admin"),
                            "student_code": st.column_config.TextColumn("Student code"),
                            "accessed_at": st.column_config.TextColumn("Accessed at"),
                            "reason_code": st.column_config.TextColumn("Reason"),
                        }
                    )

                    log_left, log_right = st.columns([3, 1], vertical_alignment="center")

                    with log_left:
                        st.caption(f"Showing {len(audit_view)} of {len(audit_df)} entries")

                    with log_right:
                        st.download_button(
                            "Download CSV",
                            data=audit_view.to_csv(index=False).encode("utf-8"),
                            file_name="identity_audit_log.csv",
                            mime="text/csv",
                            use_container_width=True
                        )

    except sqlite3.Error:
        st.error("Unable to load the audit log. Check the database connection and try again.")

    finally:
        conn.close()


if active_view == "Compliance Audit":
    st.subheader("Counselor and Moderator decisions")
    st.caption(
        "Shared decision summary: student, support action, outcome, author, and time. "
        "Private follow-up notes are not shown here."
    )

    conn = get_db_connection()
    try:
        ensure_workflow_tables(conn)
        conn.commit()

        decision_query = """
            SELECT
                i.batch_id,
                f.student_code,
                f.counselor_username AS recorded_by,
                COALESCE(
                    NULLIF(TRIM(f.decision_category), ''),
                    NULLIF(TRIM(f.action_taken), ''),
                    'Not recorded'
                ) AS decision_category,
                COALESCE(
                    NULLIF(TRIM(f.staff_instruction), ''),
                    NULLIF(TRIM(f.action_taken), ''),
                    'Not recorded'
                ) AS staff_instruction,
                f.outcome,
                CASE WHEN f.is_final_decision = 1 THEN 'Final decision' ELSE 'Follow-up note' END AS record_type,
                f.staff_status,
                COALESCE(NULLIF(TRIM(f.staff_action_by), ''), '—') AS staff_action_by,
                f.created_at
            FROM counselor_followups AS f
            JOIN students_identity AS i
                ON i.student_code = f.student_code
        """
        decision_params = ()
        if not is_overall:
            decision_query += " WHERE i.batch_id = ?"
            decision_params = (batch_id,)
        decision_query += " ORDER BY f.id DESC"

        decision_df = pd.read_sql_query(
            decision_query,
            conn,
            params=decision_params,
        )
    except (sqlite3.Error, pd.errors.DatabaseError) as exc:
        decision_df = None
        st.error(f"Unable to load counselor decision records: {exc}")
    finally:
        conn.close()

    if decision_df is not None:
        if decision_df.empty:
            st.info("No counselor or moderator decisions have been recorded yet.")
        else:
            decision_search = st.text_input(
                "Search decisions",
                placeholder="Student code, decision, or instruction",
                key="decision_audit_search",
            )
            decision_view = decision_df
            if decision_search.strip():
                query = decision_search.strip()
                matches_student = decision_view["student_code"].astype(str).str.contains(
                    query, case=False, na=False, regex=False
                )
                matches_category = decision_view["decision_category"].astype(str).str.contains(
                    query, case=False, na=False, regex=False
                )
                matches_instruction = decision_view["staff_instruction"].astype(str).str.contains(
                    query, case=False, na=False, regex=False
                )
                decision_view = decision_view[
                    matches_student | matches_category | matches_instruction
                ]

            if decision_view.empty:
                st.info("No decision records match this search.")
            else:
                st.dataframe(
                    decision_view,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "batch_id": st.column_config.TextColumn("Batch"),
                        "student_code": st.column_config.TextColumn("Student code"),
                        "recorded_by": st.column_config.TextColumn("Recorded by"),
                        "decision_category": st.column_config.TextColumn("Decision"),
                        "staff_instruction": st.column_config.TextColumn(
                            "Instruction for staff",
                            width="large",
                        ),
                        "outcome": st.column_config.TextColumn("Outcome"),
                        "record_type": st.column_config.TextColumn("Type"),
                        "staff_status": st.column_config.TextColumn("Staff status"),
                        "staff_action_by": st.column_config.TextColumn("Completed by"),
                        "created_at": st.column_config.TextColumn("Recorded at"),
                    },
                )
                st.caption(
                    f"Showing {len(decision_view)} of {len(decision_df)} decisions"
                )


# =====================================================
# 17. USER APPROVALS
# =====================================================


if active_view == "User Approvals":
    st.subheader("Account management")
    st.caption(
        "Moderators can approve account requests and block or unblock Admin and Counselor accounts."
    )

    conn = get_db_connection()
    try:
        managed_account_rows = conn.execute(
            """
            SELECT username, full_name, email, role, approval_status, created_at
            FROM admin_users
            WHERE role IN ('Admin', 'Counselor')
              AND lower(username) != 'admin'
            ORDER BY
                CASE approval_status
                    WHEN 'Pending' THEN 1
                    WHEN 'Approved' THEN 2
                    WHEN 'Blocked' THEN 3
                    ELSE 4
                END,
                created_at,
                username
            """
        ).fetchall()
    except sqlite3.Error:
        managed_account_rows = None
        st.error("Unable to load accounts.")
    finally:
        conn.close()

    if managed_account_rows is None:
        st.stop()

    if managed_account_rows:
        managed_df = pd.DataFrame(
            [
                {
                    "Username": row["username"],
                    "Full name": row["full_name"] or "",
                    "Email": row["email"] or "",
                    "Role": row["role"],
                    "Status": row["approval_status"],
                    "Created": row["created_at"],
                }
                for row in managed_account_rows
            ]
        )
        st.dataframe(managed_df, use_container_width=True, hide_index=True)

        manageable_statuses = {"Approved", "Blocked"}
        manageable_rows = [
            row for row in managed_account_rows
            if row["approval_status"] in manageable_statuses
        ]

        if manageable_rows:
            manageable_by_username = {
                row["username"]: row
                for row in manageable_rows
            }
            managed_username = st.selectbox(
                "Staff account",
                list(manageable_by_username),
                format_func=lambda username: (
                    f"{manageable_by_username[username]['full_name'] or username} "
                    f"({username}) · {manageable_by_username[username]['role']} - "
                    f"{manageable_by_username[username]['approval_status']}"
                ),
                key="managed_staff_account"
            )
            managed_account = manageable_by_username[managed_username]
            managed_status = managed_account["approval_status"]
            managed_role = managed_account["role"]
            managed_role_label = "administrator" if managed_role == "Admin" else "counselor"

            if managed_status == "Approved":
                if st.button(
                    f"Block {managed_role_label}",
                    use_container_width=True,
                    key="block_staff_account"
                ):
                    conn = get_db_connection()
                    try:
                        cursor = conn.execute(
                            """
                            UPDATE admin_users
                            SET approval_status = 'Blocked'
                            WHERE username = ? AND role = ?
                            """,
                            (managed_username, managed_role)
                        )
                        if cursor.rowcount != 1:
                            st.warning("This account was not changed.")
                        else:
                            conn.commit()
                            st.toast(f"{managed_username} has been blocked.")
                            st.rerun()
                    except sqlite3.Error:
                        conn.rollback()
                        st.error("Unable to block this account. Please try again.")
                    finally:
                        conn.close()
            else:
                if st.button(
                    f"Unblock {managed_role_label}",
                    type="primary",
                    use_container_width=True,
                    key="unblock_staff_account"
                ):
                    conn = get_db_connection()
                    try:
                        cursor = conn.execute(
                            """
                            UPDATE admin_users
                            SET approval_status = 'Approved'
                            WHERE username = ? AND role = ?
                            """,
                            (managed_username, managed_role)
                        )
                        if cursor.rowcount != 1:
                            st.warning("This account was not changed.")
                        else:
                            conn.commit()
                            st.toast(f"{managed_username} has been unblocked.")
                            st.rerun()
                    except sqlite3.Error:
                        conn.rollback()
                        st.error("Unable to unblock this account. Please try again.")
                    finally:
                        conn.close()
        else:
            st.info("There are no approved or blocked staff accounts to manage.")

    else:
        st.info("There are no staff accounts.")

    st.divider()
    st.subheader("Pending account requests")
    st.caption(
        "Requests may be for Admin or Counselor access. Only Moderators can approve or reject them."
    )

    conn = None
    try:
        conn = get_db_connection()
        pending_rows = conn.execute(
            """
            SELECT username, full_name, email, role, created_at
            FROM admin_users
            WHERE approval_status = 'Pending'
            ORDER BY created_at, username
            """
        ).fetchall()
    except sqlite3.Error:
        pending_rows = None
        st.error("Unable to load pending account requests.")
    finally:
        if conn is not None:
            conn.close()

    if pending_rows is None:
        st.stop()
    elif not pending_rows:
        st.info("There are no pending account requests.")
    else:
        pending_by_username = {
            row["username"]: row
            for row in pending_rows
        }
        pending_df = pd.DataFrame(
            [
                {
                    "Username": row["username"],
                    "Full name": row["full_name"] or "",
                    "Email": row["email"] or "",
                    "Requested role": row["role"],
                    "Requested at": row["created_at"],
                }
                for row in pending_rows
            ]
        )
        st.dataframe(
            pending_df,
            use_container_width=True,
            hide_index=True
        )

        selected_username = st.selectbox(
            "Account request",
            list(pending_by_username),
            format_func=lambda username: (
                f"{pending_by_username[username]['full_name'] or username} ({username}) "
                f"· {pending_by_username[username]['role']}"
            ),
            key="approval_selected_user"
        )
        approve_col, reject_col = st.columns(2)
        with approve_col:
            if st.button(
                "Approve request",
                type="primary",
                use_container_width=True,
                key="approve_account_request"
            ):
                requested_role = pending_by_username[selected_username]["role"]
                if requested_role not in {"Admin", "Counselor"}:
                    st.error("This request has an unsupported role and cannot be approved.")
                    st.stop()
                conn = get_db_connection()
                try:
                    cursor = conn.execute(
                        """
                        UPDATE admin_users
                        SET approval_status = 'Approved'
                        WHERE username = ? AND role = ?
                          AND approval_status = 'Pending'
                        """,
                        (selected_username, requested_role)
                    )
                    if cursor.rowcount != 1:
                        conn.rollback()
                        st.warning("This request is no longer pending.")
                    else:
                        conn.commit()
                        st.toast(f"{selected_username} approved as {requested_role}.")
                        st.rerun()
                except sqlite3.Error:
                    conn.rollback()
                    st.error("Unable to approve this account. Please try again.")
                finally:
                    conn.close()

        with reject_col:
            if st.button(
                "Reject account",
                use_container_width=True,
                key="reject_account_request"
            ):
                conn = get_db_connection()
                try:
                    cursor = conn.execute(
                        """
                        UPDATE admin_users
                        SET approval_status = 'Rejected'
                        WHERE username = ? AND approval_status = 'Pending'
                        """,
                        (selected_username,)
                    )
                    if cursor.rowcount != 1:
                        conn.rollback()
                        st.warning("This request is no longer pending.")
                    else:
                        conn.commit()
                        st.toast(f"{selected_username}'s request was rejected.")
                        st.rerun()
                except sqlite3.Error:
                    conn.rollback()
                    st.error("Unable to reject this account. Please try again.")
                finally:
                    conn.close()


if active_view == "Counselor Follow-up":
    followup_batch_ids = batch_ids if is_overall else [batch_id]
    placeholders = ",".join("?" for _ in followup_batch_ids)
    conn = get_db_connection()
    try:
        ensure_workflow_tables(conn)
        conn.commit()
        followup_students = conn.execute(
            f"""
            SELECT student_code, batch_id
            FROM students_identity
            WHERE batch_id IN ({placeholders})
            ORDER BY batch_id, student_code
            """,
            followup_batch_ids,
        ).fetchall()
        pending_referral_rows = conn.execute(
            f"""
            SELECT
                r.id,
                r.student_code,
                i.batch_id,
                r.referred_by,
                r.referral_reason,
                r.referred_at
            FROM student_referrals AS r
            JOIN students_identity AS i
                ON i.student_code = r.student_code
            WHERE r.status = 'Pending Counselor Review'
              AND i.batch_id IN ({placeholders})
            ORDER BY r.id DESC
            """,
            followup_batch_ids,
        ).fetchall()
    except sqlite3.Error:
        st.error("Unable to load students for counselor follow-up.")
        followup_students = []
        pending_referral_rows = []
    finally:
        conn.close()

    if not followup_students:
        st.info("No students are available in the selected cohort.")
    else:
        metric_by_code = {}
        for cohort_id in followup_batch_ids:
            for item in compute_batch_risk_scores(cohort_id, str(DB_PATH))["students"]:
                metric_by_code[item["student_code"]] = item

        if any(
            item.get("illustrative_variation")
            for item in metric_by_code.values()
        ):
            st.caption(
                "Synthetic sample metric scores and factor percentages are adjusted "
                "to unique one-decimal illustrative values across sample weeks. "
                "Risk bands remain based on unadjusted metrics."
            )

        def display_metric_score(item):
            value = item.get("risk_score")
            if value is None:
                return value
            return f"{value:.1f}"

        def display_metric_factor(item, factor_name):
            value = item["factors"].get(factor_name)
            if value is None:
                return value
            return f"{value:.1f}"

        followup_code_map = risk_analytics_code_map(
            pd.DataFrame(
                [
                    {"batch_id": row["batch_id"], "student_code": row["student_code"]}
                    for row in followup_students
                ],
                columns=["batch_id", "student_code"],
            ),
            batch_ids,
        )
        pending_by_code = {}
        for row in pending_referral_rows:
            if metric_by_code.get(row["student_code"], {}).get("risk_band") in {"Medium", "High"}:
                pending_by_code.setdefault(row["student_code"], row)

        if "counselor_flash" in st.session_state:
            st.success(st.session_state.pop("counselor_flash"))

        # ----- Pending staff referrals & high-risk metric queue -----
        with st.container(border=True):
            st.subheader("Pending referrals & high-risk review queue")
            st.caption(
                "Students referred by Admin/Staff or currently scoring in the High metric-risk band. "
                "Use Identity Lookup when you need to view a student's contact details."
            )
            referral_rows_display = [
                row for row in pending_referral_rows
                if metric_by_code.get(row["student_code"], {}).get("risk_band") in {"Medium", "High"}
            ]
            queue_tab_ref, queue_tab_high = st.tabs([
                f"Staff referrals ({len(referral_rows_display)})",
                "High metric-risk students",
            ])
            with queue_tab_ref:
                if not referral_rows_display:
                    st.info("No pending staff referrals for the selected cohort.")
                else:
                    ref_table = [
                        {
                            "Batch": row["batch_id"],
                            "Student code": (
                                f"{followup_code_map[(row['batch_id'], row['student_code'])]}"
                            ),
                            "Metric band": metric_by_code.get(row["student_code"], {}).get("risk_band", "No data"),
                            "Metric score": display_metric_score(
                                metric_by_code.get(row["student_code"], {})
                            ),
                            "Referred by": row["referred_by"],
                            "Reason": row["referral_reason"],
                            "Referred at": row["referred_at"],
                        }
                        for row in pending_referral_rows
                        if metric_by_code.get(row["student_code"], {}).get("risk_band") == "High"
                    ]
                    st.dataframe(pd.DataFrame(ref_table), use_container_width=True, hide_index=True)

            with queue_tab_high:
                high_metric_students = [
                    row
                    for row in followup_students
                    if metric_by_code.get(row["student_code"], {}).get("risk_band") == "High"
                ]
                high_metric_students.sort(
                    key=lambda row: metric_by_code[row["student_code"]]["risk_score"],
                    reverse=True,
                )
                high_metric_rows = [
                    {
                        "Batch": row["batch_id"],
                        "Student code": (
                            f"{followup_code_map[(row['batch_id'], row['student_code'])]}"
                        ),
                        "Metric score": display_metric_score(
                            metric_by_code[row["student_code"]]
                        ),
                        "Attendance risk": display_metric_factor(
                            metric_by_code[row["student_code"]], "attendance_risk"
                        ),
                        "Academic risk": display_metric_factor(
                            metric_by_code[row["student_code"]], "academic_risk"
                        ),
                        "Engagement risk": display_metric_factor(
                            metric_by_code[row["student_code"]], "engagement_risk"
                        ),
                        "Referred": "Pending" if row["student_code"] in pending_by_code else "No",
                    }
                    for row in high_metric_students
                ]
                if not high_metric_rows:
                    st.info("No students are currently in the High metric-risk band for this cohort.")
                else:
                    high_df = pd.DataFrame(high_metric_rows)
                    st.dataframe(high_df, use_container_width=True, hide_index=True)

        student_batches = {
            row["student_code"]: row["batch_id"]
            for row in followup_students
        }
        sorted_codes = sorted(
            list(student_batches),
            key=lambda code: (
                0 if code in pending_by_code else 1,
                0 if metric_by_code.get(code, {}).get("risk_band") == "High" else 1,
                -(metric_by_code.get(code, {}).get("risk_score") or -1),
                student_batches[code],
                code,
            )   ,
        )

        def _format_followup_student(code):
            batch = student_batches[code]
            disp = followup_code_map[(batch, code)]
            band = metric_by_code.get(code, {}).get("risk_band", "No data")
            ref_tag = " · [Referred]" if code in pending_by_code else ""
            return f"{batch} · {disp} · {band}{ref_tag}"

        selected_student = st.selectbox(
            "Student code (pending referrals & high-risk shown first)",
            sorted_codes,
            format_func=_format_followup_student,
        )

        selected_metric = metric_by_code.get(selected_student, {})
        if selected_metric.get("risk_score") is not None:
            st.info(
                f"Metric risk: **{selected_metric['risk_band']} ({display_metric_score(selected_metric)}/100)** "
                f"— Week {selected_metric['latest_week']} | "
                f"Attendance risk: {display_metric_factor(selected_metric, 'attendance_risk')}%, "
                f"Academic risk: {display_metric_factor(selected_metric, 'academic_risk')}%, "
                f"Engagement risk: {display_metric_factor(selected_metric, 'engagement_risk')}%"
            )
        if selected_student in pending_by_code:
            ref = pending_by_code[selected_student]
            st.warning(
                f"**Pending Staff Referral** by `{ref['referred_by']}` ({ref['referred_at']}): "
                f"{ref['referral_reason']}"
            )

        outcomes = [
            "Contact attempted",
            "Meeting scheduled",
            "Counseling session completed",
            "Academic support plan agreed",
            "Referred to additional support",
            "No response",
            "Other / pending",
        ]
        with st.form("counselor_followup_form", clear_on_submit=False):
            decision_category = st.selectbox(
                "Counselor decision / support action",
                DECISION_CATEGORIES,
                help="Choose the best action for the student. Shared with Admin/Staff when marked as final decision.",
            )
            staff_instruction = st.text_area(
                "Shared instruction for Admin/Staff",
                max_chars=2000,
                help="Clear next step for Staff to execute (visible to Staff; do not put confidential counseling details here).",
                placeholder="e.g. Grant 5-day assignment extension and schedule weekly attendance check-in.",
            )
            outcome = st.selectbox("Intervention outcome", outcomes)
            note = st.text_area(
                "Private counseling note (confidential)",
                max_chars=5000,
                help="Visible only to Counselors and Moderators. Hidden from Admin/Staff and Compliance Audit.",
            )
            is_final_decision = st.checkbox(
                "Issue as final decision for Staff (closes pending referrals)",
                value=True,
            )
            submitted = st.form_submit_button(
                "Save decision & follow-up",
                type="primary",
            )

        if submitted:
            conn = get_db_connection()
            try:
                ok, message = record_counselor_decision(
                    conn,
                    selected_student,
                    current_username,
                    decision_category,
                    staff_instruction,
                    outcome,
                    note,
                    is_final_decision,
                    now_ist().strftime("%Y-%m-%d %H:%M:%S IST"),
                )
            except sqlite3.Error:
                conn.rollback()
                ok, message = False, "Unable to save the follow-up decision. Please try again."
            finally:
                conn.close()

            if ok:
                st.toast(message)
                st.session_state["counselor_flash"] = message
                st.rerun()
            else:
                st.error(message)

        conn = get_db_connection()
        try:
            history = conn.execute(
                """
                SELECT
                    counselor_username AS recorded_by,
                    COALESCE(NULLIF(TRIM(decision_category), ''), NULLIF(TRIM(action_taken), ''), 'Not recorded') AS decision_category,
                    COALESCE(NULLIF(TRIM(staff_instruction), ''), '—') AS staff_instruction,
                    outcome,
                    CASE WHEN is_final_decision = 1 THEN 'Final' ELSE 'Note' END AS decision_type,
                    staff_status,
                    COALESCE(NULLIF(TRIM(staff_action_by), ''), '—') AS staff_action_by,
                    note,
                    created_at
                FROM counselor_followups
                WHERE student_code = ?
                ORDER BY id DESC
                LIMIT 20
                """,
                (selected_student,),
            ).fetchall()
        except sqlite3.Error:
            st.error("Unable to load follow-up history.")
            history = []
        finally:
            conn.close()

        st.subheader("Recent follow-up history")
        if not history:
            st.info("No follow-up records have been logged for this student.")
        else:
            st.dataframe(
                pd.DataFrame([dict(row) for row in history]),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "recorded_by": st.column_config.TextColumn("Recorded by"),
                    "decision_category": st.column_config.TextColumn("Decision"),
                    "staff_instruction": st.column_config.TextColumn(
                        "Shared instruction",
                        width="large",
                    ),
                    "outcome": st.column_config.TextColumn("Outcome"),
                    "decision_type": st.column_config.TextColumn("Type"),
                    "staff_status": st.column_config.TextColumn("Staff status"),
                    "staff_action_by": st.column_config.TextColumn("Staff completed by"),
                    "note": st.column_config.TextColumn("Private note", width="large"),
                    "created_at": st.column_config.TextColumn("Logged at"),
                },
            )


# =====================================================
# 19. FOOTER
# =====================================================


st.markdown("---")

render_html("""
<div class="footer-note">
    Student Intelligence Platform, enterprise compliance console.
</div>
""")