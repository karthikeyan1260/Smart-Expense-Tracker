"""Smart Expense Tracker: expense tracking, budget planning and AI insights.

Data is kept per visitor session (gr.State), so people trying the demo never
see each other's transactions. Nothing is written to disk except the TXT
report a visitor asks to download.
"""
import os
import random
import tempfile
import uuid
from datetime import date, datetime, timedelta

import gradio as gr
from google import genai

# ---------------------------------------------------------------- AI setup
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
API_KEY = os.environ.get("GEMINI_API_KEY")  # set as an environment variable on the host
client = genai.Client(api_key=API_KEY) if API_KEY else None

# --------------------------------------------------------------- constants
EXPENSE_CATEGORIES = [
    "Rent & Bills", "Food", "Travel", "Shopping", "Entertainment",
    "Healthcare", "Education", "Emergency Fund", "Other Expenses",
]
INCOME_CATEGORIES = ["Salary", "Freelancing", "Business", "Investment", "Other Income"]

DEFAULT_BUDGET = {
    "Rent & Bills": 30, "Food": 15, "Travel": 10, "Savings": 20,
    "Emergency Fund": 10, "Shopping": 5, "Entertainment": 5, "Other Expenses": 5,
}

FILTERS = ["All", "Today", "Last 7 Days", "This Month", "Last 30 Days", "Custom"]

TIPS = {
    "Saving": ["Save a portion of your income every month.", "Build an emergency savings fund.",
               "Set a specific savings goal.", "Automate your monthly savings."],
    "Budgeting": ["Track expenses regularly.", "Review your budget every month.",
                  "Avoid unnecessary purchases.", "Set spending limits for each category."],
    "Shopping": ["Compare prices before purchasing.", "Make a shopping list before buying.",
                 "Avoid impulse purchases.", "Wait before purchasing non-essential items."],
    "Food": ["Plan meals to reduce food expenses.", "Prepare meals at home when practical.",
             "Avoid unnecessary food waste.", "Plan grocery shopping."],
    "Investment": ["Learn about investment risks before investing.", "Understand your financial goals.",
                   "Avoid decisions based only on trends.", "Consider qualified financial advice."],
    "Emergency": ["Keep emergency savings separate.", "Plan for unexpected expenses.",
                  "Review your emergency fund periodically.",
                  "Avoid using emergency savings for routine purchases."],
}


def new_state():
    return {"transactions": [], "budget": {"salary": 0, "allocations": DEFAULT_BUDGET.copy()}}


def money(value):
    return f"₹{value:,.2f}"


# ------------------------------------------------------ transaction logic
def totals(records):
    income = sum(t["amount"] for t in records if t["type"] == "Income")
    expenses = sum(t["amount"] for t in records if t["type"] == "Expense")
    return income, expenses, income - expenses


def validate(tx_type, amount, category, tx_date):
    if tx_type not in ("Income", "Expense"):
        return "Invalid transaction type."
    try:
        if float(amount) <= 0:
            return "Amount must be greater than zero."
    except (ValueError, TypeError):
        return "Enter a valid numeric amount."
    valid = INCOME_CATEGORIES if tx_type == "Income" else EXPENSE_CATEGORIES
    if category not in valid:
        return "Choose a category that matches the transaction type."
    try:
        datetime.strptime(tx_date, "%Y-%m-%d")
    except (ValueError, TypeError):
        return "Date must use YYYY-MM-DD format."
    return None


def history_text(records):
    if not records:
        return "No transactions found."
    rows = sorted(records, key=lambda t: (t["date"], t["id"]), reverse=True)
    return "\n".join(
        f"ID: {t['id']}\nDate: {t['date']}\nType: {t['type']}\nCategory: {t['category']}\n"
        f"Amount: {money(t['amount'])}\nDescription: {t['description']}\n" + "-" * 40
        for t in rows
    )


def dashboard_values(state):
    records = state["transactions"]
    income, expenses, balance = totals(records)
    return money(income), money(expenses), money(balance), history_text(records)


def add_transaction(state, tx_type, amount, category, description, tx_date):
    error = validate(tx_type, amount, category, tx_date)
    if error:
        return (state, error, *dashboard_values(state))
    item = {
        "id": str(uuid.uuid4())[:8], "type": tx_type, "amount": round(float(amount), 2),
        "category": category, "description": (description or "").strip(), "date": tx_date,
    }
    state["transactions"].append(item)
    return (state, f"Added successfully. Transaction ID: {item['id']}", *dashboard_values(state))


def edit_transaction(state, tx_id, tx_type, amount, category, description, tx_date):
    tx_id = (tx_id or "").strip()
    if not tx_id:
        return state, "Enter a transaction ID."
    error = validate(tx_type, amount, category, tx_date)
    if error:
        return state, error
    for item in state["transactions"]:
        if item["id"] == tx_id:
            item.update({"type": tx_type, "amount": round(float(amount), 2), "category": category,
                         "description": (description or "").strip(), "date": tx_date})
            return state, "Transaction updated successfully."
    return state, "Transaction ID not found."


def delete_transaction(state, tx_id):
    tx_id = (tx_id or "").strip()
    if not tx_id:
        return state, "Enter a transaction ID."
    before = len(state["transactions"])
    state["transactions"] = [t for t in state["transactions"] if t["id"] != tx_id]
    if len(state["transactions"]) == before:
        return state, "Transaction ID not found."
    return state, "Transaction deleted successfully."


def filter_transactions(state, filter_type, start_date, end_date):
    today = date.today()
    if filter_type == "Today":
        start = end = today
    elif filter_type == "Last 7 Days":
        start, end = today - timedelta(days=6), today
    elif filter_type == "This Month":
        start, end = today.replace(day=1), today
    elif filter_type == "Last 30 Days":
        start, end = today - timedelta(days=29), today
    elif filter_type == "Custom":
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return "Enter valid dates in YYYY-MM-DD format.", ""
        if start > end:
            return "Start date cannot be after end date.", ""
    else:
        return "Showing all transactions.", history_text(state["transactions"])
    records = [t for t in state["transactions"]
               if start <= datetime.strptime(t["date"], "%Y-%m-%d").date() <= end]
    return f"Showing transactions from {start} to {end}.", history_text(records)


def load_sample_data(state):
    today = date.today().isoformat()
    samples = [
        ("Income", 30000, "Salary", "Monthly salary"),
        ("Expense", 9000, "Rent & Bills", "House rent"),
        ("Expense", 450, "Food", "Swiggy dinner"),
        ("Expense", 1200, "Food", "Groceries"),
        ("Expense", 180, "Travel", "Uber to office"),
        ("Expense", 2499, "Shopping", "Online shopping"),
        ("Expense", 399, "Entertainment", "Movie tickets"),
    ]
    state["transactions"] = []  # replace any earlier data so repeated clicks never duplicate
    for tx_type, amount, category, description in samples:
        state["transactions"].append({
            "id": str(uuid.uuid4())[:8], "type": tx_type, "amount": float(amount),
            "category": category, "description": description, "date": today})
    state["budget"] = {"salary": 30000, "allocations": DEFAULT_BUDGET.copy()}
    return (state, *dashboard_values(state))


# ----------------------------------------------------- budget and insights
def save_budget(state, salary, rent, food, travel, savings, emergency, shopping, entertainment, other):
    try:
        salary = float(salary)
        if salary <= 0:
            return state, "Salary must be greater than zero.", ""
        allocations = {
            "Rent & Bills": float(rent), "Food": float(food), "Travel": float(travel),
            "Savings": float(savings), "Emergency Fund": float(emergency),
            "Shopping": float(shopping), "Entertainment": float(entertainment),
            "Other Expenses": float(other),
        }
    except (ValueError, TypeError):
        return state, "Enter valid numeric values.", ""
    for category, pct in allocations.items():
        if not 0 <= pct <= 100:
            return state, f"{category}: percentage must be between 0 and 100.", ""
    total = sum(allocations.values())
    if round(total, 2) != 100:
        return state, f"Allocation totals {total}%. It must equal 100%.", ""
    state["budget"] = {"salary": salary, "allocations": allocations}
    lines = ["MONTHLY BUDGET PLAN"]
    for category, pct in allocations.items():
        lines.append(f"{category}: {pct}% = {money(salary * pct / 100)}")
    lines.append(f"Total Salary: {money(salary)}")
    return state, "Budget saved successfully.", "\n".join(lines)


def current_month_spending(state):
    month = date.today().strftime("%Y-%m")
    spent = {}
    for t in state["transactions"]:
        if t["type"] == "Expense" and t["date"][:7] == month:
            spent[t["category"]] = spent.get(t["category"], 0) + t["amount"]
    return spent


def analyze_budget(state):
    salary = state["budget"]["salary"]
    allocations = state["budget"]["allocations"]
    if salary <= 0:
        return "Set your monthly salary and save a budget first."
    spent_by = current_month_spending(state)
    lines = ["CURRENT MONTH BUDGET ANALYSIS"]
    total = 0
    for category, pct in allocations.items():
        allocated = salary * pct / 100
        spent = spent_by.get(category, 0)
        total += spent
        remaining = allocated - spent
        status = "Within Budget" if remaining >= 0 else "Budget Exceeded"
        lines.append(f"\n{category}\nAllocated: {money(allocated)}\nSpent: {money(spent)}\n"
                     f"Remaining: {money(remaining)}\nStatus: {status}")
    unbudgeted = {c: a for c, a in spent_by.items() if c not in allocations}
    for category, amount in unbudgeted.items():
        total += amount
        lines.append(f"\n{category}\nSpent: {money(amount)}\nStatus: No budget set")
    lines += ["-" * 40, f"Total Expenses: {money(total)}", f"Remaining Salary: {money(salary - total)}"]
    return "\n".join(lines)


def generate_tips(salary, expenses):
    try:
        salary, expenses = float(salary), float(expenses)
    except (ValueError, TypeError):
        return "Enter valid numeric values."
    if salary <= 0:
        return "Enter a valid monthly salary."
    if expenses < 0:
        return "Expenses cannot be negative."
    remaining = salary - expenses
    lines = ["PERSONAL FINANCIAL TIPS"]
    for category in random.sample(list(TIPS), 5):
        lines.append(f"\n{category}: {random.choice(TIPS[category])}")
    lines += ["-" * 40, f"Monthly Salary: {money(salary)}", f"Monthly Expenses: {money(expenses)}",
              f"Remaining Amount: {money(remaining)}"]
    if remaining < 0:
        lines.append("Suggestion: Expenses exceed income. Review your spending.")
    else:
        pct = remaining / salary * 100
        lines.append(f"Remaining Income: {pct:.2f}%")
        if pct < 10:
            lines.append("Suggestion: Review discretionary spending and build savings gradually.")
        elif pct < 20:
            lines.append("Suggestion: Consider increasing savings gradually.")
        else:
            lines.append("Suggestion: Continue monitoring your spending and savings.")
    return "\n".join(lines)


def category_analysis(state):
    totals_by = {}
    for t in state["transactions"]:
        if t["type"] == "Expense":
            totals_by[t["category"]] = totals_by.get(t["category"], 0) + t["amount"]
    if not totals_by:
        return "No expense records found."
    lines = ["CATEGORY EXPENSE ANALYSIS"]
    for category, amount in sorted(totals_by.items(), key=lambda p: p[1], reverse=True):
        lines.append(f"{category}: {money(amount)}")
    return "\n".join(lines)


def generate_report(state):
    records = state["transactions"]
    if not records:
        return None, "No transactions available."
    income, expenses, balance = totals(records)
    lines = [
        "SMART EXPENSE TRACKER REPORT", "=" * 45,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Total Income: {money(income)}", f"Total Expenses: {money(expenses)}",
        f"Available Balance: {money(balance)}", "=" * 45, "", history_text(records),
    ]
    handle = tempfile.NamedTemporaryFile("w", suffix=".txt", prefix="expense_report_",
                                         delete=False, encoding="utf-8")
    with handle:
        handle.write("\n".join(lines))
    return handle.name, "Report generated successfully."


# ------------------------------------------------------------- AI features
def suggest_category(description, tx_type):
    """Suggest a category for a description. Leaves the dropdown unchanged on any problem."""
    choices = INCOME_CATEGORIES if tx_type == "Income" else EXPENSE_CATEGORIES
    if client is None or not (description or "").strip():
        return gr.Dropdown()
    prompt = (f"Classify this {tx_type.lower()} into exactly one of: {', '.join(choices)}.\n"
              f"Description: {description}\nReply with the category name only.")
    try:
        reply = client.models.generate_content(model=MODEL, contents=prompt).text.strip()
    except Exception:
        return gr.Dropdown()
    return gr.Dropdown(value=reply) if reply in choices else gr.Dropdown()


def ai_monthly_summary(state):
    """Python does the maths; the model only writes the explanation."""
    if client is None:
        return "AI is not configured. Add a GEMINI_API_KEY secret to enable this feature."
    month = date.today().strftime("%Y-%m")
    items = [t for t in state["transactions"] if t["date"][:7] == month]
    expenses = [t for t in items if t["type"] == "Expense"]
    if not expenses:
        return "No expenses recorded this month yet. Add some transactions or load the sample data."
    income = sum(t["amount"] for t in items if t["type"] == "Income")
    total = sum(t["amount"] for t in expenses)
    spent = current_month_spending(state)
    salary = state["budget"]["salary"]
    allocations = state["budget"]["allocations"]
    facts = [f"Month: {month}", f"Income recorded: Rs {income:,.0f}", f"Total expenses: Rs {total:,.0f}"]
    if salary > 0:
        facts.append(f"Planned monthly salary: Rs {salary:,.0f}")
    facts.append("Spending by category (highest first):")
    for category, amount in sorted(spent.items(), key=lambda p: p[1], reverse=True):
        share = amount / total * 100
        if salary > 0 and category in allocations:
            budget = salary * allocations[category] / 100
            facts.append(f"- {category}: Rs {amount:,.0f} ({share:.0f}% of spending), budget Rs {budget:,.0f}")
        else:
            facts.append(f"- {category}: Rs {amount:,.0f} ({share:.0f}% of spending), no budget set")
    prompt = (
        "You are a friendly personal finance assistant. Using ONLY the numbers below, write a "
        "summary of at most 90 words in plain English: name the biggest spending category, "
        "mention any category over its budget, and give one practical suggestion. "
        "Do not invent numbers. Do not give investment advice. "
        "Start directly with the summary: no greeting and no closing offer.\n\n" + "\n".join(facts)
    )
    try:
        return client.models.generate_content(model=MODEL, contents=prompt).text.strip()
    except Exception:
        return "Could not generate the summary right now. Please try again in a minute."


# ---------------------------------------------------------------------- UI
def category_choices(tx_type):
    choices = INCOME_CATEGORIES if tx_type == "Income" else EXPENSE_CATEGORIES
    return gr.Dropdown(choices=choices, value=choices[0])


with gr.Blocks(title="Smart Expense Tracker") as demo:
    state = gr.State(new_state())
    gr.Markdown(
        "# 💰 Smart Expense Tracker\n"
        "Track income and expenses, plan a budget, and get AI help with categories and monthly summaries.\n\n"
        "*Demo note: your data lives only in this browser session. Click **Load sample data** on the "
        "Dashboard to try everything quickly.*"
    )

    with gr.Tab("Dashboard"):
        with gr.Row():
            income_out = gr.Textbox(label="Total Income", interactive=False)
            expense_out = gr.Textbox(label="Total Expenses", interactive=False)
            balance_out = gr.Textbox(label="Balance", interactive=False)
        history_out = gr.Textbox(label="Transaction History", lines=15, interactive=False)
        with gr.Row():
            gr.Button("Refresh Dashboard").click(
                dashboard_values, inputs=state, outputs=[income_out, expense_out, balance_out, history_out])
            gr.Button("Load sample data", variant="primary").click(
                load_sample_data, inputs=state,
                outputs=[state, income_out, expense_out, balance_out, history_out])

    with gr.Tab("Add Transaction"):
        tx_type = gr.Radio(["Income", "Expense"], value="Expense", label="Type")
        tx_amount = gr.Number(label="Amount", precision=2)
        tx_category = gr.Dropdown(EXPENSE_CATEGORIES, value="Food", label="Category")
        tx_description = gr.Textbox(label="Description (e.g. Swiggy dinner)")
        suggest_btn = gr.Button("✨ Suggest category with AI")
        tx_date = gr.Textbox(label="Date (YYYY-MM-DD)", value=date.today().isoformat())
        tx_message = gr.Textbox(label="Result", interactive=False)
        tx_type.change(category_choices, inputs=tx_type, outputs=tx_category)
        suggest_btn.click(suggest_category, inputs=[tx_description, tx_type], outputs=tx_category)
        gr.Button("Add Transaction", variant="primary").click(
            add_transaction,
            inputs=[state, tx_type, tx_amount, tx_category, tx_description, tx_date],
            outputs=[state, tx_message, income_out, expense_out, balance_out, history_out])

    with gr.Tab("Transaction History"):
        date_filter = gr.Dropdown(FILTERS, value="All", label="Date Filter")
        custom_start = gr.Textbox(label="Start Date (YYYY-MM-DD)")
        custom_end = gr.Textbox(label="End Date (YYYY-MM-DD)")
        filter_message = gr.Textbox(label="Filter Status", interactive=False)
        filtered_out = gr.Textbox(label="Filtered Transactions", lines=20, interactive=False)
        gr.Button("Apply Filter").click(
            filter_transactions, inputs=[state, date_filter, custom_start, custom_end],
            outputs=[filter_message, filtered_out])

    with gr.Tab("Edit Transaction"):
        edit_id = gr.Textbox(label="Transaction ID")
        edit_type = gr.Radio(["Income", "Expense"], value="Expense", label="Type")
        edit_amount = gr.Number(label="New Amount", precision=2)
        edit_category = gr.Dropdown(EXPENSE_CATEGORIES, value="Food", label="Category")
        edit_description = gr.Textbox(label="New Description")
        edit_date = gr.Textbox(label="New Date (YYYY-MM-DD)", value=date.today().isoformat())
        edit_result = gr.Textbox(label="Result", interactive=False)
        edit_type.change(category_choices, inputs=edit_type, outputs=edit_category)
        gr.Button("Update Transaction").click(
            edit_transaction,
            inputs=[state, edit_id, edit_type, edit_amount, edit_category, edit_description, edit_date],
            outputs=[state, edit_result])

    with gr.Tab("Delete Transaction"):
        delete_id = gr.Textbox(label="Transaction ID")
        delete_result = gr.Textbox(label="Result", interactive=False)
        gr.Button("Delete Transaction", variant="stop").click(
            delete_transaction, inputs=[state, delete_id], outputs=[state, delete_result])

    with gr.Tab("Budget Planning"):
        salary_input = gr.Number(label="Monthly Salary", value=30000, precision=2)
        with gr.Row():
            rent = gr.Number(label="Rent & Bills (%)", value=30)
            food = gr.Number(label="Food (%)", value=15)
            travel = gr.Number(label="Travel (%)", value=10)
        with gr.Row():
            savings = gr.Number(label="Savings (%)", value=20)
            emergency = gr.Number(label="Emergency Fund (%)", value=10)
        with gr.Row():
            shopping = gr.Number(label="Shopping (%)", value=5)
            entertainment = gr.Number(label="Entertainment (%)", value=5)
            other = gr.Number(label="Other Expenses (%)", value=5)
        budget_status = gr.Textbox(label="Status", interactive=False)
        budget_plan_out = gr.Textbox(label="Budget Plan", lines=12, interactive=False)
        gr.Button("Save Budget Plan", variant="primary").click(
            save_budget,
            inputs=[state, salary_input, rent, food, travel, savings, emergency, shopping, entertainment, other],
            outputs=[state, budget_status, budget_plan_out])

    with gr.Tab("Budget Analysis"):
        analysis_out = gr.Textbox(label="Current Month Analysis", lines=22, interactive=False)
        gr.Button("Analyze Budget").click(analyze_budget, inputs=state, outputs=analysis_out)

    with gr.Tab("Financial Tips"):
        tips_salary = gr.Number(label="Monthly Salary", value=30000)
        tips_expenses = gr.Number(label="Monthly Expenses", value=15000)
        tips_out = gr.Textbox(label="Financial Tips", lines=18, interactive=False)
        gr.Button("Generate Tips", variant="primary").click(
            generate_tips, inputs=[tips_salary, tips_expenses], outputs=tips_out)

    with gr.Tab("Category Analysis"):
        category_out = gr.Textbox(label="Expense by Category", lines=12, interactive=False)
        gr.Button("Analyze Categories").click(category_analysis, inputs=state, outputs=category_out)

    with gr.Tab("✨ AI Summary"):
        gr.Markdown("Python calculates this month's totals and budget comparison. "
                    "The AI model only writes the plain-English explanation.")
        ai_out = gr.Textbox(label="AI Monthly Summary", lines=8, interactive=False)
        gr.Button("Generate AI Summary", variant="primary").click(
            ai_monthly_summary, inputs=state, outputs=ai_out)

    with gr.Tab("Reports"):
        report_file = gr.File(label="Download TXT Report")
        report_status = gr.Textbox(label="Report Status", interactive=False)
        gr.Button("Generate Report", variant="primary").click(
            generate_report, inputs=state, outputs=[report_file, report_status])

if __name__ == "__main__":
    # Hosts such as Render provide the port in the PORT environment variable.
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))
