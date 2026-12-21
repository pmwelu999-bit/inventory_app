import logging
from datetime import date, datetime, timedelta
import time

import pandas as pd
import psycopg
import streamlit as st

from db import (
    DATABASE,
    LegacyDataMigrationError,
    ensure_schema,
    get_database_url,
)
from db_customar import Customar_data
from expens import EXPENSE_DB
from sells_db import SALES_DB
from supabase_auth import AuthSession, SupabaseAuth, SupabaseAuthError


LOGGER = logging.getLogger(__name__)

st.set_page_config(
    page_title="DukaManager | Business Tracker",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root { --ink: #172b4d; --muted: #62748a; --green: #0b806b; }
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1440px; }
    [data-testid="stSidebar"] { border-right: 1px solid #e8edf2; }
    [data-testid="stSidebar"] h1 { color: var(--ink); letter-spacing: -0.04em; }
    h1, h2, h3 { color: var(--ink); letter-spacing: -0.025em; }
    [data-testid="stMetric"] {
      background: #fff; border: 1px solid #e8edf2; border-radius: 14px;
      padding: 18px 20px; box-shadow: 0 2px 10px rgba(23,43,77,.035);
    }
    [data-testid="stMetricLabel"] { color: var(--muted); }
    [data-testid="stMetricValue"] { color: var(--ink); }
    .eyebrow { color: var(--green); font-size: .78rem; font-weight: 700;
      letter-spacing: .12em; text-transform: uppercase; }
    </style>
    """,
    unsafe_allow_html=True,
)


def read_secret(name: str):
    try:
        return st.secrets[name]
    except (FileNotFoundError, KeyError):
        return None


database_url = read_secret("SUPABASE_DB_URL")
supabase_url = read_secret("SUPABASE_URL")
supabase_auth_key = (
    read_secret("SUPABASE_ANON_KEY")
    or read_secret("SUPABASE_PUBLISHABLE_KEY")
)
configuration_missing = []
if not database_url:
    try:
        get_database_url()
    except RuntimeError:
        configuration_missing.append("SUPABASE_DB_URL")
if not supabase_url:
    configuration_missing.append("SUPABASE_URL")
if not supabase_auth_key:
    configuration_missing.append(
        "SUPABASE_ANON_KEY or SUPABASE_PUBLISHABLE_KEY"
    )

if configuration_missing:
    st.title("Secure setup required")
    st.error(
        "Configure these values in Streamlit Cloud → App settings → Secrets: "
        + ", ".join(configuration_missing)
    )
    st.caption(
        "The app is fail-closed: it will not open business records until "
        "the Supabase database and authentication settings are configured."
    )
    st.stop()

auth_client = SupabaseAuth(str(supabase_url), str(supabase_auth_key))
saved_session = st.session_state.get("supabase_auth_session")
auth_session = None
if saved_session is not None:
    try:
        auth_session = AuthSession.from_state(saved_session)
        if auth_session.expires_at <= time.time() + 60:
            auth_session = auth_client.refresh(auth_session.refresh_token)
            st.session_state["supabase_auth_session"] = auth_session.to_state()
    except ValueError:
        st.session_state.pop("supabase_auth_session", None)
    except SupabaseAuthError as error:
        st.error(f"Could not refresh your sign-in: {error}")
        if st.button("Return to sign in"):
            st.session_state.pop("supabase_auth_session", None)
            st.rerun()
        st.stop()

if auth_session is None:
    st.title("DukaManager")
    st.caption("Create an account to start a private business workspace.")
    sign_in_tab, sign_up_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab:
        with st.form("sign_in_form"):
            sign_in_email = st.text_input("Email", key="sign_in_email")
            sign_in_password = st.text_input(
                "Password", type="password", key="sign_in_password"
            )
            sign_in_submitted = st.form_submit_button("Sign in", type="primary")
        if sign_in_submitted:
            if not sign_in_email.strip() or not sign_in_password:
                st.error("Enter your email and password.")
            else:
                try:
                    auth_session = auth_client.sign_in(
                        sign_in_email, sign_in_password
                    )
                except SupabaseAuthError as error:
                    st.error(str(error))
                else:
                    st.session_state["supabase_auth_session"] = (
                        auth_session.to_state()
                    )
                    st.rerun()

    with sign_up_tab:
        with st.form("sign_up_form"):
            sign_up_email = st.text_input("Email", key="sign_up_email")
            sign_up_password = st.text_input(
                "Password", type="password", key="sign_up_password"
            )
            confirm_password = st.text_input(
                "Confirm password", type="password", key="confirm_password"
            )
            sign_up_submitted = st.form_submit_button(
                "Create account", type="primary"
            )
        if sign_up_submitted:
            if not sign_up_email.strip():
                st.error("Enter your email address.")
            elif len(sign_up_password) < 8:
                st.error("Use a password with at least 8 characters.")
            elif sign_up_password != confirm_password:
                st.error("The passwords do not match.")
            else:
                try:
                    auth_session = auth_client.sign_up(
                        sign_up_email, sign_up_password
                    )
                except SupabaseAuthError as error:
                    st.error(str(error))
                else:
                    if auth_session is None:
                        st.success(
                            "Account created. Check your email to confirm it, "
                            "then sign in."
                        )
                    else:
                        st.session_state["supabase_auth_session"] = (
                            auth_session.to_state()
                        )
                        st.rerun()
    st.stop()

user_id = auth_session.user_id
user_email = auth_session.email

try:
    ensure_schema()
except LegacyDataMigrationError:
    LOGGER.exception("Existing business data needs account ownership migration.")
    st.error(
        "The database has records without account ownership. They must be "
        "assigned to an account before secure multi-account access can start."
    )
    st.stop()
except psycopg.Error:
    LOGGER.exception("Could not initialize the Supabase database schema.")
    st.error("The business database is unavailable. Check its Streamlit secret.")
    st.stop()

inventory_db = DATABASE(user_id)
sales_db = SALES_DB(user_id)
customer_db = Customar_data(user_id)
expense_db = EXPENSE_DB(user_id)


def money(value: float) -> str:
    return f"KES {value:,.2f}"


def record_date(value: object) -> date | None:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def inventory_records() -> list[dict]:
    records = []
    for doc in inventory_db.extract_data():
        for name, info in doc.items():
            records.append({
                "Product": name,
                "Units": int(info["unit"]),
                "Buy Price": float(info["buy_price"]),
                "Sell Price": float(info["selling_price"]),
                "Date": str(info.get("date", "")),
            })
    return records


def customer_records() -> list[dict]:
    records = []
    for doc in customer_db.extract_data():
        for name, info in doc.items():
            records.append({
                "Customer": name,
                "Balance": float(info["amount"]),
                "Last Updated": str(info.get("date", "")),
            })
    return records


def sales_records() -> list[dict]:
    records = []
    for doc in sales_db.extract_data():
        records.append({
            "ID": doc.doc_id,
            "Product": doc["item_name"],
            "Units": int(doc["unit_sold"]),
            "Revenue": float(doc["total_revenue"]),
            "Gross Profit": float(doc["profit"]),
            "Customer": doc.get("customer", "Walk-in"),
            "Date": str(doc.get("date", "")),
        })
    return records


def expense_records() -> list[dict]:
    records = []
    for doc in expense_db.extract_data():
        records.append({
            "ID": doc.doc_id,
            "Description": doc["title"],
            "Category": doc.get("category", "General"),
            "Amount": float(doc["amount"]),
            "Date": str(doc.get("date", "")),
        })
    return records


def within_dates(value: object, start: date, end: date) -> bool:
    event_date = record_date(value)
    return event_date is not None and start <= event_date <= end


def download_csv(label: str, rows: list[dict], filename: str) -> None:
    if not rows:
        st.caption(f"No {label.lower()} to export yet.")
        return
    frame = pd.DataFrame(rows)
    st.download_button(
        f"Download {label} CSV",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
    )


st.sidebar.title("📊 DukaManager")
st.sidebar.caption("Your business, at a glance")
st.sidebar.caption(f"Signed in as {user_email}")
if st.sidebar.button("Log out"):
    st.session_state.pop("supabase_auth_session", None)
    st.rerun()
page = st.sidebar.radio(
    "WORKSPACE",
    ["Overview", "Inventory", "Sales", "Customers", "Expenses", "Reports"],
    label_visibility="collapsed",
)
st.sidebar.divider()
st.sidebar.caption("KES · Local business workspace")

all_inventory = inventory_records()
all_sales = sales_records()
all_customers = customer_records()
all_expenses = expense_records()

if page == "Overview":
    today = date.today()
    title_col, period_col = st.columns([3, 1])
    with title_col:
        st.markdown('<p class="eyebrow">BUSINESS OVERVIEW</p>', unsafe_allow_html=True)
        st.title("Good business starts with a clear picture.")
        st.caption(f"Your business performance · {today.strftime('%A, %d %B %Y')}")
    with period_col:
        period_label = st.selectbox(
            "Reporting period",
            ["This week", "This month", "This year", "All time"],
            index=1,
        )

    if period_label == "This week":
        start_date = today - timedelta(days=today.weekday())
    elif period_label == "This month":
        start_date = today.replace(day=1)
    elif period_label == "This year":
        start_date = today.replace(month=1, day=1)
    else:
        start_date = date.min

    period_sales = [
        row for row in all_sales
        if within_dates(row["Date"], start_date, today)
    ]
    period_expenses = [
        row for row in all_expenses
        if within_dates(row["Date"], start_date, today)
    ]
    revenue = sum(row["Revenue"] for row in period_sales)
    gross_profit = sum(row["Gross Profit"] for row in period_sales)
    expense_total = sum(row["Amount"] for row in period_expenses)
    net_profit = gross_profit - expense_total
    retail_value = sum(row["Units"] * row["Sell Price"] for row in all_inventory)
    stock_cost = sum(row["Units"] * row["Buy Price"] for row in all_inventory)
    balance_total = sum(row["Balance"] for row in all_customers)
    units_sold = sum(row["Units"] for row in period_sales)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Revenue", money(revenue), help="Sales recorded in this period")
    k2.metric("Gross profit", money(gross_profit), help="Revenue less product cost")
    k3.metric("Operating expenses", money(expense_total))
    k4.metric("Net profit", money(net_profit), help="Gross profit less expenses")

    st.write("")
    k5, k6, k7, k8 = st.columns(4)
    k5.metric("Sales", f"{len(period_sales):,}", help="Transactions in this period")
    k6.metric("Units sold", f"{units_sold:,}")
    k7.metric("Stock at cost", money(stock_cost))
    k8.metric("Customer balances", money(balance_total))
    st.divider()

    left, right = st.columns([1.55, 1])
    with left:
        st.subheader("Revenue & profit")
        if period_sales:
            trend = pd.DataFrame(period_sales)
            trend["Day"] = pd.to_datetime(trend["Date"], errors="coerce").dt.date
            chart_data = trend.groupby("Day")[["Revenue", "Gross Profit"]].sum()
            st.area_chart(chart_data, color=["#167d70", "#87c9b8"])
        else:
            st.info("Record sales to see your revenue and profit trend.")
    with right:
        st.subheader("Stock health")
        low_stock = sorted(
            [row for row in all_inventory if row["Units"] <= 5],
            key=lambda row: row["Units"],
        )
        st.metric("Retail value on hand", money(retail_value))
        st.caption(f"{len(all_inventory)} products · Reorder threshold: 5 units")
        if low_stock:
            for row in low_stock[:5]:
                st.warning(f"**{row['Product']}** · {row['Units']} left")
        else:
            st.success("All products are above the low-stock threshold.")

    lower_left, lower_right = st.columns(2)
    with lower_left:
        st.subheader("Top-selling products")
        if period_sales:
            product_sales = (
                pd.DataFrame(period_sales)
                .groupby("Product")["Revenue"]
                .sum()
                .sort_values(ascending=False)
                .head(5)
            )
            st.bar_chart(product_sales, color="#167d70")
        else:
            st.caption("Product performance will appear here after your first sale.")
    with lower_right:
        st.subheader("Recent sales")
        if period_sales:
            recent = sorted(period_sales, key=lambda row: row["Date"], reverse=True)[:5]
            st.dataframe(
                pd.DataFrame([
                    {
                        "Date": (record_date(row["Date"]) or today).strftime("%d %b %Y"),
                        "Product": row["Product"],
                        "Customer": row["Customer"],
                        "Revenue": money(row["Revenue"]),
                    }
                    for row in recent
                ]),
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("Your latest transactions will appear here.")

elif page == "Inventory":
    st.markdown('<p class="eyebrow">PRODUCTS & STOCK</p>', unsafe_allow_html=True)
    st.title("Inventory")
    st.caption("Keep track of products, pricing, and stock levels.")

    with st.form("add_inventory_form", clear_on_submit=True):
        st.subheader("Add or restock a product")
        c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
        name = c1.text_input("Product name")
        units = c2.number_input("Units to add", min_value=1, step=1)
        buy_price = c3.number_input("Cost per unit (KES)", min_value=0.0, step=10.0)
        sell_price = c4.number_input("Selling price (KES)", min_value=0.0, step=10.0)
        if st.form_submit_button("Save stock", type="primary"):
            if not name.strip():
                st.error("Enter a product name.")
            elif sell_price < buy_price:
                st.error("Selling price is below cost. Confirm the price before saving.")
            else:
                existing = inventory_db.seach_item(name.strip())
                if existing:
                    total_units = int(existing["unit"]) + int(units)
                    inventory_db.update_unit(existing["name"], total_units)
                    st.success(f"Restocked {existing['name']}. New stock: {total_units}.")
                else:
                    inventory_db.creat_invt(
                        name=name.strip(),
                        unit=int(units),
                        data=datetime.now(),
                        buy_price=float(buy_price),
                        selling_price=float(sell_price),
                    )
                    st.success(f"Added {name.strip()} to inventory.")
                st.rerun()

    search_col, export_col = st.columns([3, 1])
    query = search_col.text_input("Search products", placeholder="Type a product name")
    with export_col:
        download_csv("Inventory", all_inventory, "inventory.csv")
    shown_inventory = [
        row for row in all_inventory
        if query.strip().lower() in row["Product"].lower()
    ]
    st.subheader(f"Current stock · {len(shown_inventory)} products")
    if shown_inventory:
        inventory_frame = pd.DataFrame([
            {
                "Product": row["Product"],
                "Units": row["Units"],
                "Cost / unit": money(row["Buy Price"]),
                "Selling price": money(row["Sell Price"]),
                "Margin / unit": money(row["Sell Price"] - row["Buy Price"]),
                "Stock value": money(row["Units"] * row["Buy Price"]),
            }
            for row in shown_inventory
        ])
        st.dataframe(inventory_frame, width="stretch", hide_index=True)
        with st.expander("Remove a product"):
            product_to_delete = st.selectbox(
                "Product", [row["Product"] for row in shown_inventory],
                key="delete_product",
            )
            if st.button("Delete product", type="secondary"):
                inventory_db.delete_item(product_to_delete)
                st.success(f"Removed {product_to_delete}.")
                st.rerun()
    else:
        st.info("No products match your search.")

elif page == "Sales":
    st.markdown('<p class="eyebrow">TRANSACTIONS</p>', unsafe_allow_html=True)
    st.title("Sales")
    st.caption("Record each sale and keep your stock accurate.")

    available = {row["Product"]: row["Units"] for row in all_inventory if row["Units"] > 0}
    if available:
        with st.form("record_sale_form", clear_on_submit=True):
            st.subheader("Record a sale")
            c1, c2, c3 = st.columns([2, 1, 2])
            product = c1.selectbox(
                "Product",
                list(available),
                format_func=lambda value: f"{value} · {available[value]} in stock",
            )
            units_sold = c2.number_input(
                "Units sold", min_value=1, max_value=available[product], step=1
            )
            customer_name = c3.text_input("Customer", placeholder="Walk-in")
            if st.form_submit_button("Record sale", type="primary"):
                ok, message = sales_db.record_sale(
                    name=product,
                    unit_sold=int(units_sold),
                    customer=customer_name.strip() or "Walk-in",
                )
                if ok:
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)
    else:
        st.info("Add stock in Inventory before recording a sale.")

    st.subheader("Sales history")
    download_csv("Sales", all_sales, "sales.csv")
    if all_sales:
        sales_frame = pd.DataFrame([
            {
                "Date": (record_date(row["Date"]) or date.today()).strftime("%d %b %Y"),
                "Product": row["Product"],
                "Units": row["Units"],
                "Revenue": money(row["Revenue"]),
                "Gross profit": money(row["Gross Profit"]),
                "Customer": row["Customer"],
                "ID": row["ID"],
            }
            for row in sorted(all_sales, key=lambda item: item["Date"], reverse=True)
        ])
        st.dataframe(sales_frame, width="stretch", hide_index=True)
        with st.expander("Delete a sale (stock will be restored)"):
            sale_options = {
                f"#{row['ID']} · {row['Product']} · {row['Units']} units · {row['Date'][:10]}":
                    row["ID"]
                for row in all_sales
            }
            selected_sale = st.selectbox("Sale record", list(sale_options))
            if st.button("Delete sale record"):
                if sales_db.delete_sale(sale_options[selected_sale]):
                    st.success("Sale deleted and stock restored.")
                    st.rerun()
                else:
                    st.error("Sale could not be deleted because its product is missing from inventory.")
    else:
        st.caption("No sales have been recorded yet.")

elif page == "Customers":
    st.markdown('<p class="eyebrow">CUSTOMER RELATIONSHIPS</p>', unsafe_allow_html=True)
    st.title("Customers")
    st.caption("Track customer balances, charges, and payments.")

    customers_by_name = {
        row["Customer"].casefold(): row for row in all_customers
    }
    add_col, payment_col = st.columns(2)
    with add_col:
        with st.form("customer_charge_form", clear_on_submit=True):
            st.subheader("Add customer or charge")
            customer_name = st.text_input("Customer name")
            amount = st.number_input("Opening balance / new charge (KES)", min_value=0, step=100)
            if st.form_submit_button("Save customer", type="primary"):
                if not customer_name.strip():
                    st.error("Enter a customer name.")
                else:
                    existing = customers_by_name.get(customer_name.strip().casefold())
                    if existing:
                        if amount:
                            customer_db.add_amount(existing["Customer"], int(amount))
                        st.success(f"Updated {existing['Customer']}.")
                    else:
                        customer_db.creat_newd(
                            customer_name.strip(), int(amount), datetime.now()
                        )
                        st.success(f"Added {customer_name.strip()}.")
                    st.rerun()
    with payment_col:
        with st.form("customer_payment_form", clear_on_submit=True):
            st.subheader("Record a payment")
            customer_names = [row["Customer"] for row in all_customers]
            if customer_names:
                selected_customer = st.selectbox("Customer", customer_names)
                balance = next(
                    row["Balance"] for row in all_customers
                    if row["Customer"] == selected_customer
                )
                st.caption(f"Current balance: {money(balance)}")
                payment = st.number_input(
                    "Payment received (KES)",
                    min_value=0,
                    max_value=max(0, int(balance)),
                    step=100,
                )
                submitted = st.form_submit_button("Apply payment")
                if submitted:
                    if payment <= 0:
                        st.error("Enter a payment greater than zero.")
                    else:
                        customer_db.add_amount(selected_customer, -int(payment))
                        st.success("Payment recorded.")
                        st.rerun()
            else:
                st.caption("Add a customer first to record a payment.")

    st.subheader("Customer balances")
    download_csv("Customers", all_customers, "customers.csv")
    if all_customers:
        st.dataframe(
            pd.DataFrame([
                {
                    "Customer": row["Customer"],
                    "Balance": money(row["Balance"]),
                    "Last updated": row["Last Updated"][:10],
                }
                for row in sorted(all_customers, key=lambda item: item["Customer"].lower())
            ]),
            width="stretch",
            hide_index=True,
        )
        with st.expander("Remove a customer"):
            customer_to_delete = st.selectbox(
                "Customer", [row["Customer"] for row in all_customers],
                key="delete_customer",
            )
            if st.button("Delete customer"):
                customer_db.delete(customer_to_delete)
                st.success(f"Removed {customer_to_delete}.")
                st.rerun()
    else:
        st.info("No customers recorded yet.")

elif page == "Expenses":
    st.markdown('<p class="eyebrow">COSTS & CASH FLOW</p>', unsafe_allow_html=True)
    st.title("Expenses")
    st.caption("Record day-to-day business costs and understand where money goes.")

    categories = [
        "General", "Rent", "Transport", "Utilities", "Wages",
        "Marketing", "Supplies", "Restocking", "Other",
    ]
    with st.form("expense_form", clear_on_submit=True):
        st.subheader("Add an expense")
        c1, c2, c3 = st.columns([2, 1, 1])
        title = c1.text_input("Description")
        category = c2.selectbox("Category", categories)
        amount = c3.number_input("Amount (KES)", min_value=0.0, step=100.0)
        if st.form_submit_button("Save expense", type="primary"):
            if not title.strip() or amount <= 0:
                st.error("Enter a description and an amount greater than zero.")
            else:
                expense_db.add_expense(
                    title=title.strip(), amount=float(amount), category=category
                )
                st.success("Expense saved.")
                st.rerun()

    st.subheader("Expense history")
    download_csv("Expenses", all_expenses, "expenses.csv")
    if all_expenses:
        expense_frame = pd.DataFrame([
            {
                "Date": (record_date(row["Date"]) or date.today()).strftime("%d %b %Y"),
                "Description": row["Description"],
                "Category": row["Category"],
                "Amount": money(row["Amount"]),
                "ID": row["ID"],
            }
            for row in sorted(all_expenses, key=lambda item: item["Date"], reverse=True)
        ])
        st.dataframe(expense_frame, width="stretch", hide_index=True)
        with st.expander("Delete an expense"):
            expense_options = {
                f"#{row['ID']} · {row['Description']} · {money(row['Amount'])}":
                    row["ID"]
                for row in all_expenses
            }
            selected_expense = st.selectbox("Expense record", list(expense_options))
            if st.button("Delete expense"):
                expense_db.delete_expense(expense_options[selected_expense])
                st.success("Expense deleted.")
                st.rerun()
    else:
        st.caption("No expenses have been recorded yet.")

elif page == "Reports":
    st.markdown('<p class="eyebrow">BUSINESS REPORTS</p>', unsafe_allow_html=True)
    st.title("Reports")
    st.caption("Review sales and expenses for a custom date range, then export the records.")

    today = date.today()
    date_range = st.date_input(
        "Report date range",
        value=(today.replace(day=1), today),
        max_value=today,
        format="DD/MM/YYYY",
    )
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date = end_date = date_range
    if start_date > end_date:
        st.error("The start date must be on or before the end date.")
        st.stop()

    range_sales = [
        row for row in all_sales
        if within_dates(row["Date"], start_date, end_date)
    ]
    range_expenses = [
        row for row in all_expenses
        if within_dates(row["Date"], start_date, end_date)
    ]
    revenue = sum(row["Revenue"] for row in range_sales)
    gross_profit = sum(row["Gross Profit"] for row in range_sales)
    expense_total = sum(row["Amount"] for row in range_expenses)
    metrics = st.columns(4)
    metrics[0].metric("Revenue", money(revenue))
    metrics[1].metric("Gross profit", money(gross_profit))
    metrics[2].metric("Expenses", money(expense_total))
    metrics[3].metric("Net profit", money(gross_profit - expense_total))

    sales_tab, expenses_tab = st.tabs(["Sales report", "Expense report"])
    with sales_tab:
        st.subheader("Sales in selected period")
        if range_sales:
            sales_report = pd.DataFrame([
                {
                    "Date": row["Date"][:10],
                    "Product": row["Product"],
                    "Units": row["Units"],
                    "Revenue": row["Revenue"],
                    "Gross profit": row["Gross Profit"],
                    "Customer": row["Customer"],
                }
                for row in range_sales
            ])
            st.dataframe(sales_report, width="stretch", hide_index=True)
            st.download_button(
                "Download sales report",
                data=sales_report.to_csv(index=False).encode("utf-8"),
                file_name=f"sales-{start_date}-to-{end_date}.csv",
                mime="text/csv",
            )
            by_product = sales_report.groupby("Product")["Revenue"].sum().sort_values(
                ascending=False
            )
            st.subheader("Revenue by product")
            st.bar_chart(by_product, color="#167d70")
        else:
            st.info("No sales found in this date range.")
    with expenses_tab:
        st.subheader("Expenses in selected period")
        if range_expenses:
            expense_report = pd.DataFrame([
                {
                    "Date": row["Date"][:10],
                    "Description": row["Description"],
                    "Category": row["Category"],
                    "Amount": row["Amount"],
                }
                for row in range_expenses
            ])
            st.dataframe(expense_report, width="stretch", hide_index=True)
            st.download_button(
                "Download expense report",
                data=expense_report.to_csv(index=False).encode("utf-8"),
                file_name=f"expenses-{start_date}-to-{end_date}.csv",
                mime="text/csv",
            )
            by_category = expense_report.groupby("Category")["Amount"].sum().sort_values(
                ascending=False
            )
            st.subheader("Expenses by category")
            st.bar_chart(by_category, color="#d58a45")
        else:
            st.info("No expenses found in this date range.")
