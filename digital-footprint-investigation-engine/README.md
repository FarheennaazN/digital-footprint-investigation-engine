# Digital Footprint Investigation Engine (DFIE)

An AI-powered Open-Source Intelligence (OSINT) and misinformation pattern analysis web application built with **Python Flask**, **SQLite**, **Bootstrap 5**, **Chart.js**, **D3.js**, and **scikit-learn**.

> **Epistemic & Ethical Principles**
> - Analyzes **only publicly accessible** web pages and user-submitted public excerpts (never bypasses logins, paywalls, or access controls; includes SSRF IP filtering).
> - Clearly distinguishes **Verified Facts** (observed public metadata & official records), **Allegations** (extracted claims), and **AI-Generated Assessments** (linguistic, similarity, and timing signals).
> - **Never** automatically labels an account or person as malicious, and **never** presents AI risk scores as proof of misinformation.

---

## Features & Pages

1. **Home Page (`/`)** — Platform overview, live corpus snapshot, and responsible investigation safeguards.
2. **Login & Registration Page (`/auth`)** — Analyst authentication (Werkzeug PBKDF2 password hashing) with analyst registration and PBKDF2 password hashing (demo login is disabled by default).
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
On first run, SQLite automatically initializes `database/dfie.db` and populates sample investigations. Create your own analyst account from **Login / Register**. For a local-only demo login, set `DFIE_ENABLE_DEMO_LOGIN=true` and `DFIE_DEMO_PASSWORD` before the first database initialization.

### 5. Open in Your Browser
Visit:
- **http://127.0.0.1:5000**

---

## Optional VS Code Run Configuration
To run via VS Code's Run & Debug panel (`F5`):
1. Select the Python interpreter inside `.venv` (`Ctrl+Shift+P` -> **Python: Select Interpreter**).
2. Choose **Flask** or **Python File** targeting `app.py`.


## DFIE 2.0 hardening and improvements

- Claim extraction now ranks assertion-like sentences and does not fall back to arbitrary page text when no claim is detected.
- Amplification scoring no longer treats outbound links by themselves as evidence of coordination. The signal is intentionally conservative and is explained in the report.
- HTML extraction prefers semantic `article` / `main` content and removes navigation, footer, sidebar, and form elements before analyzing text.
- Redirects are followed manually with a fresh public-host validation at each hop (maximum four redirects), helping prevent redirect-based SSRF.
- URL validation rejects embedded credentials and malformed ports.
- Authentication no longer exposes a known default demo password on public deployments. Create an analyst account through the registration page.
- Session cookies use HttpOnly and SameSite=Lax; enable HTTPS-only cookies in production.
- Added `/health`, `/robots.txt`, and a core regression test suite.

## Deploying to Render

Use a Python web service with:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn app:app`

Set these environment variables in the service dashboard:

- `DFIE_SECRET_KEY`: a long, random secret (required for stable sessions across workers/restarts).
- `DFIE_HTTPS_ONLY`: `true` (the production service is served over HTTPS).
- `PORT`: provided automatically by Render; Gunicorn binds to it in Render's environment.

The included SQLite database is intentionally not shipped in the revised source archive. A fresh database is initialized on first start and sample investigations are seeded automatically. For persistent production data, attach a persistent disk and configure the database path appropriately; SQLite on an ephemeral filesystem can be reset during redeploys.

For a local-only demo login, opt in before the first database initialization with `DFIE_ENABLE_DEMO_LOGIN=true` and set `DFIE_DEMO_PASSWORD` to a unique password. Do not enable the demo login on a public deployment.

## Run tests

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

The analysis output is a triage aid, not an automated fact-check. Similarity, urgency, missing attribution, and timing indicators require human review and do not establish falsity, coordination, or malicious intent.

## Netlify frontend deployment

A Netlify-ready responsive frontend is included in `netlify-site/`. Follow `NETLIFY_DEPLOYMENT.md`: deploy the Flask backend using `render.yaml`, replace the backend hostname in `netlify.toml`, then import the repository into Netlify. Netlify serves the frontend; the Flask API, NLP processing, scraper, SQLite persistence, and PDF generation run on the Python backend. After deploying the backend, run `python scripts/configure_netlify_backend.py <backend-hostname>` to update the Netlify proxy targets before redeploying the frontend.
