import os
import sqlite3
import csv
import io
import traceback
import requests
from datetime import datetime
from flask import Flask, request, jsonify, Response, session, redirect
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from ai_agent import analyze_receipt, customer_support_reply, parse_voice_command, generate_ceo_briefing

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "velostaff_pro.db")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "velostaff-pro-secret-2026")
CORS(app)

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, business_name TEXT, email TEXT UNIQUE, password_hash TEXT, business_info TEXT, telegram_token TEXT)")
    try:
        c.execute("ALTER TABLE users ADD COLUMN telegram_token TEXT")
    except Exception:
        pass
    c.execute("CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, date TEXT, description TEXT, category TEXT, amount REAL, currency TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, customer_name TEXT, phone TEXT, items TEXT, created_at TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS debts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, customer_name TEXT, phone TEXT, amount REAL, due_date TEXT, status TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, item_name TEXT, quantity INTEGER, min_alert INTEGER, demand_count INTEGER DEFAULT 0)")
    conn.commit()
    conn.close()

init_db()

@app.route("/app.js", methods=["GET"])
def serve_app_js():
    with open(os.path.join(BASE_DIR, "app.js"), "r", encoding="utf-8") as f:
        return Response(f.read(), mimetype="application/javascript")

@app.route("/manifest.json", methods=["GET"])
def pwa_manifest():
    return jsonify({
        "name": "VeloStaff AI Business Co-Pilot",
        "short_name": "VeloStaff",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#090d16",
        "theme_color": "#10b981",
        "icons": [{"src": "https://flaticon.com", "sizes": "512x512", "type": "image/png"}]
    })

@app.route("/", methods=["GET"])
def home():
    if "user_id" not in session:
        with open(os.path.join(BASE_DIR, "auth.html"), "r", encoding="utf-8") as f:
            return f.read()
    with open(os.path.join(BASE_DIR, "dashboard.html"), "r", encoding="utf-8") as f:
        return f.read()

@app.route("/shop/<int:shop_id>", methods=["GET"])
def public_shop(shop_id):
    with open(os.path.join(BASE_DIR, "shop.html"), "r", encoding="utf-8") as f:
        return f.read()

@app.route("/api/shop/<int:shop_id>", methods=["GET"])
def get_shop_info(shop_id):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT business_name, business_info FROM users WHERE id = ?", (shop_id,))
    user = c.fetchone()
    conn.close()
    if user:
        return jsonify({"status": "success", "business_name": user["business_name"], "business_info": user["business_info"]})
    return jsonify({"status": "error"}), 404

@app.route("/api/shop/<int:shop_id>/chat", methods=["POST"])
def shop_chat(shop_id):
    data = request.json
    msg = data.get("message", "")
    lang = data.get("lang", "auto")
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("UPDATE inventory SET demand_count = demand_count + 1 WHERE user_id = ? AND LOWER(?) LIKE '%' || LOWER(item_name) || '%'", (shop_id, msg))
    conn.commit()
    c.execute("SELECT business_name, business_info FROM users WHERE id = ?", (shop_id,))
    user = c.fetchone()
    conn.close()
    if not user:
        return jsonify({"reply": "Store not found."}), 404
    biz_context = f"Business Name: {user['business_name']}. Details: {user['business_info'] or 'General Store'}"
    reply = customer_support_reply(msg, biz_context, lang)
    return jsonify({"reply": reply})

@app.route("/api/shop/<int:shop_id>/order", methods=["POST"])
def shop_order(shop_id):
    data = request.json
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    items_ordered = data.get("items", "")
    q = "INSERT INTO orders (user_id, customer_name, phone, items, created_at) VALUES (?, ?, ?, ?, ?)"
    c.execute(q, (shop_id, data.get("customer_name"), data.get("phone"), items_ordered, now))
    c.execute("UPDATE inventory SET quantity = MAX(0, quantity - 1), demand_count = demand_count + 2 WHERE user_id = ? AND LOWER(?) LIKE '%' || LOWER(item_name) || '%'", (shop_id, items_ordered))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route("/api/connect-telegram", methods=["POST"])
def connect_telegram():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    token = request.json.get("telegram_token", "").strip()
    if not token:
        return jsonify({"status": "error", "message": "Telegram Bot Token galchi!"})
    webhook_url = f"{request.host_url.rstrip('/')}/telegram-webhook/{session['user_id']}"
    try:
        tg_url = f"https://telegram.org{token}/setWebhook"
        tg_res = requests.get(tg_url, params={"url": webhook_url}, timeout=10).json()
        if not tg_res.get("ok"):
            return jsonify({"status": "error", "message": "Token sirrii miti: " + tg_res.get("description", "")})
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("UPDATE users SET telegram_token = ? WHERE id = ?", (token, session["user_id"]))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Telegram Bot keessan VeloStaff AI waliin milkaa'inaan wal-hidheera!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})
@app.route("/telegram-webhook/<int:shop_id>", methods=["POST"])
def telegram_webhook(shop_id):
    update = request.json or {}
    message = update.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "")
    if not chat_id or not text:
        return jsonify({"ok": True})
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("UPDATE inventory SET demand_count = demand_count + 1 WHERE user_id = ? AND LOWER(?) LIKE '%' || LOWER(item_name) || '%'", (shop_id, text))
    conn.commit()
    c.execute("SELECT business_name, business_info, telegram_token FROM users WHERE id = ?", (shop_id,))
    user = c.fetchone()
    conn.close()
    if user and user["telegram_token"]:
        biz_context = f"Business Name: {user['business_name']}. Details: {user['business_info'] or 'General Store'}"
        reply = customer_support_reply(text, biz_context, "auto")
        send_url = f"https://telegram.org{user['telegram_token']}/sendMessage"
        requests.post(send_url, json={"chat_id": chat_id, "text": reply})
    return jsonify({"ok": True})

@app.route("/api/signup", methods=["POST"])
def signup():
    data = request.json
    business_name = data.get("business_name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        q = "INSERT INTO users (business_name, email, password_hash, business_info, telegram_token) VALUES (?, ?, ?, ?, ?)"
        c.execute(q, (business_name, email, generate_password_hash(password), "", ""))
        user_id = c.lastrowid
        conn.commit()
        conn.close()
        session["user_id"] = user_id
        session["business_name"] = business_name
        return jsonify({"status": "success"})
    except sqlite3.IntegrityError:
        return jsonify({"status": "error", "message": "Email kun duraan galmaa'eera!"})

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email = ?", (email,))
    user = c.fetchone()
    conn.close()
    if user and check_password_hash(user["password_hash"], password):
        session["user_id"] = user["id"]
        session["business_name"] = user["business_name"]
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Email ykn Jecha icciitii dogoggorteetta!"})

@app.route("/api/save-business-info", methods=["POST"])
def save_biz_info():
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    info = request.json.get("business_info", "")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE users SET business_info = ? WHERE id = ?", (info, session["user_id"]))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route("/api/add-inventory", methods=["POST"])
def add_inventory():
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    d = request.json
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    q = "INSERT INTO inventory (user_id, item_name, quantity, min_alert, demand_count) VALUES (?, ?, ?, ?, 0)"
    c.execute(q, (session["user_id"], d.get("item_name"), int(d.get("quantity", 0)), int(d.get("min_alert", 3))))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route("/api/restock-inventory/<int:item_id>", methods=["POST"])
def restock_inventory(item_id):
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    add_qty = int(request.json.get("add_qty", 10))
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE inventory SET quantity = quantity + ? WHERE id = ? AND user_id = ?", (add_qty, item_id, session["user_id"]))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route("/api/voice-command", methods=["POST"])
def voice_command():
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    try:
        spoken = request.json.get("text", "")
        parsed = parse_voice_command(spoken)
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        today = datetime.now().strftime("%Y-%m-%d")
        sql_tx = "INSERT INTO transactions (user_id, date, description, category, amount, currency) VALUES (?, ?, ?, ?, ?, ?)"
        for tx in parsed.get("transactions") or []:
            amt = float(tx.get("amount", 0))
            if amt > 0:
                c.execute(sql_tx, (session["user_id"], today, tx.get("description", "Voice Entry"), tx.get("category", "Sales"), amt, "ETB"))
        sql_debt = "INSERT INTO debts (user_id, customer_name, phone, amount, due_date, status) VALUES (?, ?, ?, ?, ?, ?)"
        for db in parsed.get("debts") or []:
            amt = float(db.get("amount", 0))
            if amt > 0:
                c.execute(sql_debt, (session["user_id"], db.get("customer_name", "Customer"), db.get("phone", ""), amt, db.get("due_date", "Soon"), "Unpaid"))
        conn.commit()
        conn.close()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/add-debt", methods=["POST"])
def add_debt():
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    d = request.json
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    q = "INSERT INTO debts (user_id, customer_name, phone, amount, due_date, status) VALUES (?, ?, ?, ?, ?, ?)"
    c.execute(q, (session["user_id"], d.get("customer_name"), d.get("phone"), float(d.get("amount", 0)), d.get("due_date"), "Unpaid"))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route("/api/mark-debt-paid/<int:debt_id>", methods=["POST"])
def mark_debt_paid(debt_id):
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM debts WHERE id = ? AND user_id = ?", (debt_id, session["user_id"]))
    debt = c.fetchone()
    if debt and debt["status"] == "Unpaid":
        c.execute("UPDATE debts SET status = 'Paid' WHERE id = ?", (debt_id,))
        today = datetime.now().strftime("%Y-%m-%d")
        q = "INSERT INTO transactions (user_id, date, description, category, amount, currency) VALUES (?, ?, ?, ?, ?, ?)"
        c.execute(q, (session["user_id"], today, f"Asbee/Debt Paid: {debt['customer_name']}", "Sales", debt["amount"], "ETB"))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route("/api/ceo-briefing", methods=["GET"])
def ceo_briefing():
    if "user_id" not in session:
        return jsonify({"status": "error"}), 401
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT SUM(amount) FROM transactions WHERE user_id = ? AND category = 'Sales'", (session["user_id"],))
    sales = c.fetchone()[0] or 0.0
    c.execute("SELECT SUM(amount) FROM transactions WHERE user_id = ? AND category != 'Sales'", (session["user_id"],))
    expenses = c.fetchone()[0] or 0.0
    c.execute("SELECT SUM(amount) FROM debts WHERE user_id = ? AND status = 'Unpaid'", (session["user_id"],))
    total_debt = c.fetchone()[0] or 0.0
    c.execute("SELECT COUNT(*) FROM orders WHERE user_id = ?", (session["user_id"],))
    orders_count = c.fetchone()[0] or 0
    conn.close()
    briefing = generate_ceo_briefing(sales, expenses, total_debt, orders_count)
    return jsonify({"status": "success", "briefing": briefing})

@app.route("/logout", methods=["GET"])
def logout():
    session.clear()
    return redirect("/")

@app.route("/transactions", methods=["GET"])
def get_transactions():
    if "user_id" not in session:
        return jsonify({"transactions": [], "business_name": ""})
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT business_name, business_info, telegram_token FROM users WHERE id = ?", (session["user_id"],))
    user = c.fetchone()
    c.execute("SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC", (session["user_id"],))
    rows = [dict(row) for row in c.fetchall()]
    c.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (session["user_id"],))
    orders = [dict(row) for row in c.fetchall()]
    c.execute("SELECT * FROM debts WHERE user_id = ? ORDER BY id DESC", (session["user_id"],))
    debts = [dict(row) for row in c.fetchall()]
    c.execute("SELECT * FROM inventory WHERE user_id = ? ORDER BY id DESC", (session["user_id"],))
    inventory = [dict(row) for row in c.fetchall()]
    conn.close()
    return jsonify({
        "user_id": session["user_id"],
        "transactions": rows,
        "orders": orders,
        "debts": debts,
        "inventory": inventory,
        "business_name": user["business_name"] if user else "VeloStaff",
        "business_info": user["business_info"] if user else "",
        "telegram_token": user["telegram_token"] if user else ""
    })

@app.route("/clear-transactions", methods=["POST"])
def clear_transactions():
    if "user_id" in session:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("DELETE FROM transactions WHERE user_id = ?", (session["user_id"],))
        conn.commit()
        conn.close()
    return jsonify({"status": "success"})
@app.route("/scan-receipt", methods=["POST"])
def scan_receipt_endpoint():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    try:
        file = request.files["file"]
        parsed = analyze_receipt(file.read())
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        currency_val = parsed.get("currency", "ETB")
        items = parsed.get("items") or []
        sql_tx = "INSERT INTO transactions (user_id, date, description, category, amount, currency) VALUES (?, ?, ?, ?, ?, ?)"
        for item in items:
            price = float(item.get("price", 0))
            if price > 0:
                vals = (session["user_id"], item.get("date", "Unknown"), item.get("name", "Transaction"), item.get("category", "Expense"), price, currency_val)
                c.execute(sql_tx, vals)
        conn.commit()
        conn.close()
        return jsonify({
            "status": "success",
            "fraud_status": parsed.get("fraud_status", "VERIFIED"),
            "fraud_reason": parsed.get("fraud_reason", "")
        })
    except Exception:
        return jsonify({"status": "error", "message": traceback.format_exc()}), 500

@app.route("/export-csv", methods=["GET"])
def export_csv():
    if "user_id" not in session:
        return redirect("/")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT date, description, category, amount, currency FROM transactions WHERE user_id = ? ORDER BY id DESC", (session["user_id"],))
    rows = c.fetchall()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Description", "Category", "Amount", "Currency"])
    writer.writerows(rows)
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment;filename=VeloStaff_Report.csv"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=True)

