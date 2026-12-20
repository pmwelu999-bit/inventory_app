# DukaManager

A Streamlit business tracker for product inventory, sales, customer balances,
expenses, and date-range reports. Amounts are shown in Kenyan shillings (KES).

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app stores records in TinyDB JSON files. Keep a backup of these files when
moving or deploying the app.
