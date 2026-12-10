import io, json, os, secrets, sqlite3, uuid
from datetime import date, datetime, timedelta
from functools import wraps
from flask import Flask, g, jsonify, render_template, request, redirect, url_for, session, send_file, flash
from werkzeug.security import generate_password_hash, check_password_hash
try:
    from google import genai
except ImportError:
    genai=None

BASE=os.path.abspath(os.path.dirname(__file__))
os.makedirs(os.path.join(BASE,"data"),exist_ok=True)
DB=os.path.join(BASE,"data","expenses.db")
app=Flask(__name__)
app.secret_key=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",
 SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE","0")=="1",PERMANENT_SESSION_LIFETIME=timedelta(days=7))
EXPENSE_CATEGORIES=["Rent & Bills","Food","Travel","Shopping","Entertainment","Healthcare","Education","Emergency Fund","Other Expenses"]
INCOME_CATEGORIES=["Salary","Freelancing","Business","Investment","Other Income"]
BUDGET_CATEGORIES=["Rent & Bills","Food","Travel","Savings","Emergency Fund","Shopping","Entertainment","Other Expenses"]
DEFAULT_BUDGET={"Rent & Bills":30,"Food":15,"Travel":10,"Savings":20,"Emergency Fund":10,"Shopping":5,"Entertainment":5,"Other Expenses":5}

def connect():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
def init_db():
 c=connect()
 c.executescript("""
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS transactions(id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,type TEXT NOT NULL CHECK(type IN ('Income','Expense')),amount REAL NOT NULL CHECK(amount>0),category TEXT NOT NULL,description TEXT DEFAULT '',date TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE INDEX IF NOT EXISTS idx_tx_user_date ON transactions(user_id,date);
 CREATE TABLE IF NOT EXISTS budgets(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,salary REAL NOT NULL,allocations TEXT NOT NULL);
 """); c.commit(); c.close()
def db():
 if "db" not in g: g.db=connect()
 return g.db
@app.teardown_appcontext
def close_db(_):
 c=g.pop("db",None)
 if c: c.close()
def logged_in(fn):
 @wraps(fn)
 def wrapped(*a,**kw):
  if not session.get("user_id"):
   if request.path.startswith("/api/"): return jsonify(ok=False,message="Please log in to continue."),401
   return redirect(url_for("login"))
  return fn(*a,**kw)
 return wrapped
def current_user():
 return db().execute("SELECT id,name,email FROM users WHERE id=?",(session.get("user_id"),)).fetchone()
def rows():
 return [dict(x) for x in db().execute("SELECT id,type,amount,category,description,date FROM transactions WHERE user_id=? ORDER BY date DESC,created_at DESC",(session["user_id"],)).fetchall()]
def money(v): return "₹{:,.2f}".format(float(v))
def totals(items):
 inc=sum(x["amount"] for x in items if x["type"]=="Income")
 exp=sum(x["amount"] for x in items if x["type"]=="Expense")
 return round(inc,2),round(exp,2),round(inc-exp,2)
def get_budget():
 x=db().execute("SELECT salary,allocations FROM budgets WHERE user_id=?",(session["user_id"],)).fetchone()
 return {"salary":float(x["salary"]),"allocations":json.loads(x["allocations"])} if x else {"salary":0,"allocations":DEFAULT_BUDGET.copy()}
def valid_tx(d):
 typ=d.get("type"); cats=INCOME_CATEGORIES if typ=="Income" else EXPENSE_CATEGORIES
 try: amount=float(d.get("amount"))
 except (TypeError,ValueError): return None,"Enter a valid amount."
 if typ not in ("Income","Expense") or amount<=0: return None,"Choose a valid type and amount greater than zero."
 if d.get("category") not in cats: return None,"Choose a valid category."
 try: datetime.strptime(d.get("date",""),"%Y-%m-%d")
 except (ValueError,TypeError): return None,"Enter a valid date."
 return {"type":typ,"amount":round(amount,2),"category":d["category"],"description":str(d.get("description") or "").strip()[:250],"date":d["date"]},None

@app.get("/")
def home(): return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))
@app.route("/register",methods=["GET","POST"])
def register():
 if session.get("user_id"): return redirect(url_for("dashboard"))
 if request.method=="POST":
  name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); pw=request.form.get("password","")
  if len(name)<2 or len(name)>80: flash("Enter a name between 2 and 80 characters.","error")
  elif "@" not in email or len(email)>254: flash("Enter a valid email address.","error")
  elif len(pw)<10: flash("Use a password with at least 10 characters.","error")
  else:
   try:
    cur=db().execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",(name,email,generate_password_hash(pw))); db().commit()
    session.clear(); session["user_id"]=cur.lastrowid; session.permanent=True
    return redirect(url_for("dashboard"))
   except sqlite3.IntegrityError: flash("An account with that email already exists.","error")
 return render_template("auth.html",mode="register")
@app.route("/login",methods=["GET","POST"])
def login():
 if session.get("user_id"): return redirect(url_for("dashboard"))
 if request.method=="POST":
  email=request.form.get("email","").strip().lower(); pw=request.form.get("password","")
  u=db().execute("SELECT id,password_hash FROM users WHERE email=?",(email,)).fetchone()
  if u and check_password_hash(u["password_hash"],pw):
   session.clear(); session["user_id"]=u["id"]; session.permanent=True
   return redirect(url_for("dashboard"))
  flash("Email or password is incorrect.","error")
 return render_template("auth.html",mode="login")
@app.post("/logout")
@logged_in
def logout(): session.clear(); return redirect(url_for("login"))
@app.get("/dashboard")
@logged_in
def dashboard(): return render_template("index.html",user=current_user(),today=date.today().isoformat(),expense_categories=EXPENSE_CATEGORIES,income_categories=INCOME_CATEGORIES)
@app.get("/api/dashboard")
@logged_in
def api_dashboard():
 allrows=rows(); inc,exp,bal=totals(allrows); month=date.today().strftime("%Y-%m")
 mi,me,_=totals([x for x in allrows if x["date"].startswith(month)])
 return jsonify(ok=True,name=current_user()["name"],income=inc,expenses=exp,balance=bal,month_income=mi,month_expenses=me,transactions=allrows[:7],transaction_count=len(allrows),budget=get_budget())
@app.get("/api/transactions")
@logged_in
def list_transactions():
 items=rows(); f=request.args.get("filter","All"); today=date.today()
 if f=="Today": start=end=today
 elif f=="Last 7 Days": start,end=today-timedelta(days=6),today
 elif f=="This Month": start,end=today.replace(day=1),today
 elif f=="Last 30 Days": start,end=today-timedelta(days=29),today
 elif f=="Custom":
  try: start=date.fromisoformat(request.args["start"]); end=date.fromisoformat(request.args["end"])
  except (KeyError,ValueError): return jsonify(ok=False,message="Choose valid custom dates."),400
  if start>end: return jsonify(ok=False,message="Start date must be before end date."),400
 else: return jsonify(ok=True,transactions=items)
 return jsonify(ok=True,transactions=[x for x in items if start<=date.fromisoformat(x["date"])<=end])
@app.post("/api/transactions")
@logged_in
def add_tx():
 d,e=valid_tx(request.get_json(silent=True) or {})
 if e:return jsonify(ok=False,message=e),400
 tid=str(uuid.uuid4())[:12]
 db().execute("INSERT INTO transactions(id,user_id,type,amount,category,description,date) VALUES(?,?,?,?,?,?,?)",(tid,session["user_id"],d["type"],d["amount"],d["category"],d["description"],d["date"]));db().commit()
 return jsonify(ok=True,message="Transaction saved.",id=tid)
@app.put("/api/transactions/<tid>")
@logged_in
def edit_tx(tid):
 d,e=valid_tx(request.get_json(silent=True) or {})
 if e:return jsonify(ok=False,message=e),400
 cur=db().execute("UPDATE transactions SET type=?,amount=?,category=?,description=?,date=? WHERE id=? AND user_id=?",(d["type"],d["amount"],d["category"],d["description"],d["date"],tid,session["user_id"]));db().commit()
 if not cur.rowcount:return jsonify(ok=False,message="Transaction not found."),404
 return jsonify(ok=True,message="Transaction updated.")
@app.delete("/api/transactions/<tid>")
@logged_in
def delete_tx(tid):
 cur=db().execute("DELETE FROM transactions WHERE id=? AND user_id=?",(tid,session["user_id"]));db().commit()
 if not cur.rowcount:return jsonify(ok=False,message="Transaction not found."),404
 return jsonify(ok=True,message="Transaction deleted.")
@app.get("/api/category-analysis")
@logged_in
def category_analysis():
 agg={}
 for x in rows():
  if x["type"]=="Expense":agg[x["category"]]=agg.get(x["category"],0)+x["amount"]
 return jsonify(ok=True,items=[{"category":k,"amount":v} for k,v in sorted(agg.items(),key=lambda z:z[1],reverse=True)])
@app.get("/api/budget")
@logged_in
def budget_get():return jsonify(ok=True,budget=get_budget())
@app.post("/api/budget")
@logged_in
def budget_save():
 d=request.get_json(silent=True) or {}
 try: salary=float(d.get("salary")); a={k:float(v) for k,v in d.get("allocations",{}).items()}
 except (TypeError,ValueError):return jsonify(ok=False,message="Enter valid budget numbers."),400
 if salary<=0 or set(a)!=set(DEFAULT_BUDGET) or any(v<0 or v>100 for v in a.values()) or round(sum(a.values()),2)!=100:
  return jsonify(ok=False,message="Salary must be positive and all allocations must total exactly 100%."),400
 db().execute("INSERT INTO budgets(user_id,salary,allocations) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET salary=excluded.salary,allocations=excluded.allocations",(session["user_id"],salary,json.dumps(a)));db().commit()
 return jsonify(ok=True,message="Budget saved.")
@app.get("/api/budget-analysis")
@logged_in
def budget_analysis():
 b=get_budget()
 if not b["salary"]:return jsonify(ok=True,message="Set your monthly salary and save a budget first.",items=[])
 spent={}; month=date.today().strftime("%Y-%m")
 for x in rows():
  if x["type"]=="Expense" and x["date"].startswith(month):spent[x["category"]]=spent.get(x["category"],0)+x["amount"]
 out=[]
 for cat,pct in b["allocations"].items():
  allocated=b["salary"]*pct/100; amount=spent.get(cat,0)
  out.append({"category":cat,"allocated":allocated,"spent":amount,"remaining":allocated-amount,"status":"Within budget" if amount<=allocated else "Over budget"})
 return jsonify(ok=True,items=out,total_expenses=sum(spent.values()),remaining_salary=b["salary"]-sum(spent.values()))
@app.post("/api/tips")
@logged_in
def tips():
 d=request.get_json(silent=True) or {}; spent={}
 for x in rows():
  if x["type"]=="Expense" and x["date"].startswith(date.today().strftime("%Y-%m")):spent[x["category"]]=spent.get(x["category"],0)+x["amount"]
 return jsonify(ok=True,items=[{"category":k,"amount":v} for k,v in sorted(spent.items(),key=lambda z:z[1],reverse=True)])
@app.post("/api/ai/suggest-category")
@logged_in
def ai_category():
 d=request.get_json(silent=True) or {}; typ=d.get("type"); desc=str(d.get("description") or "").strip()
 cats=INCOME_CATEGORIES if typ=="Income" else EXPENSE_CATEGORIES
 if typ not in ("Income","Expense") or not desc:return jsonify(ok=False,message="Enter a description and transaction type."),400
 key=os.environ.get("GEMINI_API_KEY")
 if not key or genai is None:return jsonify(ok=False,message="Gemini is not configured on the server."),503
 try:
  client=genai.Client(api_key=key); model=os.environ.get("GEMINI_MODEL","gemini-3.5-flash-lite")
  answer=client.models.generate_content(model=model,contents="Choose exactly one category from "+", ".join(cats)+". Description: "+desc).text.strip()
  if answer not in cats:return jsonify(ok=False,message="AI suggestion was not a recognised category."),502
  return jsonify(ok=True,category=answer)
 except Exception:return jsonify(ok=False,message="Gemini request failed. Try again."),502
@app.post("/api/ai/monthly-summary")
@logged_in
def ai_summary():
 key=os.environ.get("GEMINI_API_KEY")
 if not key or genai is None:return jsonify(ok=False,message="Gemini is not configured on the server."),503
 month=date.today().strftime("%Y-%m"); items=[x for x in rows() if x["date"].startswith(month)]
 inc,exp,_=totals(items); cats={}
 for x in items:
  if x["type"]=="Expense":cats[x["category"]]=cats.get(x["category"],0)+x["amount"]
 facts="Income: "+money(inc)+"; Expenses: "+money(exp)+"; Spending: "+json.dumps(cats)
 try:
  c=genai.Client(api_key=key); result=c.models.generate_content(model=os.environ.get("GEMINI_MODEL","gemini-3.5-flash-lite"),contents="Summarise these personal finance figures in under 90 words. Identify largest category and one practical saving idea. Do not invent figures: "+facts).text.strip()
  return jsonify(ok=True,summary=result)
 except Exception:return jsonify(ok=False,message="Gemini summary failed. Try again."),502
@app.get("/api/report")
@logged_in
def report():
 items=rows()
 if not items:return jsonify(ok=False,message="No transactions to export."),400
 inc,exp,bal=totals(items); lines=["SMART EXPENSE TRACKER REPORT","Generated: "+datetime.now().isoformat(),"Income: "+money(inc),"Expenses: "+money(exp),"Balance: "+money(bal),"","TRANSACTIONS"]
 for x in items:lines.append(f'{x["date"]} | {x["type"]} | {x["category"]} | {money(x["amount"])} | {x["description"]}')
 return send_file(io.BytesIO("\n".join(lines).encode()),mimetype="text/plain",as_attachment=True,download_name="expense-report.txt")
@app.get("/health")
def health():return jsonify(status="ok")
init_db()
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=os.environ.get("FLASK_DEBUG")=="1")
