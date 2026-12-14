"""Web version of Canteen Khata Manager."""
import json
import os
import secrets
from datetime import timedelta

from flask import Flask, flash, redirect, render_template, request, session, url_for

from canteen_khata import MENU, Canteen

DATABASE_URL = os.environ.get("DATABASE_URL")
ONLINE = bool(os.environ.get("RENDER") or DATABASE_URL)
PIN = os.environ.get("KHATA_PIN") or (None if ONLINE else "1234")
if ONLINE and not (PIN and DATABASE_URL):
    raise RuntimeError("Set KHATA_PIN and DATABASE_URL before deploying")


class DatabaseCanteen(Canteen):
    """Same canteen, but saved in PostgreSQL so it survives restarts."""

    def query(self, sql, args=()):
        import psycopg
        with psycopg.connect(DATABASE_URL) as db:
            db.execute("CREATE TABLE IF NOT EXISTS khata (id int PRIMARY KEY, data text)")
            cur = db.execute(sql, args)
            return cur.fetchone() if cur.description else None

    def load(self):
        row = self.query("SELECT data FROM khata WHERE id = 1")
        for d in json.loads(row[0]) if row else []:
            cls = self.TYPES[d["type"]]
            self.members[d["mid"]] = cls(d["mid"], d["name"], d["history"])

    def save(self):
        data = json.dumps([m.to_dict() for m in self.members.values()])
        self.query("INSERT INTO khata VALUES (1, %s) "
                   "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data", (data,))


def open_canteen():
    return DatabaseCanteen() if DATABASE_URL else Canteen()


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_SAMESITE="Strict", SESSION_COOKIE_SECURE=ONLINE,
                  PERMANENT_SESSION_LIFETIME=timedelta(hours=12))


@app.before_request
def require_pin():
    if request.endpoint not in ("login", "static") and not session.get("ok"):
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("pin", "").encode(), PIN.encode()):
            session["ok"] = True
            session.permanent = True
            return redirect(url_for("home"))
        import time
        time.sleep(2)                   # slows down PIN guessing
        flash("Wrong PIN")
    return render_template("page.html", view="login")


@app.route("/")
def home():
    mid = request.args.get("mid", "").strip().upper()
    canteen = open_canteen()
    if mid:
        return redirect(url_for("customer", mid=mid))
    return render_template("page.html", view="home", dues=canteen.defaulters())


@app.route("/customer/<mid>", methods=["GET", "POST"])
def customer(mid):
    canteen = open_canteen()
    mid = mid.upper()
    if request.method == "POST":
        form = request.form
        try:
            action = form.get("action")
            if action == "register":
                kind = "Faculty" if form.get("faculty") else "Student"
                canteen.add(kind, mid, form.get("name", "").strip())
            elif action == "buy":
                if form.get("item") not in MENU:
                    raise ValueError("No such item")
                canteen.find(mid).buy(*MENU[form["item"]], int(form.get("qty", "")))
            elif action == "pay":
                canteen.find(mid).pay(int(form.get("amount", "")))
            canteen.save()
            flash("Saved")
        except ValueError as error:
            flash(f"Error: {error}")
        return redirect(url_for("customer", mid=mid))
    return render_template("page.html", view="customer", mid=mid,
                           member=canteen.members.get(mid), menu=MENU)


if __name__ == "__main__":
    app.run()
