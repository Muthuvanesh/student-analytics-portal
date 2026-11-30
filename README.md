# 🎓 Student Analytics Portal

A comprehensive, data-driven web application designed to monitor student performance, track attendance and engagement metrics, and identify at-risk students early through an automated risk assessment engine.

---

## 📋 Overview

The **Student Analytics Portal** provides administrators and educators with actionable insights into student academic progress. By combining assessment scores, attendance records, and classroom engagement data, the platform calculates individual student risk profiles and visualizes key academic trends through an interactive dashboard.

---

## ✨ Key Features

* **Interactive Dashboard (`app.py`):** Built with Streamlit to deliver real-time analytics, visual charts, and filterable student performance views.
* **Automated Risk Engine (`app/risk_engine.py`):** Evaluates student metrics across attendance, assessments, and engagement to flag at-risk students for timely intervention.
* **Core Backend & Data Models (`app/main.py`, `app/models.py`):** Structured business logic and database schema definitions for handling student records cleanly.
* **Persistent SQLite Storage (`data/academy.db`):** Lightweight relational database storing student identities, metrics, and administrative credentials.
* **CSV Data Ingestion (`data/*.csv`):** Supports batch importing and testing via structured sample datasets for assessments, attendance, engagement, and student identities.
* **Admin & Security Utilities (`setup_admins.py`, `make_secrets.py`, `view_db.py`):** Command-line helper scripts to initialize administrator accounts, generate Streamlit secrets, and inspect database tables.

---

## 📁 Project Structure

```text
student-analytics-portal-main/
├── .streamlit/
│   └── config.toml               # Streamlit UI theme and server configuration
├── app/
│   ├── __init__.py               # Package initializer
│   ├── main.py                   # Core application logic and data processing
│   ├── models.py                 # Database and domain data models
│   └── risk_engine.py            # Student risk scoring and classification engine
├── assets/
│   └── library-background.jpg    # UI background asset
├── data/
│   ├── academy.db                # SQLite database
│   ├── sample_assessment.csv     # Sample student exam/assignment scores
│   ├── sample_attendance.csv     # Sample attendance logs
│   ├── sample_engagement.csv     # Sample participation/engagement metrics
│   └── students_identity.csv     # Sample student roster and demographic info
├── app.py                        # Main Streamlit frontend application
├── index.html                    # Custom HTML template / landing page component
├── make_secrets.py               # Utility script to generate .streamlit/secrets.toml
├── requirements.txt              # Python dependencies
├── setup_admins.py               # Script to configure admin user accounts
├── view_db.py                    # CLI utility to inspect academy.db contents
└── .gitignore                    # Git ignore rules
```

---

## 🚀 Getting Started

### 1. Prerequisites
* **Python 3.9+** installed on your system.
* `pip` package manager.

### 2. Installation
Clone or extract the project folder, navigate into the root directory, and install the required dependencies:

```bash
cd student-analytics-portal-main
pip install -r requirements.txt
```

### 3. Initial Configuration
Run the setup utilities to prepare your local secrets and administrator accounts:

```bash
# Generate Streamlit secrets configuration
python make_secrets.py

# Initialize administrator credentials in the database
python setup_admins.py
```

### 4. Running the Application
Launch the Streamlit dashboard locally:

```bash
streamlit run app.py
```

Once running, open your browser and navigate to `http://localhost:8501`.

---

## 🛠️ Utility Scripts

| Script | Purpose |
| :--- | :--- |
| `python setup_admins.py` | Creates or resets default administrator login credentials in `academy.db`. |
| `python make_secrets.py` | Generates required secret keys/credentials for Streamlit authentication. |
| `python view_db.py` | Prints a quick summary of tables and records stored in `data/academy.db`. |

---

## 📊 Sample Data Format

The `data/` directory includes sample CSV files ready for testing or bulk uploads:
* **`students_identity.csv`**: Student IDs, names, cohorts, and enrollment details.
* **`sample_assessment.csv`**: Quiz, midterm, and assignment grades.
* **`sample_attendance.csv`**: Daily/weekly attendance percentages and absence counts.
* **`sample_engagement.csv`**: LMS activity, participation scores, and submission timeliness.

---

## 🔒 Security & Git Hygiene

* Ensure `.streamlit/secrets.toml`, local database backups, and temporary tunnel binaries (such as `cloudflared.exe`) are listed in `.gitignore` before pushing changes to version control.