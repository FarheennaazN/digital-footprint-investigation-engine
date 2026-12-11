# Digital Footprint Investigation Engine (DFIE)

An AI-powered Open-Source Intelligence (OSINT) and misinformation pattern analysis web application built with **Python Flask**, **SQLite**, **Bootstrap 5**, **Chart.js**, **D3.js**, and **scikit-learn**.

> **Epistemic & Ethical Principles**
> - Analyzes **only publicly accessible** web pages and user-submitted public excerpts (never bypasses logins, paywalls, or access controls; includes SSRF IP filtering).
> - Clearly distinguishes **Verified Facts** (observed public metadata & official records), **Allegations** (extracted claims), and **AI-Generated Assessments** (linguistic, similarity, and timing signals).
> - **Never** automatically labels an account or person as malicious, and **never** presents AI risk scores as proof of misinformation.

---

## Features & Pages

1. **Home Page (`/`)** — Platform overview, live corpus snapshot, and responsible investigation safeguards.
2. **Login & Registration Page (`/auth`)** — Analyst authentication (Werkzeug PBKDF2 password hashing) with a pre-seeded demo account (`analyst@dfie.local` / `AnalystDemo2026!`).
3. **Main Dashboard (`/dashboard`)** — KPI counters (websites, accounts, articles, claims), Chart.js risk distribution, activity trendline, evidence stance chart, and recent investigations.
4. **Digital Footprint Analysis (`/analyze`)** — Analyze public HTTP(S) URLs or pasted public text; extracts metadata, keywords (TF-IDF), claims, outbound domains, social handles, and explainable risk indicators.
5. **Network Relationship Graph (`/network`)** — Interactive D3.js force-directed graph mapping **Accounts** (cyan), **Websites** (purple), **Articles** (indigo), and **Claims** (amber) with clickable node inspection.
6. **Misinformation Detection (`/detection`)** — Pairwise TF-IDF cosine similarity & temporal burst detection (<= 60 min clustering) across stored investigations plus a live custom multi-post comparison workbench.
7. **Evidence Details (`/evidence`)** — Searchable & filterable evidence ledger displaying source URLs, extracted claims, publication dates, Supporting vs. Contradicting vs. Contextual stance, and new evidence attachment.
8. **Investigation History (`/history`)** — Unified search across accounts, websites, articles, claims, and cases with date range, source type, and risk level filters.
9. **Download Report (`/reports`)** — Complete structured investigation report preview and **ReportLab PDF export** (`/api/reports/<id>/pdf`).

---

## Project Structure

```text
digital-footprint-investigation-engine/
├── app.py                  # Flask app factory, 9 page routes & REST APIs
├── config.py               # App configuration & SQLite path
├── requirements.txt        # Python package dependencies
├── README.md               # Setup & VS Code run instructions
├── backend/
│   ├── __init__.py
│   ├── database.py         # SQLite schema & query functions
│   ├── seed_data.py        # Pre-populated sample OSINT cases & demo user
│   ├── scraper.py          # SSRF-guarded public URL metadata/text extractor
│   ├── nlp_engine.py       # scikit-learn TF-IDF similarity, claims & risk scoring
│   └── pdf_generator.py    # ReportLab PDF dossier generator
├── static/
│   ├── css/style.css       # Dark blue / black / purple cybersecurity UI theme
│   └── js/                 # main.js, dashboard.js, analyze.js, network.js, etc.
└── templates/              # base.html + all 9 HTML pages
```

---

## Step-by-Step Installation & Running Locally in VS Code

### 1. Open Project in VS Code
1. Launch **Visual Studio Code**.
2. Click **File -> Open Folder...** and select the `digital-footprint-investigation-engine` folder.
3. Open the integrated terminal in VS Code (`Ctrl + ~` or **Terminal -> New Terminal**).

### 2. Create and Activate a Python Virtual Environment
**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Start the Flask Application
```bash
python app.py
```
On first run, SQLite automatically initializes `database/dfie.db` and populates 4 sample investigations plus the demo analyst user (`analyst@dfie.local` / `AnalystDemo2026!`).

### 5. Open in Your Browser
Visit:
- **http://127.0.0.1:5000**

---

## Optional VS Code Run Configuration
To run via VS Code's Run & Debug panel (`F5`):
1. Select the Python interpreter inside `.venv` (`Ctrl+Shift+P` -> **Python: Select Interpreter**).
2. Choose **Flask** or **Python File** targeting `app.py`.
