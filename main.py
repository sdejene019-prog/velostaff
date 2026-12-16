import os
import sqlite3
import csv
import io
import traceback
from flask import Flask, request, jsonify, Response, session, redirect
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from ai_agent import analyze_receipt, customer_support_reply

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "velostaff_saas.db")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "velostaff-super-secret-key-2026")
CORS(app)

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, business_name TEXT, email TEXT UNIQUE, password_hash TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, date TEXT, description TEXT, category TEXT, amount REAL, currency TEXT)")
    conn.commit()
    conn.close()

init_db()

@app.route("/", methods=["GET"])
def home():
    if "user_id" not in session:
        with open(os.path.join(BASE_DIR, "auth.html"), "r", encoding="utf-8") as f:
            return f.read()
    with open(os.path.join(BASE_DIR, "dashboard.html"), "r", encoding="utf-8") as f:
        return f.read()

@app.route("/api/signup", methods=["POST"])
def signup():
    data = request.json
    business_name = data.get("business_name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT INTO users (business_name, email, password_hash) VALUES (?, ?, ?)", (business_name, email, generate_password_hash(password)))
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
    c.execute("SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC", (session["user_id"],))
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return jsonify({"transactions": rows, "business_name": session.get("business_name", "VeloStaff")})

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

        for item in items:
            price = float(item.get("price", 0))
            if price > 0:
                c.execute(
                    "INSERT INTO transactions (user_id, date, description, category, amount, currency) VALUES (?, ?, ?, ?, ?, ?)",
                    (session["user_id"], item.get("date", "Unknown"), item.get("name", "Transaction"), item.get("category", "Expense"), price, currency_val)
                )
        conn.commit()
        conn.close()
        return jsonify({"status": "success"})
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

@app.route("/chat-agent", methods=["POST"])
def chat_agent_endpoint():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    try:
        message = request.form.get("message", "")
        business_info = request.form.get("business_info", "")
        reply = customer_support_reply(message, business_info)
        return jsonify({"status": "success", "reply": reply})
    except Exception:
        return jsonify({"status": "error", "message": traceback.format_exc()}), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
