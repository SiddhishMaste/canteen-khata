"""Web version of Canteen Khata Manager."""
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
@app.context_processor
def shared():
    return {"code_link": CODE_LINK, "picture": picture}


def picture(name):
    """A photo in static/images wins over the built-in picture."""
    for ext in ("jpg", "jpeg", "png", "webp"):
        if os.path.exists(os.path.join(app.static_folder, "images", f"{name}.{ext}")):
            return url_for("static", filename=f"images/{name}.{ext}"), True
    return url_for("static", filename=f"{name}.png"), False


def show(mid=""):
    """Draws the single page. Khata data is included only when allowed."""
    data = {"menu": MENU, "mid": mid, "open": bool(session.get("ok")),
            "dues": [], "member": None}
    if data["open"]:
        canteen = open_canteen()
        data.update(dues=canteen.defaulters(), member=canteen.members.get(mid))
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
        elif action == "order":
            member = canteen.find(mid)
            total = 0
            for key, (item, price) in MENU.items():
                qty = int(form.get(f"qty_{key}") or 0)
                if qty > 0:
                    total += member.buy(item, price, qty)   # nothing is saved
            if not total:                                   # if one fails
                raise ValueError("Add at least one item")
            canteen.save()
            flash(f"Rs {total} added to {member.name}'s khata")
            return back_to("khata", mid)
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
