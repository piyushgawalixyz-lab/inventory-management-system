# Inventory Management System

A production-style Inventory Management System built with Python, Streamlit, SQLite, pandas, and Plotly.

## Features

- Secure admin login with SHA-256 password hashing
- Session timeout and protected dashboard access
- SQLite database creation, migrations, foreign keys, and indexes
- Category, product, supplier, customer, purchase, and sales modules
- Product SKU, barcode, GST, margin, image upload, CSV import, and CSV export
- Automatic stock updates for purchases and sales
- Inventory movement logs and recent activity tracking
- Dashboard KPIs, Plotly charts, low-stock alerts, and business reports
- Database backup and restore from the Streamlit UI
- Streamlit Community Cloud ready

## Login

Default admin:

```text
Username: admin
Password: admin123
```

## Run Locally

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

or

```bash
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Push this folder to GitHub.
2. Open Streamlit Community Cloud.
3. Create a new app from your GitHub repository.
4. Set the main file path to `app.py`.
5. Deploy.

## Project Structure

```text
Inventory-Management-System/
app.py
requirements.txt
README.md
.gitignore
LICENSE
```

The SQLite database is created automatically on first run. Do not commit local `.db` files unless you intentionally want to ship sample data.
