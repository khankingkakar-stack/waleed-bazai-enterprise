import hashlib
import os
import secrets
import sqlite3
import subprocess
import threading
import time
import webbrowser
from functools import wraps
from flask import Flask, jsonify, render_template, request, session

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(BASE_DIR, "templates"), exist_ok=True)
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

SQLITE_PATH = os.path.join(BASE_DIR, "bazai_v5.db")
DATABASE_URL = os.environ.get("DATABASE_URL")

DEFAULT_PACKAGES = [
    ("BUSINESS WEB", "Corporate & Business Website", 25000, "Responsive modern company website with WhatsApp chat, Google SEO, SSL security & cloud hosting."),
    ("E-COMMERCE", "Online Store & Payment Portal", 48000, "Full online shop with product catalog, Faysal/UBL Bank & wallet checkout & live order tracking."),
    ("WEB PORTAL", "Public & Operational Web Portal", 65000, "Custom Python & SQL web portal with user logins, live booking workflows & Owner Control Studio."),
    ("WINDOWS SOFTWARE", "Windows Desktop POS & Operations", 60000, "Fast Windows desktop software for retail, marble/coal yards & offices with thermal/A4 invoice printing."),
    ("ANDROID APPS", "Android Business Mobile App", 75000, "Modern Android mobile application with customer dashboards, instant notifications & live SQL cloud sync."),
    ("ACCOUNTING & ERP", "Business Accounting & Stock ERP", 110000, "Double-entry accounting ledger, party khata, warehouse stock, FBR invoicing & Excel/PDF exports."),
    ("INSTITUTION ERP", "School, Hospital & Clinic Portal", 95000, "Complete fee/billing, patient or student records, staff payroll, attendance & WhatsApp alerts."),
    ("CUSTOM WEB & AI", "Custom Web App & AI Automation", 55000, "Tailored operational web software, automated WhatsApp bots, API integrations & SQL databases."),
]

def get_db():
    if DATABASE_URL:
        import psycopg2
        return psycopg2.connect(DATABASE_URL), True
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn, False

def hash_pw(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 150_000).hex()

def init_db():
    conn, is_pg = get_db()
    cur = conn.cursor()
    pk = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    cur.execute(f"CREATE TABLE IF NOT EXISTS packages (id {pk}, tier TEXT NOT NULL, title TEXT NOT NULL, price INTEGER NOT NULL, description TEXT NOT NULL)")
    cur.execute(f"CREATE TABLE IF NOT EXISTS orders (id {pk}, client_name TEXT NOT NULL, phone TEXT NOT NULL, package_title TEXT NOT NULL, total_pkr INTEGER NOT NULL, notes TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    salt = "bazai_enterprise_2026"
    defaults = {
        "brand_name": "Waleed Khan Bazai Enterprise",
        "dev_title": "Waleed Khan Bazai • Founder & Principal Software Architect • Quetta, Pakistan",
        "hero_headline": "Modern web platforms, accounting suites, Android apps & Windows software built to scale your business.",
        "hero_subtext": "Headquartered in Quetta, Pakistan. We craft high-speed web platforms, double-entry business accounting software, Android mobile applications, and Windows desktop suites with full SQL security.",
        "account_title": "Waleed Khan Bazai",
        "faysal_account": "Faysal Bank — Update Account / IBAN in Owner Sign In",
        "ubl_account": "UBL Bank — Update Account / IBAN in Owner Sign In",
        "whatsapp": "+92 300 0000000",
        "design_theme": "obsidian",
        "default_rgb": "0",
        "desk_companion": "cat",
        "owner_email": "waleed@bazai.dev",
        "owner_salt": salt,
        "owner_hash": hash_pw("Waleed@786", salt),
    }
    for k, v in defaults.items():
        if is_pg:
            cur.execute("INSERT INTO settings (key, value) VALUES (%s, %s) ON CONFLICT (key) DO NOTHING", (k, v))
        else:
            cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    cur.execute("SELECT COUNT(*) FROM packages")
    if cur.fetchone()[0] == 0:
        ph4 = "%s, %s, %s, %s" if is_pg else "?, ?, ?, ?"
        for p in DEFAULT_PACKAGES:
            cur.execute(f"INSERT INTO packages (tier, title, price, description) VALUES ({ph4})", p)

    conn.commit()
    cur.close()
    conn.close()

def owner_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if not session.get("is_owner"):
            return jsonify({"ok": False, "message": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return wrap

@app.route("/")
def index():
    return render_template("home.html")

@app.route("/api/bootstrap")
def bootstrap():
    conn, _ = get_db()
    cur = conn.cursor()
    cur.execute("SELECT key, value FROM settings WHERE key NOT IN ('owner_hash', 'owner_salt')")
    settings = dict(cur.fetchall())
    cur.execute("SELECT id, tier, title, price, description FROM packages ORDER BY id ASC")
    packages = [{"id": r[0], "tier": r[1], "title": r[2], "price": r[3], "description": r[4]} for r in cur.fetchall()]
    cur.close()
    conn.close()
    return jsonify({"settings": settings, "packages": packages, "is_owner": bool(session.get("is_owner"))})

@app.route("/api/order", methods=["POST"])
def place_order():
    data = request.get_json() or {}
    name = (data.get("client_name") or "").strip()[:100]
    phone = (data.get("phone") or "").strip()[:40]
    pkg = (data.get("package_title") or "").strip()[:100]
    total = int(data.get("total_pkr") or 0)
    notes = (data.get("notes") or "").strip()[:800]
    if not name or not phone or not notes:
        return jsonify({"ok": False, "message": "Please provide your name, WhatsApp number, and project description."}), 400
    conn, is_pg = get_db()
    cur = conn.cursor()
    ph = "%s, %s, %s, %s, %s" if is_pg else "?, ?, ?, ?, ?"
    cur.execute(f"INSERT INTO orders (client_name, phone, package_title, total_pkr, notes) VALUES ({ph})", (name, phone, pkg, total, notes))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True, "message": f"Request received, {name}! Waleed Khan Bazai will contact you on WhatsApp shortly."}), 201

@app.route("/api/owner/login", methods=["POST"])
def owner_login():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    pw = data.get("password") or ""
    conn, _ = get_db()
    cur = conn.cursor()
    cur.execute("SELECT key, value FROM settings WHERE key IN ('owner_email', 'owner_salt', 'owner_hash')")
    sec = dict(cur.fetchall())
    cur.close()
    conn.close()
    if email == sec.get("owner_email", "").lower() and hash_pw(pw, sec.get("owner_salt", "")) == sec.get("owner_hash"):
        session["is_owner"] = True
        return jsonify({"ok": True})
    return jsonify({"ok": False, "message": "Invalid owner credentials."}), 401

@app.route("/api/owner/logout", methods=["POST"])
def owner_logout():
    session.clear()
    return jsonify({"ok": True})

@app.route("/api/owner/dashboard")
@owner_required
def owner_dashboard():
    conn, _ = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, client_name, phone, package_title, total_pkr, notes FROM orders ORDER BY id DESC")
    orders = [{"id": r[0], "client_name": r[1], "phone": r[2], "package_title": r[3], "total_pkr": r[4], "notes": r[5]} for r in cur.fetchall()]
    cur.close()
    conn.close()
    return jsonify({"ok": True, "orders": orders})

@app.route("/api/owner/update", methods=["POST"])
@owner_required
def owner_update():
    data = request.get_json() or {}
    conn, is_pg = get_db()
    cur = conn.cursor()
    ph = "%s" if is_pg else "?"
    allowed = ["brand_name", "dev_title", "hero_headline", "hero_subtext", "account_title", "faysal_account", "ubl_account", "whatsapp", "design_theme", "default_rgb", "desk_companion"]
    for k in allowed:
        if k in data and str(data[k]).strip() != "":
            val = str(data[k]).strip()
            if is_pg:
                cur.execute("INSERT INTO settings (key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (k, val))
            else:
                cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, val))
    new_pw = (data.get("new_password") or "").strip()
    if len(new_pw) >= 6:
        ns = secrets.token_hex(16)
        cur.execute(f"UPDATE settings SET value = {ph} WHERE key = 'owner_salt'", (ns,))
        cur.execute(f"UPDATE settings SET value = {ph} WHERE key = 'owner_hash'", (hash_pw(new_pw, ns),))
    for p in data.get("packages", []):
        cur.execute(f"UPDATE packages SET tier = {ph}, title = {ph}, price = {ph}, description = {ph} WHERE id = {ph}", (p["tier"].strip().upper(), p["title"].strip(), int(p["price"]), p["description"].strip(), int(p["id"])))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True, "message": "Live website, bank accounts & prices updated!"})

@app.route("/api/owner/package/add", methods=["POST"])
@owner_required
def add_package():
    data = request.get_json() or {}
    tier = (data.get("tier") or "CUSTOM").strip().upper()
    title = (data.get("title") or "").strip()
    price = int(data.get("price") or 0)
    desc = (data.get("description") or "").strip()
    if not title or price <= 0:
        return jsonify({"ok": False, "message": "Enter package title and price."}), 400
    conn, is_pg = get_db()
    cur = conn.cursor()
    ph = "%s, %s, %s, %s" if is_pg else "?, ?, ?, ?"
    cur.execute(f"INSERT INTO packages (tier, title, price, description) VALUES ({ph})", (tier, title, price, desc))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True, "message": f"Added '{title}'!"})

@app.route("/api/owner/package/delete/<int:pkg_id>", methods=["POST"])
@owner_required
def delete_package(pkg_id):
    conn, is_pg = get_db()
    cur = conn.cursor()
    ph = "%s" if is_pg else "?"
    cur.execute(f"DELETE FROM packages WHERE id = {ph}", (pkg_id,))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True})

def open_chrome(url):
    time.sleep(0.8)
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        p = os.path.join(os.environ.get(env, ""), "Google", "Chrome", "Application", "chrome.exe")
        if os.path.exists(p):
            subprocess.Popen([p, "--new-window", "--start-maximized", url])
            return
    webbrowser.open_new(url)

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 8080))
    if not os.environ.get("PORT"):
        threading.Thread(target=open_chrome, args=(f"http://127.0.0.1:{port}",), daemon=True).start()
    app.run(host="0.0.0.0" if os.environ.get("PORT") else "127.0.0.1", port=port, debug=False)
