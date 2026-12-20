# DukaManager

A Streamlit business tracker for product inventory, sales, customer balances,
expenses, and date-range reports. Amounts are shown in Kenyan shillings (KES).

## Secure deployment

The app requires Google OpenID Connect authentication and a Supabase PostgreSQL
database. It fails closed until the database, OIDC provider, and allowed email
list are configured. Local TinyDB records are not imported.

1. Create a Supabase project and copy its PostgreSQL connection string. For
   Streamlit Cloud, use the Supabase session pooler connection string and keep
   the password private.
2. Create a Google OAuth client. Add the deployed app callback URL
   (`https://<your-app>.streamlit.app/oauth2callback`) as an authorized
   redirect URI.
3. Deploy this repository on Streamlit Community Cloud with `app.py` as the
   app entry point.
4. In the Streamlit app settings, add the values shown in
   [`secrets.toml.example`](./secrets.toml.example).
   Set `redirect_uri` to the deployed app callback URL, use a unique random
   `cookie_secret`, and list only the Google email addresses allowed to access
   business records.
5. Restart the app. Database tables are created automatically on first startup.

Never commit `secrets.toml`, database connection strings, OAuth credentials, or
business data. The local TinyDB JSON files are ignored by Git and are not
automatically migrated to Supabase.

## Run locally

Use the same secrets format in `.streamlit/secrets.toml` and set
`redirect_uri` to `http://localhost:8501/oauth2callback`. Then run:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
