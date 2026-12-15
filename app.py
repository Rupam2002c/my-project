"""
CareDesk - Hospital Data Management System
Built with Flask and SQLite.
"""
import json
import os
import secrets
import sqlite3
from functools import wraps

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

DATABASE = os.environ.get("DATABASE_PATH", "hospital.db")
OLD_JSON_FILE = "memory.json"

SORTABLE = {"id": "id", "name": "name", "age": "age",
            "disease": "disease", "doctor": "doctor"}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS patients (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT NOT NULL,
            age        INTEGER NOT NULL CHECK (age BETWEEN 0 AND 120),
            disease    TEXT NOT NULL,
            doctor     TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        admin_password = os.environ.get("ADMIN_PASSWORD")
        if not admin_password:
            admin_password = secrets.token_urlsafe(16)
            print("\nCareDesk initial admin credentials")
            print("Username: admin")
            print(f"Password: {admin_password}")
            print("Save this password; it is generated only on first setup.\n")
        db.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                   ("admin", generate_password_hash(admin_password)))

    empty = db.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0
    if empty and os.path.exists(OLD_JSON_FILE):
        try:
            with open(OLD_JSON_FILE, encoding="utf-8") as file:
                for patient in json.load(file):
                    db.execute(
                        "INSERT INTO patients (id, name, age, disease, doctor) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (patient["ID"], patient["Name"], patient["Age"],
                         patient["Disease"], patient["Doctor"]))
        except (json.JSONDecodeError, KeyError, TypeError):
            pass

    db.commit()
    db.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def read_patient_form(form):
    """Return validated patient data and a list of validation errors."""
    data = {
        "name": form.get("name", "").strip(),
        "age": form.get("age", "").strip(),
        "disease": form.get("disease", "").strip(),
        "doctor": form.get("doctor", "").strip(),
    }
    errors = []

    for field in ("name", "disease", "doctor"):
        if not data[field]:
            errors.append(f"Please enter the {field}.")

    try:
        age = int(data["age"])
        if not 0 <= age <= 120:
            errors.append("Age should be between 0 and 120.")
    except ValueError:
        errors.append("Age should be a whole number.")

    return data, errors


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE username = ?",
                                (username,)).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session["user"] = user["username"]
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("That username or password doesn't look right.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You've been signed out.", "success")
    return redirect(url_for("login"))


def bars(rows):
    """Convert label/count rows into percentage values for dashboard bars."""
    biggest = max((row["total"] for row in rows), default=1)
    return [{"label": row["label"], "total": row["total"],
             "pct": round(row["total"] / biggest * 100)} for row in rows]


@app.route("/")
@login_required
def dashboard():
    db = get_db()
    stats = db.execute(
        "SELECT COUNT(*) AS total, COUNT(DISTINCT doctor) AS doctors, "
        "ROUND(AVG(age), 1) AS avg_age FROM patients").fetchone()

    by_doctor = db.execute(
        "SELECT doctor AS label, COUNT(*) AS total FROM patients "
        "GROUP BY doctor ORDER BY total DESC LIMIT 6").fetchall()
    by_disease = db.execute(
        "SELECT disease AS label, COUNT(*) AS total FROM patients "
        "GROUP BY disease ORDER BY total DESC LIMIT 6").fetchall()
    recent = db.execute(
        "SELECT * FROM patients ORDER BY id DESC LIMIT 5").fetchall()

    return render_template("dashboard.html", stats=stats, recent=recent,
                           by_doctor=bars(by_doctor), by_disease=bars(by_disease))


@app.route("/patients")
@login_required
def patients():
    query = request.args.get("q", "").strip()
    sort = request.args.get("sort", "id")
    order = request.args.get("order", "asc")

    column = SORTABLE.get(sort, "id")
    direction = "DESC" if order == "desc" else "ASC"

    sql = "SELECT * FROM patients"
    params = []
    if query:
        sql += (" WHERE name LIKE ? OR disease LIKE ? OR doctor LIKE ?"
                " OR CAST(id AS TEXT) = ?")
        like = f"%{query}%"
        params = [like, like, like, query]
    sql += f" ORDER BY {column} {direction}"

    rows = get_db().execute(sql, params).fetchall()
    return render_template("patients.html", patients=rows, q=query,
                           sort=column, order=order.lower())


@app.route("/patients/add", methods=["GET", "POST"])
@login_required
def add_patient():
    if request.method == "POST":
        data, errors = read_patient_form(request.form)
        if not errors:
            db = get_db()
            db.execute("INSERT INTO patients (name, age, disease, doctor) "
                       "VALUES (?, ?, ?, ?)",
                       (data["name"], int(data["age"]),
                        data["disease"], data["doctor"]))
            db.commit()
            flash(f"{data['name']} has been added.", "success")
            return redirect(url_for("patients"))
        for message in errors:
            flash(message, "error")
        return render_template("patient_form.html", patient=data, editing=False)

    return render_template("patient_form.html", patient={}, editing=False)


@app.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def edit_patient(patient_id):
    db = get_db()
    patient = db.execute("SELECT * FROM patients WHERE id = ?",
                         (patient_id,)).fetchone()
    if patient is None:
        flash("We couldn't find that patient.", "error")
        return redirect(url_for("patients"))

    if request.method == "POST":
        data, errors = read_patient_form(request.form)
        if not errors:
            db.execute("UPDATE patients SET name=?, age=?, disease=?, doctor=? "
                       "WHERE id=?",
                       (data["name"], int(data["age"]), data["disease"],
                        data["doctor"], patient_id))
            db.commit()
            flash("Patient details updated.", "success")
            return redirect(url_for("patients"))
        for message in errors:
            flash(message, "error")
        patient = {**data, "id": patient_id}

    return render_template("patient_form.html", patient=patient, editing=True)


@app.route("/patients/<int:patient_id>/delete", methods=["POST"])
@login_required
def delete_patient(patient_id):
    db = get_db()
    db.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
    db.commit()
    flash("Patient removed.", "success")
    return redirect(url_for("patients"))


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
