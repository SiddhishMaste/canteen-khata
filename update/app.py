"""Web version of Canteen Khata Manager."""
import hashlib
import hmac
import json
import os
import secrets
import time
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


CODE_LINK = "https://github.com/SiddhishMaste/canteen-khata"
def personal_code(mid):
    """Secret code a customer uses to see only their own khata."""
    digest = hmac.new(app.secret_key.encode(), mid.encode(), hashlib.sha256)
    return digest.hexdigest()[:6].upper()


@app.context_processor
def shared():
    return {"code_link": CODE_LINK}


def show(mid="", mine=None):
    """Draws the single page. Khata data is included only when allowed."""
    data = {"menu": MENU, "mid": mid, "mine": mine,
            "open": bool(session.get("ok")), "dues": [], "member": None}
    if data["open"]:
        canteen = open_canteen()
        data.update(dues=canteen.defaulters(), member=canteen.members.get(mid),
                    code=personal_code(mid))
    return render_template("page.html", **data)


def back_to(section, mid=None):
    return redirect(url_for("home", mid=mid, _anchor=section))


@app.route("/")
def home():
    return show(request.args.get("mid", "").strip().upper())


@app.route("/login", methods=["POST"])
def login():
    if secrets.compare_digest(request.form.get("pin", "").encode(), PIN.encode()):
        session["ok"] = True
        session.permanent = True
    else:
        time.sleep(2)                   # slows down PIN guessing
        flash("Wrong PIN")
    return back_to("khata")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return back_to("khata")


@app.route("/my-khata", methods=["POST"])
def my_khata():
    mid = request.form.get("mid", "").strip().upper()
    code = request.form.get("code", "").strip().upper()
    member = None
    if hmac.compare_digest(code.encode(), personal_code(mid).encode()):
        member = open_canteen().members.get(mid)
    if not member:
        time.sleep(2)
    return show(mine=member or "wrong")


@app.route("/customer/<mid>", methods=["POST"])
def customer(mid):
    if not session.get("ok"):
        return back_to("khata")
    canteen = open_canteen()
    mid = mid.upper()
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
            member = canteen.find(mid)
            member.pay(int(form.get("amount", "")))     # refuses more than due
            if member.balance() == 0:
                del canteen.members[mid]                # cleared: remove record
                canteen.save()
                flash(f"{member.name} paid in full. Khata removed.")
                return back_to("khata")
        canteen.save()
        flash("Saved")
    except ValueError as error:
        flash(f"Error: {error}")
    return back_to("khata", mid)


if __name__ == "__main__":
    app.run()
