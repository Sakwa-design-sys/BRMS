# Green Star Bar Management System

A deployable Flask + PostgreSQL bar POS and inventory system for Green Star Systems.

## Included
- Login and staff roles
- POS sales
- Automatic stock reduction on completed sales
- Purchases that increase stock
- Stock adjustments/wastage ledger
- Product and category management
- Suppliers
- Expenses
- Daily dashboard
- Date-range sales/profit reports
- Cash/M-Pesa/Card/Bank/Credit payment recording
- Render deployment configuration
- SQLite fallback for local development; PostgreSQL is used on Render

## Deploy on Render with GitHub

1. Create a GitHub repository, for example `green-star-bar-management`.
2. Upload all files in this folder to the repository and push to GitHub.
3. In Render, choose **New + → Blueprint** and select the GitHub repository.
4. Render will read `render.yaml` and create the web service and PostgreSQL database.
5. Set the `ADMIN_PASSWORD` secret when Render asks for it. Use a strong password.
6. Deploy.
7. Open the generated Render URL and sign in with username `admin` and the password you set in `ADMIN_PASSWORD`.

## Local run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set ADMIN_PASSWORD=ChangeMe123!
python app.py
```

Open http://127.0.0.1:5000

## Important production note
Render's web service filesystem is not intended as the permanent database. The supplied `render.yaml` therefore creates a PostgreSQL database and connects the app to it using `DATABASE_URL`. Do not remove that database if you need your sales and inventory history preserved.

## Core accounting logic

`STOCK_MOVEMENTS` is the inventory ledger. Purchases add stock, sales subtract stock, and adjustments can add or subtract stock. Each sale item stores the cost price at the time of sale, so historical gross profit remains correct when purchase prices change.

Gross profit = sales revenue - cost of goods sold.

Net profit = gross profit - recorded expenses.
