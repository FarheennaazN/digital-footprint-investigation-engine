# DFIE — Netlify frontend + Flask API deployment

This repository contains a static Netlify frontend and a separate Python Flask API. **Netlify does not run this Flask application.** The API must be deployed as a Python web service (the included `render.yaml` is configured for Render), then Netlify proxies `/api/*` and `/health` to that service.

## A. Deploy the backend first

1. Push the complete project folder to a GitHub repository.
2. In Render, create a Blueprint using that repository and apply `render.yaml`.
3. Wait for the service health check to pass.
4. Open `https://digital-footprint-investigation-engine.onrender.com/health`. It must return JSON containing `"status":"ok"`.
5. In Render, confirm the generated `DFIE_SECRET_KEY`, `DFIE_HTTPS_ONLY=true`, and persistent disk at `/var/data` are configured. Keep the secret private.
6. Copy the backend hostname only, for example `dfie-api.onrender.com`.

## B. Connect Netlify to the backend

From the project root, run:

```bash
python scripts/configure_netlify_backend.py dfie-api.onrender.com
```

Replace the example hostname with your actual Render hostname. This updates both proxy targets in `netlify.toml`. Do not include `https://` or a path.

Then:

1. Commit and push the updated `netlify.toml` to GitHub.
2. In Netlify, import the same repository.
3. Set the publish directory to `netlify-site`. No build command is required.
4. Deploy, then open `https://YOUR-SITE.netlify.app/health`.
5. Confirm the response is JSON with `"status":"ok"` before testing the dashboard.

## C. End-to-end acceptance checklist

- [ ] `/health` through Netlify returns backend health JSON.
- [ ] Dashboard loads live counters and case history.
- [ ] Register a new analyst account and sign in.
- [ ] Analyze one public HTTP(S) page.
- [ ] Analyze pasted public text.
- [ ] Open the case detail and inspect extracted claims/evidence.
- [ ] Load the relationship graph.
- [ ] Compare at least two public text excerpts in Pattern Detection.
- [ ] Add and search evidence in the evidence ledger.
- [ ] Download and open a PDF report.
- [ ] Redeploy/restart the backend and confirm cases persist on the Render disk.
- [ ] Test the site on mobile and desktop.

## Important operational notes

- Netlify hosts only the static UI. Flask, scraping, NLP, SQLite, authentication, and PDF generation execute on the backend service.
- The included `*.example` records are synthetic demonstration data, not real sources or real-world findings.
- The app is designed for publicly accessible pages and analyst-submitted public excerpts. Do not submit private, login-protected, or paywalled material.
- Similarity, timing, language, and risk scores are investigative triage signals. They do not prove a claim is false or that accounts coordinated intentionally.
- Review your hosting plan and persistent-disk costs before provisioning. SQLite persistence requires the configured mounted disk.
- Do not publish secrets, database files, private investigation data, or real analyst credentials in the repository.

## Local test and run

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python app.py
```

Open `http://127.0.0.1:5000` for the Flask-rendered local app. The Netlify static frontend is separately served from `netlify-site/` and expects the proxy configuration above.
