# Smart Expense Tracker

A personal finance tracker with individual accounts, built using Flask, SQLite, HTML, CSS, JavaScript and optional Google Gemini AI.

## Features
- Register, login and logout with securely hashed passwords.
- Private per-user income, expense, transaction and budget records.
- Dashboard with total income, expenses, available balance and monthly totals.
- Category-wise spending charts and highest-spend ranking (Food, Rent, Travel, Shopping, etc.).
- Add, edit, delete, search and date-filter transactions.
- Monthly budget allocation and budget-vs-actual analysis.
- Gemini category suggestions and monthly summaries (optional).
- Download a personal TXT report.

## Run on Windows CMD
```cmd
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
set "FLASK_SECRET_KEY=replace-with-a-long-random-secret"
set "GEMINI_API_KEY=your-new-gemini-key"
python app.py
```
Open http://127.0.0.1:5000. Gemini is optional; all tracking features work without it.

## Database and security
SQLite database is created at data/expenses.db. Passwords are stored as Werkzeug password hashes, never plaintext. Each database query for personal records is scoped to the authenticated user. Use a long, stable FLASK_SECRET_KEY in production, HTTPS with COOKIE_SECURE=1, and persistent storage for data/expenses.db. Do not commit API keys or the database. Add HTTPS and CSRF protection before exposing form actions publicly; use a trusted production WSGI server (Gunicorn on Linux).

## Stack
Python, Flask, SQLite, Werkzeug, HTML5, CSS3, JavaScript, Chart.js, Google Gemini API.
