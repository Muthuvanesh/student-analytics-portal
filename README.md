# Student Intelligence Portal

![Illustration of an open book, graduation cap, and rising student analytics chart](assets/academic-insights.svg)

An academic support portal for reviewing student risk indicators across batches, looking up student identities for approved purposes, and auditing identity access.

## Features

- **Risk analytics:** View cohort and all-batch summaries, risk bands, student scores, and trends.
- **Student support view:** Filter and review students who may need follow-up.
- **Identity lookup:** Reveal a student's identity for a selected reason; lookups are recorded in the audit log.
- **Moderator controls:** Review administrator access requests and approve, reject, block, or unblock accounts.
- **Data API:** FastAPI endpoints support batch CSV uploads, risk queries, and audited identity lookups.
- **SQLite storage:** Keeps student identity, weekly metrics, account, and audit records in a local database.

The dashboard uses stable synthetic risk scores for its demo roster. The API also exposes metric-based risk calculations. Treat risk indicators as decision support, not as a substitute for human review.

## Project layout

| Path | Purpose |
| --- | --- |
| `app.py` | Streamlit portal and dashboard |
| `app/risk_engine.py` | Database setup and risk scoring |
| `app/main.py` | FastAPI application and data endpoints |
| `app/models.py` | API database models and connection |
| `data/` | Sample CSV datasets |
| `assets/` | Portal and documentation images |
| `tests/test_risk_engine.py` | Risk engine tests |

The Streamlit app uses `academy.db` in the project root by default. It can be directed to another database with `ACADEMY_DB_PATH`.

## Run locally

Use Python 3.9 or newer. From the project root, install the declared dependencies and Streamlit:

```powershell
python -m pip install -r requirements.txt streamlit
```

Start the portal:

```powershell
python -m streamlit run app.py
```

Open the local URL printed by Streamlit (usually `http://localhost:8501`).

To run the optional API in a separate terminal:

```powershell
python -m uvicorn app.main:app --reload
```

The API listens at `http://127.0.0.1:8000` by default. Configure `RISK_API_KEY` in the environment before using API endpoints; do not use the development fallback key in a deployed environment.

## CSV formats

Student codes must be unique and consistent across the identity and weekly metric files.

| Dataset | Required columns |
| --- | --- |
| Student identities | `student_code`, `full_name`, `batch_id`, `enrolled_on` |
| Attendance | `student_code`, `week_no`, `sessions_attended`, `sessions_held` |
| Assessments | `student_code`, `week_no`, `assignment_score`, `quiz_score` |
| Engagement | `student_code`, `week_no`, `forum_posts`, `late_submissions` |

The API's batch-upload endpoint reads the matching CSV from `data/` and requires an API key in the `x-api-key` header.

## Data and security

- Sample data is for demonstration. Use only student data you are authorized to process.
- Do not commit real student personal information, `.env` files, secrets, or local database files to a public repository.
- Set a unique API key and configure authentication and HTTPS before exposing the API or portal beyond a trusted local environment.