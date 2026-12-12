# DFIE deployment and release checklist

## Before deployment

- [ ] Set `DFIE_SECRET_KEY` to a unique secret in the hosting dashboard.
- [ ] Set `DFIE_HTTPS_ONLY=true` when HTTPS is enabled.
- [ ] Set `DFIE_DATABASE_PATH` to a persistent disk path. SQLite data on an ephemeral filesystem can be lost on redeploy/restart.
- [ ] Keep `DFIE_ENABLE_DEMO_LOGIN=false` in production.
- [ ] Do not commit `.env`, database files, passwords, or API keys.

## Render Blueprint

This repository includes `render.yaml`. It provisions a Starter web service and a 1 GB persistent disk mounted at `/var/data`. Review the plan and disk costs in Render before applying the Blueprint. The health check is `/health`.

## Deploy manually

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT app:app`
- Health check path: `/health`
- Environment: `DFIE_SECRET_KEY` (unique random secret), `DFIE_HTTPS_ONLY=true`, `DFIE_DATABASE_PATH=/var/data/dfie.db`

## Smoke tests after deployment

1. Open `/health` and confirm JSON reports `status: ok`.
2. Register a new account and log in.
3. Analyze a built-in `.example` sample URL and a short pasted-text sample.
4. Open dashboard, history, network, detection, evidence, and reports.
5. Export a PDF report.
6. Restart/redeploy once and confirm prior investigations remain (persistent disk check).
7. Verify invalid/private URL targets are rejected.

## Known limitations to disclose in a demo

- TF-IDF/cosine similarity is lexical similarity, not a fact-checking model and not proof that a claim is false.
- Timing and cross-source patterns are investigative signals, not proof of coordination or intent.
- Public web scraping can fail due to site restrictions, paywalls, robots policies, dynamic rendering, or network conditions. Do not bypass access controls.
- Demo fixture domains ending in `.example` are synthetic test data, not real sources.
