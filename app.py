"""Rick's Web Development: Flask backend.

- Serves the website (static/index.html)
- POST /api/enquiry   saves a customer enquiry to SQLite
- /admin              password-protected lead dashboard (status, notes, CSV export)

Run locally:
    export ADMIN_PASSWORD='choose-a-long-password'
    export SECRET_KEY='any-long-random-string'
    python app.py
"""
import csv
import io
import json
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from functools import wraps

from flask import (Flask, Response, abort, g, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE, "leads.db"))

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)  # set SECRET_KEY in production
app.config.update(
    MAX_CONTENT_LENGTH=16 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("PRODUCTION") == "1",  # set PRODUCTION=1 on HTTPS hosting
)

# ---- admin password: use ADMIN_PASSWORD_HASH, or ADMIN_PASSWORD (hashed at start-up) ----
_hash = os.environ.get("ADMIN_PASSWORD_HASH")
if not _hash and os.environ.get("ADMIN_PASSWORD"):
    _hash = generate_password_hash(os.environ["ADMIN_PASSWORD"])
ADMIN_HASH = _hash

SHOP_TYPES = {"Phones and accessories", "Gaming", "Computers and laptops",
              "Mixed electronics", "Repairs and services"}
PACKAGES = {"Storefront", "Business site", "Online shop"}
FEATURES = {"Product catalogue", "WhatsApp ordering", "Search and filters",
            "Repair or quotation booking", "Admin page to update products",
            "Cart and Mobile Money payment"}
STATUSES = [("new", "New"), ("contacted", "Contacted"), ("interested", "Interested"),
            ("meeting", "Meeting booked"), ("proposal", "Proposal sent"),
            ("won", "Won"), ("lost", "Not interested")]
STATUS_KEYS = {k for k, _ in STATUSES}
PHONE_RE = re.compile(r"^[+0-9 ()\-]{7,20}$")


# ------------------------------------------------------------------ database
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS enquiries(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        name TEXT NOT NULL DEFAULT '',
        phone TEXT NOT NULL DEFAULT '',
        shop_type TEXT NOT NULL DEFAULT '',
        package TEXT NOT NULL DEFAULT '',
        features TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'new',
        notes TEXT NOT NULL DEFAULT '')""")
    conn.commit()
    conn.close()


init_db()

# ---------------------------------------------------------- simple rate limit
_hits = {}


def too_many(key, limit=5, window=600):
    now = time.time()
    recent = [t for t in _hits.get(key, []) if now - t < window]
    if len(recent) >= limit:
        _hits[key] = recent
        return True
    recent.append(now)
    _hits[key] = recent
    return False


def client_ip():
    fwd = request.headers.get("X-Forwarded-For", "")
    return (fwd.split(",")[0].strip() or request.remote_addr or "?")


# ------------------------------------------------------------------- public
@app.get("/")
def home():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/enquiry")
def enquiry():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Invalid request"), 400
    if data.get("website"):  # honeypot: real visitors leave this empty
        return jsonify(ok=True)  # pretend success so bots learn nothing
    if too_many("enq:" + client_ip()):
        return jsonify(error="Too many requests. Please try again later."), 429

    name = str(data.get("name", "")).strip()[:80]
    phone = str(data.get("phone", "")).strip()[:20]
    shop_type = str(data.get("shop_type", "")).strip()
    package = str(data.get("package", "")).strip()
    features = data.get("features", [])

    if phone and not PHONE_RE.match(phone):
        return jsonify(error="Please enter a valid phone number."), 400
    if shop_type not in SHOP_TYPES or package not in PACKAGES:
        return jsonify(error="Invalid selection"), 400
    if not isinstance(features, list) or len(features) > len(FEATURES) or \
            any(f not in FEATURES for f in features):
        return jsonify(error="Invalid features"), 400

    db().execute(
        "INSERT INTO enquiries(created_at,name,phone,shop_type,package,features) VALUES(?,?,?,?,?,?)",
        (datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), name, phone, shop_type,
         package, json.dumps(sorted(features))))
    db().commit()
    return jsonify(ok=True), 201


# -------------------------------------------------------------------- admin
def admin_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not ADMIN_HASH:
            abort(503, "Admin is disabled. Set ADMIN_PASSWORD to enable it.")
        if not session.get("admin"):
            return redirect(url_for("login"))
        return view(*a, **kw)
    return wrapped


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def check_csrf():
    if not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "x")):
        abort(400, "Bad form token. Reload the page and try again.")


app.jinja_env.globals["csrf_token"] = csrf_token


def wa_number(phone):
    """Turn a Ghana number like 024 123 4567 into 233241234567 for wa.me links."""
    d = re.sub(r"\D", "", phone or "")
    if d.startswith("233"):
        return d
    if d.startswith("0") and len(d) == 10:
        return "233" + d[1:]
    return d


app.jinja_env.filters["wa"] = wa_number


@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if not ADMIN_HASH:
        abort(503, "Admin is disabled. Set ADMIN_PASSWORD to enable it.")
    error = ""
    if request.method == "POST":
        if too_many("login:" + client_ip(), limit=8, window=900):
            error = "Too many attempts. Wait a few minutes."
        elif check_password_hash(ADMIN_HASH, request.form.get("password", "")):
            session.clear()
            session["admin"] = True
            return redirect(url_for("dashboard"))
        else:
            error = "Wrong password."
    return render_template("login.html", error=error)


@app.post("/admin/logout")
@admin_required
def logout():
    check_csrf()
    session.clear()
    return redirect(url_for("login"))


@app.get("/admin")
@admin_required
def dashboard():
    flt = request.args.get("status", "")
    q = "SELECT * FROM enquiries"
    args = ()
    if flt in STATUS_KEYS:
        q += " WHERE status=?"
        args = (flt,)
    rows = db().execute(q + " ORDER BY id DESC LIMIT 500", args).fetchall()
    counts = {r["status"]: r["n"] for r in
              db().execute("SELECT status, COUNT(*) n FROM enquiries GROUP BY status")}
    leads = [dict(r, features=", ".join(json.loads(r["features"] or "[]"))) for r in rows]
    return render_template("admin.html", leads=leads, statuses=STATUSES, flt=flt, counts=counts)


@app.post("/admin/lead/<int:lead_id>")
@admin_required
def update_lead(lead_id):
    check_csrf()
    status = request.form.get("status", "")
    notes = request.form.get("notes", "").strip()[:1000]
    if status not in STATUS_KEYS:
        abort(400)
    if request.form.get("action") == "delete":
        db().execute("DELETE FROM enquiries WHERE id=?", (lead_id,))
    else:
        db().execute("UPDATE enquiries SET status=?, notes=? WHERE id=?", (status, notes, lead_id))
    db().commit()
    return redirect(request.referrer or url_for("dashboard"))


def safe_cell(v):
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v  # block spreadsheet formulas


@app.get("/admin/export.csv")
@admin_required
def export_csv():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "created_at_utc", "name", "phone", "shop_type", "package", "features", "status", "notes"])
    for r in db().execute("SELECT * FROM enquiries ORDER BY id"):
        w.writerow([safe_cell(x) for x in (r["id"], r["created_at"], r["name"], r["phone"], r["shop_type"],
                                           r["package"], ", ".join(json.loads(r["features"] or "[]")),
                                           r["status"], r["notes"])])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=enquiries.csv"})


@app.after_request
def headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    if request.path.startswith("/admin"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
