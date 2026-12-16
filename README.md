# Student Intelligence Portal

![Illustration of an open book, graduation cap, and rising student analytics chart](assets/academic-insights.svg)

A privacy-aware academic support portal and REST API for monitoring weekly student risk across cohorts, coordinating Counselor interventions, gating PII behind audited identity lookups, and sending automated High-risk alerts.

---

## Key Features

- **Privacy-by-Design PII Boundary:** Analytics, risk watchlists, referrals, and alerts operate on anonymized `student_code`s. Student names, emails, and enrollment dates remain isolated in `students_identity` and are revealed only through **Identity Lookup**.
- **Risk Analytics Dashboard:** Cohort and all-batch summaries, risk band distribution bar, filterable student table, CSV export, and a *"Needs attention first"* watchlist.
- **End-to-End Support Coordination Workflow:**
  1. **Admin (Staff)** flags and refers at-risk students to a Counselor from **Risk Analytics**.
  2. **Counselor** reviews pending referrals and the High-risk queue (with factor breakdowns), performs an audited **Identity Lookup** if needed, records confidential counseling notes, and issues a **Final Decision** with shared instructions for Staff.
  3. **Admin (Staff)** views the Counselor's shared decision in the **Staff Action Queue** (without seeing private counseling notes) and marks the administrative action as completed.
- **Automated High-Risk Alerts:** Evaluates metric-based risk transitions and sends PII-free **Email** (SMTP) and **Slack** (Webhook) notifications when a student enters the `High` risk band, suppressing duplicate alerts until they leave and re-enter `High`.
- **Compliance Audit Trail:** Records every PII lookup (`identity_audit_log`) with user, student code, reason code, and IST timestamp, alongside shared Counselor/Moderator support decisions (`counselor_followups`), with CSV export.
- **Role-Based Access & Account Approvals:** PBKDF2-SHA256 authentication (`600,000` iterations), email password reset, and Moderator approval/block controls for `Admin` and `Counselor` accounts.
- **FastAPI Data API + Static Console:** REST endpoints for batch CSV ingestion, metric-based risk scoring, alert evaluation, and audited identity lookups, plus a lightweight HTML/JS client (`index.html`).

---

## Role Permissions

| Role | Risk Analytics & Staff Queue | Counselor Follow-up | Identity Lookup | Compliance Audit | User Approvals |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Admin** | Yes | — | Yes | Full (PII logs + decisions) | — |
| **Counselor** | — | Yes (with risk queue) | Yes | Shared decisions only | — |
| **Moderator** | Yes | Yes | Yes | Full (PII logs + decisions) | Yes |

> New users can request **Admin** or **Counselor** access from the registration page; a **Moderator** must approve the request before sign-in.

---

## Risk Scoring Model

Weekly metric-based risk (`app/risk_engine.py`) evaluates the latest complete week present across attendance, assessment, and engagement records:

$$\text{Risk Score} = 0.4 \times \text{Attendance Risk} + 0.4 \times \text{Academic Risk} + 0.2 \times \text{Engagement Risk}$$

- **Attendance Risk (40%):** `(1 - sessions_attended / sessions_held) × 100`
- **Academic Risk (40%):** `100 - (assignment_score + quiz_score) / 2`
- **Engagement Risk (20%):** Average of forum-post deficit (`MAX_FORUM_POSTS = 5`) and late-submission rate (`MAX_LATE_SUBMISSIONS = 2`)

| Score Range | Risk Band | Trend Status |
| --- | --- | --- |
| `0.0 – 45.0` | `Low` | `Stable` |
| `45.1 – 70.0` | `Medium` | `Watch` |
| `> 70.0` | `High` | `Declining` (`trend_warning = True`) |

> **Demo vs. Metric Scoring:** The **Risk Analytics** dashboard uses deterministic synthetic scores (`compute_batch_risk_scores`) for a balanced cohort distribution (`15` High, `20` Medium, remainder Low), while **Automated Alerts**, the **Counselor High-Risk Queue**, and the **FastAPI** endpoints use underlying weekly metrics (`calculate_risk_score` / `compute_metric_batch_risks`). Treat all risk indicators as decision support rather than a substitute for human review.

---

## Project Structure

| Path | Purpose |
| --- | --- |
| `app.py` | Main Streamlit portal (auth, RBAC, analytics, lookup, audit, follow-up, approvals) |
| `app/risk_engine.py` | SQLite schema setup, metric-based risk formula, and synthetic cohort scorer |
| `app/notifications.py` | Referral/decision workflow helpers, alert state tracking, Email & Slack delivery |
| `app/main.py` | FastAPI application and REST endpoints |
| `app/models.py` | FastAPI SQLite connection and schema initializer |
| `index.html` | Standalone HTML/JS demo console for the FastAPI endpoints |
| `data/` | Sample CSV datasets (`students_identity.csv`, `sample_attendance.csv`, `sample_assessment.csv`, `sample_engagement.csv`) |
| `assets/` | Portal background and documentation SVG illustration |
| `tests/test_risk_engine.py` | Unit tests for metric & synthetic risk scoring |
| `tests/test_notifications.py` | Unit tests for alert transitions, follow-up migrations, and referral/decision workflow |
| `setup_admins.py`, `make_secrets.py`, `view_db.py` | Local admin/secrets setup and database inspection utilities |

---

## Setup & Running Locally

### Prerequisites
- Python 3.9 or newer (tested on Python 3.13)

### 1. Install Dependencies
```powershell
python -m pip install -r requirements.txt streamlit
```

### 2. Start the Streamlit Portal
```powershell
python -m streamlit run app.py
```
Open the URL printed in the terminal (default: `http://localhost:8501`).

- By default, the portal uses `academy.db` in the project root (override with `ACADEMY_DB_PATH`).
- To seed a default admin account locally, see `setup_admins.py` or `make_secrets.py`.

### 3. Run the Optional FastAPI Server
In a separate terminal:
```powershell
python -m uvicorn app.main:app --reload
```
The API listens at `http://127.0.0.1:8000` (interactive docs at `http://127.0.0.1:8000/docs`).

Set `RISK_API_KEY` in `.env` or your environment before calling protected endpoints (passed via the `x-api-key` header).

---

## API Endpoints

| Method | Endpoint | Description | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Service health check | Public |
| `POST` | `/api/upload/batch?file_type=...` | Load `identity`, `attendance`, `assessment`, or `engagement` CSV from `data/` | `x-api-key` |
| `GET` | `/api/risk/batch/{batch_id}` | Compute metric-based risk rankings for a batch | `x-api-key` |
| `POST` | `/api/risk/alerts/batch/{batch_id}/evaluate` | Evaluate metric High-risk transitions and dispatch pending Email/Slack alerts | `x-api-key` |
| `GET` | `/api/students/{student_code}/identity?reason_code=...` | Reveal student identity and record an audit log entry | `x-api-key` |

---

## Configuration (`.env`)

Configure optional SMTP (for password resets and High-risk email alerts), Slack notifications, and the API key in `.env` (or deployment secrets):

```env
RISK_API_KEY=replace-with-strong-api-key

# High-risk email alerts & password reset
RISK_ALERT_EMAIL_TO=counselor@example.edu,team@example.edu
SMTP_HOST=smtp.example.edu
SMTP_PORT=587
SMTP_USER=alerts@example.edu
SMTP_PASSWORD=replace-with-secret
SMTP_FROM=alerts@example.edu
SMTP_FROM_NAME=Student Support Alerts

# High-risk Slack alerts
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

> Email alerts require `RISK_ALERT_EMAIL_TO`, `SMTP_HOST`, and either `SMTP_FROM` or `SMTP_USER`. Slack alerts require `SLACK_WEBHOOK_URL`.

---

## CSV Formats

`student_code` must be unique and consistent across all files:

| Dataset | File | Required Columns |
| --- | --- | --- |
| Student identities | `data/students_identity.csv` | `student_code`, `full_name`, `batch_id`, `enrolled_on` |
| Attendance | `data/sample_attendance.csv` | `student_code`, `week_no`, `sessions_attended`, `sessions_held` |
| Assessments | `data/sample_assessment.csv` | `student_code`, `week_no`, `assignment_score`, `quiz_score` |
| Engagement | `data/sample_engagement.csv` | `student_code`, `week_no`, `forum_posts`, `late_submissions` |

---

## Running Tests

```powershell
python -m pytest -v
```

---

## Data & Security Notes

- Sample datasets and demo accounts are for demonstration and educational use only.
- Never commit `.env`, `.streamlit/secrets.toml`, real student PII, or local SQLite database files (`*.db`) to a public repository.
- Replace the development fallback API key, restrict CORS origins, and enable HTTPS before deploying outside a trusted local environment.
