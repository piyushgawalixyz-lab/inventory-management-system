import base64
import csv
import hashlib
import io
import os
import random
import re
import shutil
import sqlite3
import time
import uuid
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


APP_NAME = "Inventory Management System"
DB_NAME = "inventory_system.sqlite3"
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"
SESSION_TIMEOUT_MINUTES = 45


st.set_page_config(
    page_title=APP_NAME,
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)


CSS = """
<style>
    :root {
        --bg: #08111f;
        --panel: rgba(17, 25, 43, .82);
        --panel-strong: rgba(24, 35, 59, .95);
        --line: rgba(255, 255, 255, .10);
        --text: #eef5ff;
        --muted: #9fb0ca;
        --blue: #38bdf8;
        --green: #34d399;
        --amber: #fbbf24;
        --red: #fb7185;
        --violet: #a78bfa;
    }
    .stApp {
        background:
            radial-gradient(circle at 12% 8%, rgba(56, 189, 248, .18), transparent 28%),
            radial-gradient(circle at 90% 6%, rgba(52, 211, 153, .14), transparent 30%),
            linear-gradient(180deg, #07101e 0%, #0b1020 48%, #070b14 100%);
        color: var(--text);
    }
    .block-container { max-width: 1500px; padding-top: 1.1rem; padding-bottom: 2.5rem; }
    section[data-testid="stSidebar"] {
        background: rgba(5, 10, 20, .92);
        border-right: 1px solid var(--line);
    }
    section[data-testid="stSidebar"] * { color: var(--text); }
    .hero {
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1.15rem 1.25rem;
        margin-bottom: 1rem;
        background: linear-gradient(135deg, rgba(18,26,47,.94), rgba(30,42,71,.78));
        box-shadow: 0 18px 46px rgba(0,0,0,.25);
        backdrop-filter: blur(12px);
    }
    .hero h1 { margin: 0; font-size: 2rem; line-height: 1.15; letter-spacing: 0; }
    .hero p { margin: .35rem 0 0 0; color: var(--muted); font-size: .98rem; }
    .glass-card, .metric-card, .alert-card {
        border: 1px solid var(--line);
        border-radius: 8px;
        background: var(--panel);
        box-shadow: 0 14px 36px rgba(0,0,0,.18);
        backdrop-filter: blur(12px);
    }
    .metric-card { padding: .95rem; min-height: 112px; transition: transform .15s ease, border-color .15s ease; }
    .metric-card:hover { transform: translateY(-2px); border-color: rgba(56,189,248,.35); }
    .metric-label { color: var(--muted); font-size: .73rem; font-weight: 800; text-transform: uppercase; letter-spacing: .04em; }
    .metric-value { color: var(--text); font-size: 1.62rem; font-weight: 850; margin-top: .22rem; line-height: 1.12; }
    .metric-note { color: var(--muted); margin-top: .32rem; font-size: .84rem; }
    .section-title { font-size: 1.08rem; font-weight: 850; margin: .4rem 0 .7rem 0; color: var(--text); }
    .alert-card { padding: .8rem .95rem; margin-bottom: .62rem; background: rgba(251, 191, 36, .10); border-color: rgba(251, 191, 36, .30); }
    .danger-card { background: rgba(251, 113, 133, .10); border-color: rgba(251, 113, 133, .30); }
    .success-card { background: rgba(52, 211, 153, .10); border-color: rgba(52, 211, 153, .28); }
    .pill { display: inline-block; padding: .22rem .55rem; border-radius: 999px; color: #bae6fd; border: 1px solid rgba(56,189,248,.25); background: rgba(56,189,248,.12); font-size: .78rem; margin-right: .35rem; }
    .stButton > button, .stDownloadButton > button {
        border-radius: 8px;
        border: 1px solid rgba(56,189,248,.25);
        background: linear-gradient(135deg, #0ea5e9, #10b981);
        color: white;
        font-weight: 800;
    }
    .stButton > button:hover, .stDownloadButton > button:hover { color: white; filter: brightness(1.08); border-color: rgba(255,255,255,.35); }
    div[data-testid="stMetric"] { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: .85rem; }
    div[data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }
    button[data-baseweb="tab"] { border-radius: 8px 8px 0 0; background: var(--panel); border: 1px solid var(--line); }
    div[data-baseweb="tab-list"] { gap: .35rem; }
    hr { border-color: var(--line); }
</style>
"""


def current_timestamp() -> str:
    """Return a database-friendly timestamp."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_string() -> str:
    """Return today's date as ISO text."""
    return date.today().strftime("%Y-%m-%d")


def month_string() -> str:
    """Return current month prefix for SQL filtering."""
    return date.today().strftime("%Y-%m")


def money(value: Any) -> str:
    """Format a number as Indian Rupees."""
    try:
        return f"₹{float(value):,.2f}"
    except (TypeError, ValueError):
        return "₹0.00"


def make_id() -> str:
    """Create a UUID string."""
    return str(uuid.uuid4())


def db_path() -> str:
    """Return the SQLite database path."""
    return os.path.join(os.getcwd(), DB_NAME)


def hash_password(password: str) -> str:
    """Hash passwords with SHA-256."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def connect() -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled."""
    connection = sqlite3.connect(db_path(), check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def execute(sql: str, params: tuple = ()) -> None:
    """Execute a write query safely."""
    with connect() as connection:
        connection.execute(sql, params)
        connection.commit()


def fetch_one(sql: str, params: tuple = ()) -> sqlite3.Row | None:
    """Fetch one row from SQLite."""
    with connect() as connection:
        return connection.execute(sql, params).fetchone()


def fetch_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Fetch a query into a pandas DataFrame."""
    with connect() as connection:
        return pd.read_sql_query(sql, connection, params=params)


def clear_cache() -> None:
    """Clear cached query results."""
    st.cache_data.clear()


def ensure_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    """Add a column when an older local database does not have it."""
    columns = [row["name"] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    """Create all tables, indexes, migrations, and the default admin user."""
    with connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin',
                created_at TEXT NOT NULL,
                last_login TEXT
            );

            CREATE TABLE IF NOT EXISTS categories (
                category_id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                status TEXT NOT NULL DEFAULT 'Active',
                created_at TEXT NOT NULL,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS suppliers (
                supplier_id TEXT PRIMARY KEY,
                company TEXT NOT NULL UNIQUE,
                contact_person TEXT,
                phone TEXT,
                email TEXT,
                address TEXT,
                gst_number TEXT,
                status TEXT NOT NULL DEFAULT 'Active',
                created_at TEXT NOT NULL,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT,
                email TEXT,
                address TEXT,
                status TEXT NOT NULL DEFAULT 'Active',
                created_at TEXT NOT NULL,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS products (
                product_id TEXT PRIMARY KEY,
                sku TEXT NOT NULL UNIQUE,
                barcode TEXT UNIQUE,
                name TEXT NOT NULL UNIQUE,
                brand TEXT,
                category_id TEXT,
                supplier_id TEXT,
                purchase_price REAL NOT NULL DEFAULT 0,
                selling_price REAL NOT NULL DEFAULT 0,
                gst_rate REAL NOT NULL DEFAULT 0,
                quantity INTEGER NOT NULL DEFAULT 0,
                minimum_stock INTEGER NOT NULL DEFAULT 0,
                description TEXT,
                image_base64 TEXT,
                status TEXT NOT NULL DEFAULT 'Active',
                date_added TEXT NOT NULL,
                updated_at TEXT,
                FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE SET NULL,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS purchases (
                purchase_id TEXT PRIMARY KEY,
                invoice_number TEXT NOT NULL,
                supplier_id TEXT,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                purchase_price REAL NOT NULL,
                total_cost REAL NOT NULL,
                purchase_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE SET NULL,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sales (
                sale_id TEXT PRIMARY KEY,
                invoice_number TEXT NOT NULL UNIQUE,
                customer_id TEXT,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                gst_rate REAL NOT NULL,
                discount REAL NOT NULL,
                subtotal REAL NOT NULL,
                gst_amount REAL NOT NULL,
                total_amount REAL NOT NULL,
                profit REAL NOT NULL,
                payment_status TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE SET NULL,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS inventory_logs (
                log_id TEXT PRIMARY KEY,
                product_id TEXT,
                action TEXT NOT NULL,
                reference_number TEXT,
                quantity_change INTEGER NOT NULL,
                previous_quantity INTEGER NOT NULL,
                new_quantity INTEGER NOT NULL,
                note TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
            CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku);
            CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);
            CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(created_at);
            CREATE INDEX IF NOT EXISTS idx_purchases_date ON purchases(purchase_date);
            CREATE INDEX IF NOT EXISTS idx_logs_date ON inventory_logs(created_at);
            """
        )
        ensure_column(connection, "products", "sku", "TEXT")
        ensure_column(connection, "products", "barcode", "TEXT")
        ensure_column(connection, "products", "gst_rate", "REAL NOT NULL DEFAULT 0")
        ensure_column(connection, "products", "image_base64", "TEXT")
        ensure_column(connection, "products", "status", "TEXT NOT NULL DEFAULT 'Active'")
        ensure_column(connection, "sales", "payment_status", "TEXT NOT NULL DEFAULT 'Paid'")
        ensure_column(connection, "sales", "payment_method", "TEXT NOT NULL DEFAULT 'Cash'")
        ensure_column(connection, "purchases", "invoice_number", "TEXT NOT NULL DEFAULT 'PUR-LEGACY'")
        ensure_column(connection, "purchases", "purchase_date", "TEXT NOT NULL DEFAULT '2026-01-01'")
        user = connection.execute("SELECT user_id FROM users WHERE username = ?", (ADMIN_USERNAME,)).fetchone()
        if not user:
            connection.execute(
                "INSERT INTO users (user_id, username, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                (make_id(), ADMIN_USERNAME, hash_password(ADMIN_PASSWORD), "admin", current_timestamp()),
            )
        for category in ["Electronics", "Stationery", "Furniture", "Office Supplies"]:
            connection.execute(
                "INSERT OR IGNORE INTO categories (category_id, name, description, status, created_at) VALUES (?, ?, ?, ?, ?)",
                (make_id(), category, "Default business category", "Active", current_timestamp()),
            )
        connection.commit()


def add_inventory_log(product_id: str, action: str, change: int, previous: int, new: int, reference: str = "", note: str = "") -> None:
    """Insert an inventory movement log."""
    execute(
        """
        INSERT INTO inventory_logs
        (log_id, product_id, action, reference_number, quantity_change, previous_quantity, new_quantity, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (make_id(), product_id, action, reference, change, previous, new, note, current_timestamp()),
    )


@st.cache_data(show_spinner=False)
def categories_df() -> pd.DataFrame:
    """Return categories."""
    return fetch_df("SELECT * FROM categories ORDER BY name")


@st.cache_data(show_spinner=False)
def suppliers_df() -> pd.DataFrame:
    """Return suppliers."""
    return fetch_df("SELECT * FROM suppliers ORDER BY company")


@st.cache_data(show_spinner=False)
def customers_df() -> pd.DataFrame:
    """Return customers."""
    return fetch_df("SELECT * FROM customers ORDER BY name")


@st.cache_data(show_spinner=False)
def products_df() -> pd.DataFrame:
    """Return enriched product records."""
    return fetch_df(
        """
        SELECT
            p.product_id,
            p.sku,
            p.barcode,
            p.name,
            p.brand,
            COALESCE(c.name, 'Uncategorized') AS category,
            p.category_id,
            COALESCE(s.company, 'No supplier') AS supplier,
            p.supplier_id,
            p.purchase_price,
            p.selling_price,
            p.gst_rate,
            ROUND(CASE WHEN p.purchase_price > 0 THEN ((p.selling_price - p.purchase_price) / p.purchase_price) * 100 ELSE 0 END, 2) AS profit_margin,
            p.quantity,
            p.minimum_stock,
            p.description,
            p.image_base64,
            p.status,
            p.date_added,
            p.updated_at,
            CASE
                WHEN p.quantity <= 0 THEN 'Out of Stock'
                WHEN p.quantity <= p.minimum_stock THEN 'Low Stock'
                ELSE 'In Stock'
            END AS stock_status,
            ROUND(p.quantity * p.purchase_price, 2) AS inventory_value
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.category_id
        LEFT JOIN suppliers s ON p.supplier_id = s.supplier_id
        ORDER BY p.date_added DESC
        """
    )


@st.cache_data(show_spinner=False)
def purchases_df() -> pd.DataFrame:
    """Return purchase history."""
    return fetch_df(
        """
        SELECT
            pu.purchase_id,
            pu.invoice_number,
            pu.purchase_date,
            pu.created_at,
            COALESCE(s.company, 'No supplier') AS supplier,
            p.name AS product,
            p.sku,
            pu.quantity,
            pu.purchase_price,
            pu.total_cost
        FROM purchases pu
        LEFT JOIN suppliers s ON pu.supplier_id = s.supplier_id
        JOIN products p ON pu.product_id = p.product_id
        ORDER BY pu.purchase_date DESC, pu.created_at DESC
        """
    )


@st.cache_data(show_spinner=False)
def sales_df() -> pd.DataFrame:
    """Return sales history."""
    return fetch_df(
        """
        SELECT
            sa.sale_id,
            sa.invoice_number,
            sa.created_at,
            COALESCE(c.name, 'Walk-in customer') AS customer,
            p.name AS product,
            p.sku,
            sa.quantity,
            sa.unit_price,
            sa.gst_rate,
            sa.discount,
            sa.subtotal,
            sa.gst_amount,
            sa.total_amount,
            sa.profit,
            sa.payment_status,
            sa.payment_method
        FROM sales sa
        LEFT JOIN customers c ON sa.customer_id = c.customer_id
        JOIN products p ON sa.product_id = p.product_id
        ORDER BY sa.created_at DESC
        """
    )


@st.cache_data(show_spinner=False)
def logs_df(limit: int = 250) -> pd.DataFrame:
    """Return inventory movement logs."""
    return fetch_df(
        """
        SELECT
            l.created_at,
            COALESCE(p.name, 'Deleted product') AS product,
            COALESCE(p.sku, '-') AS sku,
            l.action,
            l.reference_number,
            l.quantity_change,
            l.previous_quantity,
            l.new_quantity,
            l.note
        FROM inventory_logs l
        LEFT JOIN products p ON l.product_id = p.product_id
        ORDER BY l.created_at DESC
        LIMIT ?
        """,
        (limit,),
    )


def valid_email(value: str) -> bool:
    """Validate email text."""
    return not value or bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value))


def valid_phone(value: str) -> bool:
    """Validate phone numbers for common business input."""
    cleaned = re.sub(r"[\s+\-()]", "", value or "")
    return not value or (cleaned.isdigit() and 7 <= len(cleaned) <= 15)


def valid_gst(value: str) -> bool:
    """Validate Indian GST format loosely."""
    return not value or bool(re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$", value.upper()))


def valid_barcode(value: str) -> bool:
    """Validate barcode text."""
    return not value or bool(re.match(r"^[A-Za-z0-9\-]{4,64}$", value))


def image_to_base64(uploaded_file: Any) -> str:
    """Convert uploaded product image to base64."""
    if uploaded_file is None:
        return ""
    return base64.b64encode(uploaded_file.getvalue()).decode("utf-8")


def placeholder_image(name: str) -> str:
    """Return a small inline SVG placeholder."""
    initials = "".join(part[:1].upper() for part in name.split()[:2]) or "PR"
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="280" height="170">
        <rect width="280" height="170" rx="8" fill="#17213a"/>
        <rect x="14" y="14" width="252" height="142" rx="8" fill="#1e2a47" stroke="#38bdf8" stroke-opacity=".35"/>
        <text x="140" y="92" text-anchor="middle" font-family="Arial" font-size="42" font-weight="800" fill="#eef5ff">{initials}</text>
        <text x="140" y="122" text-anchor="middle" font-family="Arial" font-size="13" fill="#9fb0ca">Product Image</text>
    </svg>
    """
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def download_csv(df: pd.DataFrame, filename: str, label: str = "Download CSV") -> None:
    """Render a CSV download button."""
    buffer = io.StringIO()
    df.to_csv(buffer, index=False, quoting=csv.QUOTE_MINIMAL)
    st.download_button(label, buffer.getvalue(), filename, "text/csv", use_container_width=True)


def render_hero(title: str, subtitle: str) -> None:
    """Render page title area."""
    st.markdown(f"<div class='hero'><h1>{title}</h1><p>{subtitle}</p></div>", unsafe_allow_html=True)


def render_metric(label: str, value: str, note: str = "") -> None:
    """Render custom KPI card."""
    st.markdown(
        f"<div class='metric-card'><div class='metric-label'>{label}</div><div class='metric-value'>{value}</div><div class='metric-note'>{note}</div></div>",
        unsafe_allow_html=True,
    )


def render_table(df: pd.DataFrame, height: int = 420) -> None:
    """Render a dataframe with empty-state handling."""
    if df.empty:
        st.info("No records found.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True, height=height)


def category_options() -> dict[str, str]:
    """Return category label to id mapping."""
    df = categories_df()
    return {row["name"]: row["category_id"] for _, row in df.iterrows()}


def supplier_options(include_none: bool = True) -> dict[str, str | None]:
    """Return supplier label to id mapping."""
    options: dict[str, str | None] = {"No supplier": None} if include_none else {}
    df = suppliers_df()
    for _, row in df.iterrows():
        options[row["company"]] = row["supplier_id"]
    return options


def customer_options() -> dict[str, str | None]:
    """Return customer label to id mapping."""
    options: dict[str, str | None] = {"Walk-in customer": None}
    df = customers_df()
    for _, row in df.iterrows():
        label = row["name"] if not row["phone"] else f"{row['name']} ({row['phone']})"
        options[label] = row["customer_id"]
    return options


def product_options(only_in_stock: bool = False) -> dict[str, str]:
    """Return product label to id mapping."""
    df = products_df()
    if only_in_stock:
        df = df[(df["quantity"] > 0) & (df["status"] == "Active")]
    return {f"{row['name']} | {row['sku']} | {row['quantity']} available": row["product_id"] for _, row in df.iterrows()}


def authenticate(username: str, password: str) -> bool:
    """Validate admin credentials."""
    user = fetch_one("SELECT * FROM users WHERE username = ?", (username.strip(),))
    if user and user["password_hash"] == hash_password(password):
        execute("UPDATE users SET last_login = ? WHERE user_id = ?", (current_timestamp(), user["user_id"]))
        st.session_state.authenticated = True
        st.session_state.username = user["username"]
        st.session_state.role = user["role"]
        st.session_state.last_active = datetime.now().isoformat()
        return True
    return False


def session_valid() -> bool:
    """Check login and timeout state."""
    if not st.session_state.get("authenticated"):
        return False
    last_active = st.session_state.get("last_active")
    if not last_active:
        return False
    elapsed = datetime.now() - datetime.fromisoformat(last_active)
    if elapsed > timedelta(minutes=SESSION_TIMEOUT_MINUTES):
        st.session_state.authenticated = False
        return False
    st.session_state.last_active = datetime.now().isoformat()
    return True


def login_page() -> None:
    """Render login UI."""
    st.markdown(CSS, unsafe_allow_html=True)
    left, center, right = st.columns([1, 1.1, 1])
    with center:
        st.markdown("<br><br>", unsafe_allow_html=True)
        render_hero("📦 Inventory Management System", "Secure enterprise inventory, billing, purchasing, reports, and analytics.")
        with st.form("login_form"):
            username = st.text_input("Username", value=ADMIN_USERNAME)
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)
        st.caption("Default credentials: admin / admin123")
        if submitted:
            if authenticate(username, password):
                st.success("Login successful.")
                time.sleep(0.4)
                st.rerun()
            else:
                st.error("Invalid username or password.")


def require_auth() -> bool:
    """Protect application pages."""
    if not session_valid():
        login_page()
        return False
    return True


def business_kpis() -> dict[str, float | int]:
    """Calculate dashboard KPI values."""
    products = products_df()
    sales = sales_df()
    purchases = purchases_df()
    today_sales = sales[sales["created_at"].str[:10] == today_string()] if not sales.empty else pd.DataFrame()
    month_sales = sales[sales["created_at"].str[:7] == month_string()] if not sales.empty else pd.DataFrame()
    return {
        "products": len(products),
        "in_stock": int((products["quantity"] > 0).sum()) if not products.empty else 0,
        "low_stock": int((products["stock_status"] == "Low Stock").sum()) if not products.empty else 0,
        "out_stock": int((products["stock_status"] == "Out of Stock").sum()) if not products.empty else 0,
        "suppliers": len(suppliers_df()),
        "customers": len(customers_df()),
        "today_sales": int(today_sales["quantity"].sum()) if not today_sales.empty else 0,
        "today_revenue": float(today_sales["total_amount"].sum()) if not today_sales.empty else 0,
        "today_profit": float(today_sales["profit"].sum()) if not today_sales.empty else 0,
        "monthly_revenue": float(month_sales["total_amount"].sum()) if not month_sales.empty else 0,
        "inventory_value": float(products["inventory_value"].sum()) if not products.empty else 0,
        "recent_purchases": len(purchases.head(10)),
    }


def dashboard_page() -> None:
    """Render dashboard."""
    render_hero("📊 Professional Dashboard", "KPIs, inventory status, revenue trends, stock alerts, and recent activity.")
    kpi = business_kpis()
    cards = [
        ("Total Products", kpi["products"], "Active catalog"),
        ("In Stock", kpi["in_stock"], "Sellable SKUs"),
        ("Low Stock", kpi["low_stock"], "Need purchase"),
        ("Out of Stock", kpi["out_stock"], "Unavailable"),
        ("Suppliers", kpi["suppliers"], "Vendor base"),
        ("Customers", kpi["customers"], "Registered buyers"),
        ("Today's Sales", kpi["today_sales"], "Units sold today"),
        ("Today's Revenue", money(kpi["today_revenue"]), "Invoice value"),
        ("Today's Profit", money(kpi["today_profit"]), "Gross profit"),
        ("Monthly Revenue", money(kpi["monthly_revenue"]), "Current month"),
        ("Inventory Value", money(kpi["inventory_value"]), "At purchase cost"),
    ]
    for start in range(0, len(cards), 4):
        columns = st.columns(4)
        for column, item in zip(columns, cards[start : start + 4]):
            with column:
                render_metric(str(item[0]), str(item[1]), str(item[2]))

    products = products_df()
    sales = sales_df()
    purchases = purchases_df()
    left, right = st.columns([1.25, 1])
    with left:
        st.markdown("<div class='section-title'>Revenue Trend</div>", unsafe_allow_html=True)
        if sales.empty:
            st.info("Sales chart will appear after invoices are created.")
        else:
            trend = sales.copy()
            trend["date"] = pd.to_datetime(trend["created_at"]).dt.date
            grouped = trend.groupby("date", as_index=False)[["total_amount", "profit"]].sum()
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=grouped["date"], y=grouped["total_amount"], mode="lines+markers", name="Revenue"))
            fig.add_trace(go.Scatter(x=grouped["date"], y=grouped["profit"], mode="lines+markers", name="Profit"))
            fig.update_layout(template="plotly_dark", height=350, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.markdown("<div class='section-title'>Inventory Status</div>", unsafe_allow_html=True)
        if products.empty:
            st.info("Add products to see inventory status.")
        else:
            grouped = products.groupby("stock_status", as_index=False)["product_id"].count()
            fig = px.pie(grouped, names="stock_status", values="product_id", hole=.55)
            fig.update_layout(template="plotly_dark", height=350, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)

    tabs = st.tabs(["Top Products", "Category Distribution", "Purchase Trend", "Low Stock", "Recent Sales", "Recent Purchases"])
    with tabs[0]:
        if sales.empty:
            st.info("No sales yet.")
        else:
            top = sales.groupby("product", as_index=False)["quantity"].sum().sort_values("quantity", ascending=False).head(10)
            fig = px.bar(top, x="quantity", y="product", orientation="h", color="quantity", color_continuous_scale="Teal")
            fig.update_layout(template="plotly_dark", height=350, yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig, use_container_width=True)
    with tabs[1]:
        if products.empty:
            st.info("No categories to chart.")
        else:
            grouped = products.groupby("category", as_index=False)["product_id"].count()
            fig = px.bar(grouped, x="category", y="product_id", color="category", labels={"product_id": "Products"})
            fig.update_layout(template="plotly_dark", height=350, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
    with tabs[2]:
        if purchases.empty:
            st.info("No purchases yet.")
        else:
            trend = purchases.copy()
            trend["date"] = pd.to_datetime(trend["purchase_date"]).dt.date
            grouped = trend.groupby("date", as_index=False)["total_cost"].sum()
            fig = px.line(grouped, x="date", y="total_cost", markers=True)
            fig.update_layout(template="plotly_dark", height=350)
            st.plotly_chart(fig, use_container_width=True)
    with tabs[3]:
        low = products[products["stock_status"].isin(["Low Stock", "Out of Stock"])] if not products.empty else pd.DataFrame()
        if low.empty:
            st.markdown("<div class='alert-card success-card'><b>Healthy stock:</b> No low-stock products right now.</div>", unsafe_allow_html=True)
        else:
            render_table(low[["sku", "name", "category", "supplier", "quantity", "minimum_stock", "stock_status"]], 320)
    with tabs[4]:
        render_table(sales.head(10), 320)
    with tabs[5]:
        render_table(purchases.head(10), 320)

    st.markdown("<div class='section-title'>Recent Activities</div>", unsafe_allow_html=True)
    render_table(logs_df(12), 330)


def category_page() -> None:
    """Render category management."""
    render_hero("🗂️ Category Management", "Organize inventory into searchable product groups.")
    df = categories_df()
    tab_add, tab_manage = st.tabs(["Add Category", "Manage Categories"])
    with tab_add:
        with st.form("add_category"):
            name = st.text_input("Category Name")
            description = st.text_area("Description")
            status = st.selectbox("Status", ["Active", "Inactive"])
            submitted = st.form_submit_button("Save Category", use_container_width=True)
        if submitted:
            if not name.strip():
                st.error("Category name is required.")
            elif fetch_one("SELECT category_id FROM categories WHERE lower(name)=lower(?)", (name.strip(),)):
                st.error("Category already exists.")
            else:
                execute(
                    "INSERT INTO categories (category_id, name, description, status, created_at) VALUES (?, ?, ?, ?, ?)",
                    (make_id(), name.strip(), description.strip(), status, current_timestamp()),
                )
                clear_cache()
                st.success("Category saved.")
                st.rerun()
    with tab_manage:
        render_table(df)
        if not df.empty:
            selected = st.selectbox("Select category", df["name"].tolist())
            row = df[df["name"] == selected].iloc[0]
            with st.expander("Edit category"):
                with st.form("edit_category"):
                    name = st.text_input("Category Name", value=row["name"])
                    description = st.text_area("Description", value=row["description"] or "")
                    status = st.selectbox("Status", ["Active", "Inactive"], index=0 if row["status"] == "Active" else 1)
                    submitted = st.form_submit_button("Update Category")
                if submitted:
                    execute(
                        "UPDATE categories SET name=?, description=?, status=?, updated_at=? WHERE category_id=?",
                        (name.strip(), description.strip(), status, current_timestamp(), row["category_id"]),
                    )
                    clear_cache()
                    st.success("Category updated.")
                    st.rerun()
            with st.expander("Delete category"):
                confirm = st.checkbox(f"Confirm deletion of {selected}")
                if st.button("Delete Category", disabled=not confirm):
                    execute("DELETE FROM categories WHERE category_id=?", (row["category_id"],))
                    clear_cache()
                    st.success("Category deleted.")
                    st.rerun()


def product_form(existing: dict[str, Any] | None = None) -> None:
    """Render add/edit product form."""
    data = existing or {}
    category_map = category_options()
    supplier_map = supplier_options(True)
    with st.form(f"product_form_{data.get('product_id', 'new')}"):
        c1, c2, c3 = st.columns(3)
        with c1:
            name = st.text_input("Product Name", value=data.get("name", ""))
            sku = st.text_input("SKU", value=data.get("sku", f"SKU-{random.randint(10000, 99999)}"))
            barcode = st.text_input("Barcode", value=data.get("barcode", "") or "")
            brand = st.text_input("Brand", value=data.get("brand", "") or "")
        with c2:
            category_names = list(category_map.keys())
            category_index = category_names.index(data.get("category")) if data.get("category") in category_names else 0
            category_name = st.selectbox("Category", category_names, index=category_index)
            supplier_names = list(supplier_map.keys())
            supplier_index = supplier_names.index(data.get("supplier")) if data.get("supplier") in supplier_names else 0
            supplier_name = st.selectbox("Supplier", supplier_names, index=supplier_index)
            purchase_price = st.number_input("Purchase Price", min_value=0.0, value=float(data.get("purchase_price", 0) or 0), step=1.0)
            selling_price = st.number_input("Selling Price", min_value=0.0, value=float(data.get("selling_price", 0) or 0), step=1.0)
        with c3:
            gst_rate = st.number_input("GST %", min_value=0.0, max_value=100.0, value=float(data.get("gst_rate", 18) or 0), step=0.5)
            quantity = st.number_input("Quantity", min_value=0, value=int(data.get("quantity", 0) or 0), step=1)
            minimum_stock = st.number_input("Minimum Stock", min_value=0, value=int(data.get("minimum_stock", 5) or 0), step=1)
            status = st.selectbox("Status", ["Active", "Inactive"], index=0 if data.get("status", "Active") == "Active" else 1)
        description = st.text_area("Description", value=data.get("description", "") or "")
        image_file = st.file_uploader("Product Image Upload", type=["png", "jpg", "jpeg"], accept_multiple_files=False)
        submitted = st.form_submit_button("Save Product", use_container_width=True)
    if not submitted:
        return
    errors = []
    if not name.strip():
        errors.append("Product name is required.")
    if not sku.strip():
        errors.append("SKU is required.")
    if not valid_barcode(barcode):
        errors.append("Barcode may contain only letters, numbers, and hyphens.")
    if selling_price < purchase_price:
        errors.append("Selling price cannot be less than purchase price.")
    duplicate_name = fetch_one("SELECT product_id FROM products WHERE lower(name)=lower(?)", (name.strip(),))
    duplicate_sku = fetch_one("SELECT product_id FROM products WHERE lower(sku)=lower(?)", (sku.strip(),))
    duplicate_barcode = fetch_one("SELECT product_id FROM products WHERE barcode=? AND barcode<>''", (barcode.strip(),))
    current_id = data.get("product_id")
    for duplicate, label in [(duplicate_name, "Product name"), (duplicate_sku, "SKU"), (duplicate_barcode, "Barcode")]:
        if duplicate and duplicate["product_id"] != current_id:
            errors.append(f"{label} already exists.")
    if errors:
        for error in errors:
            st.error(error)
        return
    image_base64 = image_to_base64(image_file) or data.get("image_base64", "")
    if existing:
        previous = int(data["quantity"])
        execute(
            """
            UPDATE products
            SET sku=?, barcode=?, name=?, brand=?, category_id=?, supplier_id=?, purchase_price=?, selling_price=?,
                gst_rate=?, quantity=?, minimum_stock=?, description=?, image_base64=?, status=?, updated_at=?
            WHERE product_id=?
            """,
            (
                sku.strip(), barcode.strip(), name.strip(), brand.strip(), category_map[category_name], supplier_map[supplier_name],
                purchase_price, selling_price, gst_rate, int(quantity), int(minimum_stock), description.strip(),
                image_base64, status, current_timestamp(), current_id,
            ),
        )
        if previous != int(quantity):
            add_inventory_log(current_id, "Manual Adjustment", int(quantity) - previous, previous, int(quantity), "PRODUCT-EDIT", "Product quantity updated")
        st.success("Product updated.")
    else:
        product_id = make_id()
        execute(
            """
            INSERT INTO products
            (product_id, sku, barcode, name, brand, category_id, supplier_id, purchase_price, selling_price, gst_rate,
             quantity, minimum_stock, description, image_base64, status, date_added)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id, sku.strip(), barcode.strip(), name.strip(), brand.strip(), category_map[category_name], supplier_map[supplier_name],
                purchase_price, selling_price, gst_rate, int(quantity), int(minimum_stock), description.strip(),
                image_base64, status, current_timestamp(),
            ),
        )
        add_inventory_log(product_id, "Product Created", int(quantity), 0, int(quantity), "OPENING", "Opening stock")
        st.success("Product created.")
    clear_cache()
    st.rerun()


def import_products_csv(uploaded_file: Any) -> None:
    """Import products from CSV."""
    if uploaded_file is None:
        return
    try:
        df = pd.read_csv(uploaded_file)
        required = {"name", "sku", "category", "purchase_price", "selling_price", "quantity", "minimum_stock"}
        missing = required - set(df.columns)
        if missing:
            st.error("Missing required columns: " + ", ".join(sorted(missing)))
            return
        category_map = category_options()
        inserted = 0
        with connect() as connection:
            for _, row in df.iterrows():
                if fetch_one("SELECT product_id FROM products WHERE lower(sku)=lower(?) OR lower(name)=lower(?)", (str(row["sku"]), str(row["name"]))):
                    continue
                category_name = str(row["category"]).strip()
                if category_name not in category_map:
                    category_id = make_id()
                    connection.execute(
                        "INSERT INTO categories (category_id, name, description, status, created_at) VALUES (?, ?, ?, ?, ?)",
                        (category_id, category_name, "Imported from CSV", "Active", current_timestamp()),
                    )
                    category_map[category_name] = category_id
                product_id = make_id()
                qty = int(row["quantity"])
                connection.execute(
                    """
                    INSERT INTO products
                    (product_id, sku, barcode, name, brand, category_id, purchase_price, selling_price, gst_rate, quantity,
                     minimum_stock, description, status, date_added)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        product_id, str(row["sku"]).strip(), str(row.get("barcode", "")).strip(), str(row["name"]).strip(),
                        str(row.get("brand", "")).strip(), category_map[category_name], float(row["purchase_price"]),
                        float(row["selling_price"]), float(row.get("gst_rate", 0)), qty, int(row["minimum_stock"]),
                        str(row.get("description", "")).strip(), str(row.get("status", "Active")).strip(), current_timestamp(),
                    ),
                )
                connection.execute(
                    "INSERT INTO inventory_logs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (make_id(), product_id, "CSV Import", "IMPORT", qty, 0, qty, "Imported product", current_timestamp()),
                )
                inserted += 1
            connection.commit()
        clear_cache()
        st.success(f"Imported {inserted} products. Duplicates were skipped.")
    except Exception as exc:
        st.error(f"CSV import failed: {exc}")


def products_page() -> None:
    """Render product module."""
    render_hero("📦 Product Management", "SKU, barcode, image upload, GST, stock, margin, duplicate detection, import, and export.")
    df = products_df()
    tab_add, tab_manage, tab_import = st.tabs(["Add Product", "Manage Products", "CSV Import / Export"])
    with tab_add:
        product_form()
    with tab_manage:
        if df.empty:
            st.info("No products yet.")
        else:
            c1, c2, c3, c4 = st.columns(4)
            search = c1.text_input("Search")
            category = c2.selectbox("Category", ["All"] + sorted(df["category"].dropna().unique().tolist()))
            supplier = c3.selectbox("Supplier", ["All"] + sorted(df["supplier"].dropna().unique().tolist()))
            status = c4.selectbox("Stock Status", ["All", "In Stock", "Low Stock", "Out of Stock"])
            filtered = df.copy()
            if search:
                text = search.lower()
                filtered = filtered[
                    filtered["name"].str.lower().str.contains(text)
                    | filtered["sku"].str.lower().str.contains(text)
                    | filtered["barcode"].fillna("").str.lower().str.contains(text)
                    | filtered["category"].str.lower().str.contains(text)
                    | filtered["supplier"].str.lower().str.contains(text)
                ]
            if category != "All":
                filtered = filtered[filtered["category"] == category]
            if supplier != "All":
                filtered = filtered[filtered["supplier"] == supplier]
            if status != "All":
                filtered = filtered[filtered["stock_status"] == status]
            sort_by = st.selectbox("Sort By", ["date_added", "name", "sku", "category", "quantity", "selling_price", "profit_margin"])
            filtered = filtered.sort_values(sort_by, ascending=st.checkbox("Ascending"))
            visible = filtered.drop(columns=["category_id", "supplier_id", "image_base64"], errors="ignore")
            render_table(visible, 390)
            download_csv(visible, "inventory_products.csv")
            selected = st.selectbox("Select product to edit/delete", df["name"].tolist())
            product = df[df["name"] == selected].iloc[0].to_dict()
            img = product.get("image_base64")
            st.image(f"data:image/png;base64,{img}" if img else placeholder_image(product["name"]), width=240)
            with st.expander("Edit Product"):
                product_form(product)
            with st.expander("Delete Product"):
                st.warning("Deleting a product removes linked purchases and sales.")
                confirm = st.checkbox(f"Confirm deletion of {selected}")
                if st.button("Delete Product", disabled=not confirm):
                    execute("DELETE FROM products WHERE product_id=?", (product["product_id"],))
                    clear_cache()
                    st.success("Product deleted.")
                    st.rerun()
    with tab_import:
        st.write("Required columns: name, sku, category, purchase_price, selling_price, quantity, minimum_stock")
        upload = st.file_uploader("Upload Products CSV", type=["csv"])
        if st.button("Import CSV", use_container_width=True):
            import_products_csv(upload)
        if not df.empty:
            download_csv(df.drop(columns=["category_id", "supplier_id", "image_base64"], errors="ignore"), "products_export.csv", "Export Products CSV")


def supplier_page() -> None:
    """Render supplier module."""
    render_hero("🏭 Supplier Management", "Vendor profiles, GST validation, contacts, and supplier report exports.")
    df = suppliers_df()
    tab_add, tab_manage = st.tabs(["Add Supplier", "Manage Suppliers"])
    with tab_add:
        with st.form("supplier_form"):
            c1, c2 = st.columns(2)
            company = c1.text_input("Company")
            contact = c1.text_input("Contact Person")
            phone = c1.text_input("Phone")
            email = c2.text_input("Email")
            gst = c2.text_input("GST Number")
            status = c2.selectbox("Status", ["Active", "Inactive"])
            address = st.text_area("Address")
            submitted = st.form_submit_button("Save Supplier", use_container_width=True)
        if submitted:
            if not company.strip():
                st.error("Company is required.")
            elif not valid_email(email):
                st.error("Invalid email.")
            elif not valid_phone(phone):
                st.error("Invalid phone.")
            elif not valid_gst(gst):
                st.error("Invalid GST number.")
            elif fetch_one("SELECT supplier_id FROM suppliers WHERE lower(company)=lower(?)", (company.strip(),)):
                st.error("Supplier already exists.")
            else:
                execute(
                    "INSERT INTO suppliers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (make_id(), company.strip(), contact.strip(), phone.strip(), email.strip(), address.strip(), gst.upper().strip(), status, current_timestamp(), None),
                )
                clear_cache()
                st.success("Supplier saved.")
                st.rerun()
    with tab_manage:
        render_table(df)
        if not df.empty:
            download_csv(df, "supplier_report.csv")


def customer_page() -> None:
    """Render customer module."""
    render_hero("👥 Customer Management", "Customer registration, validation, purchase history, and reports.")
    df = customers_df()
    tab_add, tab_manage, tab_history = st.tabs(["Add Customer", "Manage Customers", "Purchase History"])
    with tab_add:
        with st.form("customer_form"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Name")
            phone = c1.text_input("Phone")
            email = c2.text_input("Email")
            status = c2.selectbox("Status", ["Active", "Inactive"])
            address = st.text_area("Address")
            submitted = st.form_submit_button("Save Customer", use_container_width=True)
        if submitted:
            if not name.strip():
                st.error("Name is required.")
            elif not valid_email(email):
                st.error("Invalid email.")
            elif not valid_phone(phone):
                st.error("Invalid phone.")
            else:
                execute(
                    "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (make_id(), name.strip(), phone.strip(), email.strip(), address.strip(), status, current_timestamp(), None),
                )
                clear_cache()
                st.success("Customer saved.")
                st.rerun()
    with tab_manage:
        render_table(df)
        if not df.empty:
            download_csv(df, "customer_report.csv")
    with tab_history:
        sales = sales_df()
        if sales.empty:
            st.info("No sales history yet.")
        else:
            customer = st.selectbox("Customer", ["All"] + sorted(sales["customer"].unique().tolist()))
            view = sales if customer == "All" else sales[sales["customer"] == customer]
            render_table(view)


def purchase_page() -> None:
    """Render purchase module."""
    render_hero("📥 Purchase Management", "Record purchases with invoice numbers and automatic inventory updates.")
    products = products_df()
    if products.empty:
        st.warning("Add products before recording purchases.")
        return
    supplier_map = supplier_options(True)
    product_map = product_options(False)
    with st.form("purchase_form"):
        c1, c2, c3 = st.columns(3)
        invoice = c1.text_input("Purchase Invoice Number", value=f"PUR-{datetime.now().strftime('%Y%m%d')}-{random.randint(100,999)}")
        purchase_date = c1.date_input("Purchase Date", value=date.today())
        supplier = c2.selectbox("Supplier", list(supplier_map.keys()))
        product_label = c2.selectbox("Product", list(product_map.keys()))
        product = products[products["product_id"] == product_map[product_label]].iloc[0]
        quantity = c3.number_input("Quantity", min_value=1, value=1, step=1)
        price = c3.number_input("Purchase Cost", min_value=0.01, value=float(product["purchase_price"] or 1), step=1.0)
        total = int(quantity) * float(price)
        st.metric("Total Purchase Cost", money(total))
        submitted = st.form_submit_button("Record Purchase", use_container_width=True)
    if submitted:
        previous = int(product["quantity"])
        new_qty = previous + int(quantity)
        with connect() as connection:
            connection.execute(
                "INSERT INTO purchases VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (make_id(), invoice.strip(), supplier_map[supplier], product["product_id"], int(quantity), float(price), total, str(purchase_date), current_timestamp()),
            )
            connection.execute("UPDATE products SET quantity=?, purchase_price=?, updated_at=? WHERE product_id=?", (new_qty, float(price), current_timestamp(), product["product_id"]))
            connection.commit()
        add_inventory_log(product["product_id"], "Purchase", int(quantity), previous, new_qty, invoice.strip(), f"Purchased from {supplier}")
        clear_cache()
        st.success("Purchase recorded and inventory updated.")
        st.rerun()
    history = purchases_df()
    render_table(history)
    if not history.empty:
        download_csv(history, "purchase_report.csv")


def sales_page() -> None:
    """Render sales module."""
    render_hero("🧾 Sales Management", "Create invoices with GST, discounts, payment tracking, stock deduction, and profit.")
    products = products_df()
    available = products[(products["quantity"] > 0) & (products["status"] == "Active")] if not products.empty else pd.DataFrame()
    if available.empty:
        st.warning("No sellable products are currently in stock.")
        return
    customer_map = customer_options()
    product_map = product_options(True)
    with st.form("sales_form"):
        c1, c2, c3 = st.columns(3)
        invoice = c1.text_input("Invoice Number", value=f"INV-{datetime.now().strftime('%Y%m%d%H%M%S')}")
        customer = c1.selectbox("Customer", list(customer_map.keys()))
        product_label = c2.selectbox("Product", list(product_map.keys()))
        product = products[products["product_id"] == product_map[product_label]].iloc[0]
        quantity = c2.number_input("Quantity", min_value=1, max_value=int(product["quantity"]), value=1, step=1)
        unit_price = c2.number_input("Unit Price", min_value=0.01, value=float(product["selling_price"] or 1), step=1.0)
        gst_rate = c3.number_input("GST %", min_value=0.0, max_value=100.0, value=float(product["gst_rate"] or 0), step=0.5)
        discount = c3.number_input("Discount", min_value=0.0, value=0.0, step=1.0)
        payment_status = c3.selectbox("Payment Status", ["Paid", "Pending", "Partially Paid"])
        payment_method = c3.selectbox("Payment Method", ["Cash", "UPI", "Card", "Bank Transfer", "Credit"])
        subtotal = int(quantity) * float(unit_price)
        taxable = max(subtotal - float(discount), 0)
        gst_amount = taxable * float(gst_rate) / 100
        total = taxable + gst_amount
        profit = ((float(unit_price) - float(product["purchase_price"])) * int(quantity)) - float(discount)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Subtotal", money(subtotal))
        m2.metric("GST", money(gst_amount))
        m3.metric("Total", money(total))
        m4.metric("Profit", money(profit))
        submitted = st.form_submit_button("Create Invoice", use_container_width=True)
    if submitted:
        if discount > subtotal:
            st.error("Discount cannot exceed subtotal.")
            return
        if fetch_one("SELECT sale_id FROM sales WHERE invoice_number=?", (invoice.strip(),)):
            st.error("Invoice number already exists.")
            return
        previous = int(product["quantity"])
        new_qty = previous - int(quantity)
        with connect() as connection:
            connection.execute(
                """
                INSERT INTO sales
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    make_id(), invoice.strip(), customer_map[customer], product["product_id"], int(quantity), float(unit_price),
                    float(gst_rate), float(discount), subtotal, gst_amount, total, profit, payment_status, payment_method,
                    current_timestamp(),
                ),
            )
            connection.execute("UPDATE products SET quantity=?, updated_at=? WHERE product_id=?", (new_qty, current_timestamp(), product["product_id"]))
            connection.commit()
        add_inventory_log(product["product_id"], "Sale", -int(quantity), previous, new_qty, invoice.strip(), "Stock deducted by sale")
        clear_cache()
        st.success(f"Invoice created: {invoice}")
        st.rerun()
    history = sales_df()
    render_table(history)
    if not history.empty:
        download_csv(history, "sales_report.csv")


def reports_page() -> None:
    """Render reports and charts."""
    render_hero("📑 Reports & Charts", "Business reports, CSV downloads, and Plotly analytics for every module.")
    products = products_df()
    sales = sales_df()
    purchases = purchases_df()
    reports = {
        "Inventory Report": products.drop(columns=["category_id", "supplier_id", "image_base64"], errors="ignore"),
        "Sales Report": sales,
        "Purchase Report": purchases,
        "Profit Report": sales[["invoice_number", "created_at", "customer", "product", "quantity", "total_amount", "profit"]] if not sales.empty else pd.DataFrame(),
        "Customer Report": customers_df(),
        "Supplier Report": suppliers_df(),
        "Inventory Movement Report": logs_df(1000),
    }
    selected = st.selectbox("Report", list(reports.keys()))
    report = reports[selected]
    render_table(report, 450)
    if not report.empty:
        download_csv(report, selected.lower().replace(" ", "_") + ".csv")
    st.markdown("<div class='section-title'>Charts</div>", unsafe_allow_html=True)
    tabs = st.tabs(["Sales Trend", "Inventory Distribution", "Supplier Distribution", "Monthly Profit", "Low Stock Analysis"])
    with tabs[0]:
        if sales.empty:
            st.info("No sales data.")
        else:
            temp = sales.copy()
            temp["date"] = pd.to_datetime(temp["created_at"]).dt.date
            grouped = temp.groupby("date", as_index=False)[["total_amount", "profit"]].sum()
            fig = px.line(grouped, x="date", y=["total_amount", "profit"], markers=True)
            fig.update_layout(template="plotly_dark", height=360)
            st.plotly_chart(fig, use_container_width=True)
    with tabs[1]:
        if products.empty:
            st.info("No inventory data.")
        else:
            fig = px.treemap(products, path=["category", "name"], values="inventory_value", color="stock_status")
            fig.update_layout(template="plotly_dark", height=420)
            st.plotly_chart(fig, use_container_width=True)
    with tabs[2]:
        if products.empty:
            st.info("No supplier data.")
        else:
            grouped = products.groupby("supplier", as_index=False)["product_id"].count()
            fig = px.bar(grouped, x="supplier", y="product_id", color="supplier", labels={"product_id": "Products"})
            fig.update_layout(template="plotly_dark", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
    with tabs[3]:
        if sales.empty:
            st.info("No profit data.")
        else:
            temp = sales.copy()
            temp["month"] = pd.to_datetime(temp["created_at"]).dt.to_period("M").astype(str)
            grouped = temp.groupby("month", as_index=False)["profit"].sum()
            fig = px.bar(grouped, x="month", y="profit", color="profit", color_continuous_scale="Viridis")
            fig.update_layout(template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)
    with tabs[4]:
        low = products[products["stock_status"].isin(["Low Stock", "Out of Stock"])] if not products.empty else pd.DataFrame()
        if low.empty:
            st.success("No low-stock products.")
        else:
            fig = go.Figure()
            fig.add_bar(x=low["name"], y=low["quantity"], name="Quantity")
            fig.add_bar(x=low["name"], y=low["minimum_stock"], name="Minimum Stock")
            fig.update_layout(template="plotly_dark", barmode="group", height=380)
            st.plotly_chart(fig, use_container_width=True)


def backup_restore_page() -> None:
    """Render backup and restore tools."""
    render_hero("🛡️ Backup & Restore", "Download SQLite backups and restore a database from an uploaded backup file.")
    st.markdown("<div class='section-title'>Database Backup</div>", unsafe_allow_html=True)
    if os.path.exists(db_path()):
        with open(db_path(), "rb") as file:
            st.download_button("Download Database Backup", file.read(), f"inventory_backup_{today_string()}.sqlite3", "application/octet-stream", use_container_width=True)
    st.markdown("<div class='section-title'>Restore Database</div>", unsafe_allow_html=True)
    uploaded = st.file_uploader("Upload SQLite backup", type=["sqlite3", "db"])
    confirm = st.checkbox("I understand restore will replace the current local database.")
    if st.button("Restore Database", disabled=not uploaded or not confirm, use_container_width=True):
        backup_name = db_path() + ".before_restore"
        if os.path.exists(db_path()):
            shutil.copyfile(db_path(), backup_name)
        with open(db_path(), "wb") as output:
            output.write(uploaded.getvalue())
        clear_cache()
        st.success("Database restored. Refresh the app.")


def settings_page() -> None:
    """Render settings."""
    render_hero("⚙️ Settings", "Admin settings, session information, demo data, and database maintenance.")
    c1, c2, c3 = st.columns(3)
    c1.metric("User", st.session_state.get("username", ADMIN_USERNAME))
    c2.metric("Role", st.session_state.get("role", "admin"))
    c3.metric("Session Timeout", f"{SESSION_TIMEOUT_MINUTES} min")
    with st.expander("Add Demo Data"):
        if st.button("Create Demo Data", use_container_width=True):
            seed_demo_data()
    with st.expander("Reset Database"):
        st.warning("This deletes business records and restores the default admin password.")
        confirm = st.checkbox("Confirm database reset")
        if st.button("Reset Now", disabled=not confirm, use_container_width=True):
            reset_database()
            st.success("Database reset.")
            st.rerun()
    if st.button("Logout", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()


def seed_demo_data() -> None:
    """Insert demo data for portfolio walkthroughs."""
    if not products_df().empty:
        st.warning("Demo data is available only when products are empty.")
        return
    category_map = category_options()
    with connect() as connection:
        supplier_id = make_id()
        connection.execute(
            "INSERT OR IGNORE INTO suppliers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (supplier_id, "Apex Wholesale", "Ravi Shah", "+91 9876543210", "ravi@apex.example", "Mumbai", "27AABCA1234A1Z5", "Active", current_timestamp(), None),
        )
        customer_id = make_id()
        connection.execute(
            "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (customer_id, "Meera Nair", "+91 9000011111", "meera@example.com", "Kochi", "Active", current_timestamp(), None),
        )
        items = [
            ("SKU-1001", "89010001", "Wireless Mouse", "LogiPro", "Electronics", 450, 799, 18, 30, 8),
            ("SKU-1002", "89010002", "USB-C Hub", "PortMax", "Electronics", 900, 1499, 18, 12, 5),
            ("SKU-2001", "89020001", "Office Chair", "SeatWell", "Furniture", 3200, 5499, 18, 4, 5),
            ("SKU-3001", "89030001", "Notebook A5", "Paperly", "Stationery", 45, 90, 5, 120, 25),
        ]
        for item in items:
            product_id = make_id()
            qty = item[8]
            connection.execute(
                """
                INSERT INTO products
                (product_id, sku, barcode, name, brand, category_id, supplier_id, purchase_price, selling_price, gst_rate,
                 quantity, minimum_stock, description, status, date_added)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (product_id, item[0], item[1], item[2], item[3], category_map[item[4]], supplier_id, item[5], item[6], item[7], qty, item[9], "Demo product", "Active", current_timestamp()),
            )
            connection.execute(
                "INSERT INTO inventory_logs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (make_id(), product_id, "Demo Stock", "DEMO", qty, 0, qty, "Initial demo stock", current_timestamp()),
            )
        connection.commit()
    clear_cache()
    st.success("Demo data created.")
    st.rerun()


def reset_database() -> None:
    """Delete business data and reset admin password."""
    with connect() as connection:
        connection.executescript(
            """
            DELETE FROM sales;
            DELETE FROM purchases;
            DELETE FROM inventory_logs;
            DELETE FROM products;
            DELETE FROM suppliers;
            DELETE FROM customers;
            DELETE FROM categories;
            DELETE FROM users WHERE username <> 'admin';
            """
        )
        connection.execute("UPDATE users SET password_hash=? WHERE username=?", (hash_password(ADMIN_PASSWORD), ADMIN_USERNAME))
        connection.commit()
    clear_cache()
    init_db()


def about_page() -> None:
    """Render about page."""
    render_hero("ℹ️ About", "A portfolio-grade Streamlit inventory platform built for business demonstrations.")
    st.markdown(
        """
        <div class='glass-card' style='padding:1rem'>
        <span class='pill'>Python 3.11+</span><span class='pill'>Streamlit</span><span class='pill'>SQLite</span><span class='pill'>Plotly</span>
        <p style='margin-top:1rem;color:#9fb0ca'>
        This application demonstrates production-style CRUD workflows, authenticated access,
        stock movement automation, reporting, backup and restore, and a professional enterprise dashboard.
        </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def help_page() -> None:
    """Render help page."""
    render_hero("❓ Help", "Quick guide for running, using, and deploying the application.")
    st.markdown(
        """
        ### Run in VS Code
        ```bash
        pip install -r requirements.txt
        python -m streamlit run app.py
        ```

        ### Streamlit Cloud
        Push `app.py`, `requirements.txt`, `README.md`, `.gitignore`, and `LICENSE` to GitHub.
        Select `app.py` as the main file when creating the Streamlit app.

        ### Workflow
        1. Add categories, suppliers, and customers.
        2. Add products or import them from CSV.
        3. Record purchases to increase stock.
        4. Create sales invoices to deduct stock.
        5. Use reports and backup tools for operations.
        """
    )


def sidebar() -> str:
    """Render sidebar navigation."""
    st.sidebar.markdown("## 📦 Inventory Pro")
    st.sidebar.caption("Production Streamlit System")
    st.sidebar.markdown("---")
    pages = [
        "Dashboard", "Categories", "Products", "Suppliers", "Customers", "Purchases", "Sales",
        "Reports & Charts", "Backup & Restore", "Settings", "About", "Help",
    ]
    choice = st.sidebar.radio("Navigation", pages, label_visibility="collapsed")
    st.sidebar.markdown("---")
    kpi = business_kpis()
    st.sidebar.metric("Inventory Value", money(kpi["inventory_value"]))
    st.sidebar.metric("Monthly Revenue", money(kpi["monthly_revenue"]))
    st.sidebar.metric("Low Stock", kpi["low_stock"])
    return choice


def main() -> None:
    """Application entry point."""
    init_db()
    st.markdown(CSS, unsafe_allow_html=True)
    if not require_auth():
        return
    page = sidebar()
    try:
        if page == "Dashboard":
            dashboard_page()
        elif page == "Categories":
            category_page()
        elif page == "Products":
            products_page()
        elif page == "Suppliers":
            supplier_page()
        elif page == "Customers":
            customer_page()
        elif page == "Purchases":
            purchase_page()
        elif page == "Sales":
            sales_page()
        elif page == "Reports & Charts":
            reports_page()
        elif page == "Backup & Restore":
            backup_restore_page()
        elif page == "Settings":
            settings_page()
        elif page == "About":
            about_page()
        elif page == "Help":
            help_page()
    except Exception as exc:
        st.error("The application recovered from an unexpected error.")
        with st.expander("Technical details"):
            st.code(str(exc))


if __name__ == "__main__":
    main()
