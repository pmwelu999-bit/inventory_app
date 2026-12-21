# DukaManager

A Streamlit business tracker for product inventory, sales, customer balances,
expenses, and date-range reports. Amounts are shown in Kenyan shillings (KES).

## Secure multi-account deployment

The app uses Supabase Auth email/password accounts and a Supabase PostgreSQL
database. Anyone can register; each account's inventory, sales, customers, and
expenses are isolated by PostgreSQL row-level security (RLS). The app fails
closed until its database and Supabase Auth settings are configured.

1. Create a Supabase project. For Streamlit Cloud, use the PostgreSQL session
   pooler connection string and keep its database password private.
2. In Supabase **Authentication → Providers**, enable email/password sign-up.
   Keep email confirmation enabled and configure a custom SMTP provider for
   reliable delivery at your expected signup volume.
3. In Supabase **Authentication → URL Configuration**, set the Site URL to
   `https://<your-app>.streamlit.app` and allow that URL as a redirect.
4. In Supabase **Project Settings → API**, copy the project URL and the
   publishable key (or legacy anon key). These are used by Supabase Auth; the
   database password remains server-side in Streamlit secrets.
5. Deploy this repository on Streamlit Community Cloud with `app.py` as the
   entry point. In **App settings → Secrets**, add the values shown in
   [`secrets.toml.example`](./secrets.toml.example):
   `SUPABASE_DB_URL`, `SUPABASE_URL`, and either
   `SUPABASE_PUBLISHABLE_KEY` or `SUPABASE_ANON_KEY`.
6. Save the secrets and restart the app. The database schema, grants, and
   account-isolation policies are initialized on first authenticated startup.

The schema supports more than 1,000 registered accounts without a hard-coded
email allow-list. Supabase plan limits, email delivery limits, and database
compute still apply, especially to simultaneous traffic.

Never commit `secrets.toml`, database connection strings, API keys, or business
data. Local TinyDB JSON files are ignored by Git and are not imported. If an
existing database contains records without an owner, the app stops and requires
an explicit ownership migration rather than exposing or assigning those rows.

## Run locally

Use the same secrets format in `.streamlit/secrets.toml`, configure the local
app URL in Supabase Auth, then run:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
