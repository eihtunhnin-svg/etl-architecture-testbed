# Deploying the testbed (Streamlit Cloud + Supabase)

Goal: a public URL where anyone can open the testbed in a browser, pick a preset,
click Run, and watch the pipeline execute — without installing anything.

- **Supabase** hosts the PostgreSQL database (free tier).
- **Streamlit Community Cloud** hosts the UI (`src/etl_lab/ui/controller.py`, free).
- No code changes: the app reads the connection from a single `DATABASE_URL` secret.

---

## 1. Supabase: create the database

1. Sign up at https://supabase.com and create a **New project**.
   - Choose a region close to you. **Set a database password and save it** — you
     need it in step 3.
2. Wait for the project to finish provisioning (1–2 minutes).
3. Open **SQL Editor** → New query → paste the entire contents of
   `supabase_setup.sql` → **Run**. This creates the four schemas (`psa`, `dwh`,
   `dm`, `etl`), all tables, the helper and pipeline functions, and the views.
   You should see "Success".
4. Get the connection string: **Project Settings → Database → Connection string**.
   - Use the **Session pooler** option (port **5432**), **not** the Transaction
     pooler (6543) — the pipeline uses temporary tables, which need a session.
   - It looks like:
     `postgresql://postgres.<ref>:[YOUR-PASSWORD]@aws-0-<region>.pooler.supabase.com:5432/postgres`
   - Replace `[YOUR-PASSWORD]` with the password from step 1, and append
     `?sslmode=require` at the end.

Final string (this is what you paste in step 3 of Streamlit):
```
postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
```

---

## 2. Push the deploy files to GitHub

The repo needs `requirements.txt` (and this guide) on `main`. Either let Claude
run the push, or run:
```
git add requirements.txt supabase_setup.sql DEPLOY.md
git commit -m "Add deployment config for Streamlit Cloud + Supabase"
git push
```

---

## 3. Streamlit Community Cloud: deploy the app

1. Go to https://share.streamlit.io and sign in with **GitHub**.
2. **Create app** → **Deploy a public app from GitHub**:
   - Repository: `eihtunhnin-svg/etl-architecture-testbed`
   - Branch: `main`
   - Main file path: `src/etl_lab/ui/controller.py`
3. Open **Advanced settings → Secrets** and add the connection string in TOML form:
   ```
   DATABASE_URL = "postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require"
   ```
   (Streamlit exposes secrets as environment variables, which is how the app picks
   up `DATABASE_URL`.)
4. Click **Deploy**. First build takes a few minutes.

---

## 4. Test it

Open the app URL, pick a preset (e.g. **P10**), click **Run**, and confirm the
pipeline runs and the results render. Note: free tiers sleep when idle, so the
first open after a while can take 30–60 seconds.

---

## 5. Cite it in the thesis

Add the URL to **Appendix B (Source Code Availability)**, framed as a convenience
with the repository as the canonical source, e.g.:

> A hosted version of the testbed is available at <URL>. The canonical source is
> the repository above; the hosted instance runs the same code (seed 42).

---

## Troubleshooting

- **App can't connect / SSL error:** confirm `?sslmode=require` is on the URL and
  you used the Session pooler (5432), not Transaction (6543).
- **`DATABASE_URL` not picked up:** as a fallback, add these two lines at the very
  top of `src/etl_lab/ui/controller.py` (after the imports):
  `import os; os.environ.setdefault("DATABASE_URL", st.secrets["DATABASE_URL"])`.
- **Slow first load:** expected on the free tier (cold start). Subsequent loads are
  fast.
- **Keep it reproducible:** deploy the same commit/tag as the thesis so the numbers
  match (seed 42).
