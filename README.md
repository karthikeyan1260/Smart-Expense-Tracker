---
title: Smart Expense Tracker
emoji: 💰
colorFrom: indigo
colorTo: blue
sdk: gradio
app_file: app.py
pinned: false
---

# 💰 Smart Expense Tracker

A personal finance web app that tracks income and expenses, plans monthly budgets, and uses an LLM (Google Gemini) to suggest categories and write plain-English monthly summaries.

**Live demo:** _add your Hugging Face Space link here_

## Features

**Expense and income management**
- Add, edit and delete transactions with input validation
- Filter by date (today, last 7 days, this month, last 30 days, custom range)
- Dashboard with total income, expenses and balance

**Budget planning and insights**
- Allocate a monthly salary across categories (must total 100%)
- Compare budget with actual spending for the current month
- Category-wise expense analysis and financial tips
- Download a TXT report

**AI features (Gemini)**
- **Suggest category with AI:** type a description such as "Swiggy dinner" and the model picks the matching category. The reply is checked against the allowed list, and the app falls back safely if the API fails.
- **AI monthly summary:** Python calculates the totals and budget comparison, and the model only writes the explanation, so the numbers are never made up.

## How it works

1. The user adds transactions, which are kept per session in `gr.State`.
2. Python handles validation, totals, filtering and budget maths.
3. For the AI features, a short prompt with the relevant facts is sent to the Gemini API.
4. The model's output is validated before it is shown or applied.

## Tech stack

Python, Gradio, Google Gemini API (`google-genai`), object-oriented design in the original notebook version.

## Run locally

```bash
git clone https://github.com/karthikeyan1260/Smart-Expense-Tracker.git
cd Smart-Expense-Tracker
pip install -r requirements.txt
export GEMINI_API_KEY="your-key"   # Windows PowerShell: $env:GEMINI_API_KEY="your-key"
python app.py
```

Without an API key the app still works. Only the two AI features are disabled.

## Notes

- Data is stored per browser session and is not saved permanently, so the public demo never mixes visitors' data.
- The model name can be changed with the `GEMINI_MODEL` environment variable.

## Future improvements

- Database storage and user login
- Interactive charts
- Recurring transactions
- CSV and Excel export

## Author

Karthikeyan, [GitHub](https://github.com/karthikeyan1260) · [LinkedIn](https://www.linkedin.com/in/karthikeyans12)
