"""Shoe store booking site: Flask + SQLite."""
import csv
import hmac
import io
import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from flask import Flask, Response, abort, redirect, render_template, request, session, url_for

SHOES = {
    "Road Runner (sports)": 2499,
    "City Walk (casual)": 1799,
    "Office Classic (formal)": 2999,
    "Trail Grip (hiking)": 3499,
}
CATEGORIES = {
    "Road Runner (sports)": "Sports",
    "City Walk (casual)": "Casual",
    "Office Classic (formal)": "Formal",
    "Trail Grip (hiking)": "Hiking",
}
# label -> closing hour (24h)
SLOTS = {"10:00 AM - 12:00 PM": 12, "12:00 PM - 02:00 PM": 14,
         "04:00 PM - 06:00 PM": 18, "06:00 PM - 08:00 PM": 20}
STATUSES = ["Received", "Confirmed", "Ready for pickup", "Collected", "Cancelled"]
SIZES = ["5", "6", "7", "8", "9", "10", "11"]
IST = timezone(timedelta(hours=5, minutes=30))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["DATABASE"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bookings.db")


def connect():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(connect()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT NOT NULL,
                shoe TEXT NOT NULL,
                size TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                pickup_date TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL
            )""")
        have = {row["name"] for row in conn.execute("PRAGMA table_info(bookings)")}
        if "time_slot" not in have:
            conn.execute("ALTER TABLE bookings ADD COLUMN time_slot TEXT NOT NULL DEFAULT ''")
        if "status" not in have:
            conn.execute("ALTER TABLE bookings ADD COLUMN status TEXT NOT NULL DEFAULT 'Received'")


def today():
    return datetime.now(IST).date()


def validate(form):
    fields = ("name", "phone", "email", "shoe", "size", "quantity", "pickup_date", "time_slot", "notes")
    data = {f: form.get(f, "").strip() for f in fields}
    errors = []
    if not 2 <= len(data["name"]) <= 60:
        errors.append("Enter your name (2 to 60 characters).")
    if not re.fullmatch(r"[6-9][0-9]{9}", data["phone"]):
        errors.append("Enter a 10-digit mobile number.")
    if len(data["email"]) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", data["email"]):
        errors.append("Enter a valid email address.")
    if data["shoe"] not in SHOES:
        errors.append("Choose a shoe.")
    if data["size"] not in SIZES:
        errors.append("Choose a size.")
    if data["quantity"] not in {"1", "2", "3", "4", "5"}:
        errors.append("Quantity must be 1 to 5.")
    try:
        picked = datetime.strptime(data["pickup_date"], "%Y-%m-%d").date()
        if not today() <= picked <= today() + timedelta(days=30):
            errors.append("Pickup date must be within the next 30 days.")
        elif picked == today() and datetime.now(IST).hour >= SLOTS.get(data["time_slot"], 24):
            errors.append("That time window has already passed today.")
    except ValueError:
        errors.append("Choose a pickup date.")
    if data["time_slot"] not in SLOTS:
        errors.append("Choose a time window.")
    if len(data["notes"]) > 300:
        errors.append("Notes must be under 300 characters.")
    return data, errors


@app.route("/", methods=["GET", "POST"])
def index():
    data, errors = {}, []
    if request.method == "POST":
        token = session.get("csrf", "")
        if not token or not hmac.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(400)
        data, errors = validate(request.form)
        if not errors:
            with closing(connect()) as conn, conn:
                cur = conn.execute(
                    """INSERT INTO bookings
                       (name, phone, email, shoe, size, quantity, pickup_date, time_slot, notes, created_at)
                       VALUES (:name, :phone, :email, :shoe, :size, :quantity, :pickup_date, :time_slot, :notes, :created_at)""",
                    {**data, "created_at": datetime.now(IST).isoformat(timespec="seconds")},
                )
            session["booking_id"] = cur.lastrowid
            return redirect(url_for("success"))
    session.setdefault("csrf", secrets.token_hex(16))
    return render_template(
        "index.html", shoes=SHOES, categories=CATEGORIES, slots=SLOTS, sizes=SIZES, data=data, errors=errors,
        csrf=session["csrf"], min_date=today(), max_date=today() + timedelta(days=30),
    )


@app.route("/status", methods=["POST"])
def status():
    """Booking tracker: needs both the booking number and the phone used."""
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    number = str(body.get("id", "")).strip().lstrip("#")
    phone = str(body.get("phone", "")).strip()
    row = None
    if re.fullmatch(r"[0-9]{1,9}", number):
        with closing(connect()) as conn:
            row = conn.execute(
                "SELECT status, shoe, pickup_date, time_slot FROM bookings WHERE id = ? AND phone = ?",
                (int(number), phone)).fetchone()
    if row is None:
        return {"error": "No booking matches that number and phone."}, 404
    return dict(row)


@app.route("/admin/status", methods=["POST"])
def set_status():
    denied = require_admin()
    if denied:
        return denied
    token = session.get("csrf", "")
    if not token or not hmac.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
        abort(400)
    new = request.form.get("status")
    if new not in STATUSES:
        abort(400)
    with closing(connect()) as conn, conn:
        conn.execute("UPDATE bookings SET status = ? WHERE id = ?",
                     (new, request.form.get("id", type=int)))
    return redirect(url_for("admin"))


@app.route("/success")
def success():
    if "booking_id" not in session:
        return redirect(url_for("index"))
    return render_template("success.html", booking_id=session["booking_id"])


def require_admin():
    """Return a 401/503 response unless the admin password is correct."""
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        return Response("Set the ADMIN_PASSWORD environment variable to enable this page.", 503)
    auth = request.authorization
    if (not auth or auth.username != "admin"
            or not hmac.compare_digest((auth.password or "").encode(), password.encode())):
        return Response("Login required.", 401, {"WWW-Authenticate": 'Basic realm="Admin"'})
    return None


def all_bookings():
    with closing(connect()) as conn:
        return conn.execute("SELECT * FROM bookings ORDER BY id DESC").fetchall()


@app.route("/admin")
def admin():
    denied = require_admin()
    if denied:
        return denied
    session.setdefault("csrf", secrets.token_hex(16))
    return render_template("admin.html", bookings=all_bookings(),
                           statuses=STATUSES, csrf=session["csrf"])


def safe_cell(value):
    """Stop spreadsheet apps from running user text as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@app.route("/admin/export.csv")
def export():
    denied = require_admin()
    if denied:
        return denied
    out = io.StringIO()
    writer = csv.writer(out)
    rows = all_bookings()
    if rows:
        writer.writerow(rows[0].keys())
        writer.writerows([safe_cell(v) for v in row] for row in rows)
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=bookings.csv"})


init_db()

if __name__ == "__main__":
    app.run()
