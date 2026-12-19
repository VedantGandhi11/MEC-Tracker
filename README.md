# MEC Engineering Works Tracker — Streamlit

This application is a Streamlit dashboard connected to the existing Supabase PostgreSQL tables generated from the MEC tracker workbook.

## Included
- Phone/password login against `app_users` (bcrypt hash verification)
- Portfolio dashboard and per-project cost rollups
- Projects register: view/create
- Data entry forms for material, consumables, labour, subcontracting, other expenses, and daily log
- Generic record manager for updates/deletions
- Daily progress filtering and chart

## Setup locally
1. Python 3.10+ recommended.
2. `pip install -r requirements.txt`
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
4. Fill `SUPABASE_URL` and `SUPABASE_SECRET_KEY`.
5. `streamlit run app.py`

## Deploy on Streamlit Community Cloud
- Push this folder to a **private GitHub repository**.
- On Streamlit Community Cloud select repo and `app.py`.
- In app settings → Secrets, paste:
  ```
  SUPABASE_URL = "https://YOUR_PROJECT_ID.supabase.co"
  SUPABASE_SECRET_KEY = "YOUR_SUPABASE_SECRET_KEY"
  ```
- Do not commit secrets.toml or publish secret key.

## Security warning — read before use
This app uses the Supabase **secret key** from server-side Streamlit secrets to access tables with RLS enabled. Secret key bypasses RLS; the application relies on the app login and server-side checks. This is appropriate only for a trusted/private app with a small known user group. It is not a hardened multi-tenant system. Restrict who can access the deployed app, do not expose the key in code/repo/client UI, and rotate it if exposed. For stronger production security, migrate users to Supabase Auth and policies based on authenticated user identities/roles. Consider authorization checks for admin-only actions and backups before destructive changes.

## Schema compatibility
Expected tables: `projects`, `material_summary`, `consumable_summary`, `labour_cost_summary`, `subcontracting`, `other_expenses`, `daily_log`, `app_users`.
The app uses the columns as defined in the supplied SQL schema. `amount` values may be calculated by app forms for qty × rate where appropriate.
