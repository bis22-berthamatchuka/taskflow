"""TaskFlow: department task tracking with performance reporting."""
import os
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template,
                   request, session, url_for)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    DATABASE=os.path.join(os.path.dirname(os.path.abspath(__file__)), "taskflow.db"),
        ADMIN_PASSWORD=open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "password.txt")).read().strip(),
)

STATUSES = ["To do", "In progress", "Done"]
TARGET = 60      # on-time % below which a department is underperforming
MIN_TASKS = 3    # fewer due tasks than this is too little to judge

SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, assignee TEXT NOT NULL,
  department_id INTEGER NOT NULL REFERENCES departments(id),
  status TEXT NOT NULL CHECK (status IN ('To do','In progress','Done')),
  due_date TEXT NOT NULL, completed_date TEXT);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.executescript(SCHEMA)
    return g.db


@app.teardown_appcontext
def close_db(_error):
    if "db" in g:
        g.db.close()


@app.before_request
def csrf_protect():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or request.form.get("csrf") != token:
            abort(400)


@app.context_processor
def inject():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"csrf": session["csrf"], "is_admin": session.get("admin", False),
            "today": date.today().isoformat(), "target": TARGET}


def admin_only(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            flash("Log in to make changes.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def performance():
    """One summary row per department, worst on-time rate first."""
    today = date.today().isoformat()
    report = []
    for dept in db().execute("SELECT * FROM departments ORDER BY name"):
        tasks = db().execute("SELECT * FROM tasks WHERE department_id=?",
                             (dept["id"],)).fetchall()
        # A task counts once it is finished or its deadline has passed.
        due = [t for t in tasks if t["status"] == "Done" or t["due_date"] < today]
        on_time = sum(1 for t in due if t["status"] == "Done"
                      and t["completed_date"] <= t["due_date"])
        late = sum(1 for t in due if t["status"] == "Done"
                   and t["completed_date"] > t["due_date"])
        overdue = sum(1 for t in due if t["status"] != "Done")
        rate = round(100 * on_time / len(due)) if due else None
        if len(due) < MIN_TASKS:
            verdict = "Not enough data"
        elif rate < TARGET:
            verdict = "Underperforming"
        else:
            verdict = "On track"
        report.append({"id": dept["id"], "name": dept["name"], "total": len(tasks),
                       "due": len(due), "on_time": on_time, "late": late,
                       "overdue": overdue, "rate": rate, "verdict": verdict})
    order = {"Underperforming": 0, "On track": 1, "Not enough data": 2}
    report.sort(key=lambda r: (order[r["verdict"]], r["rate"] or 0))
    return report


@app.route("/")
def dashboard():
    return render_template("dashboard.html", report=performance())


@app.route("/tasks")
@admin_only
def task_list():
    dept = request.args.get("department", type=int)
    sql = ("SELECT t.*, d.name AS department FROM tasks t "
           "JOIN departments d ON d.id = t.department_id")
    params = ()
    if dept:
        sql += " WHERE d.id = ?"
        params = (dept,)
    tasks = db().execute(sql + " ORDER BY t.due_date", params).fetchall()
    today=date.today(). isoformat()
    tasks=sorted(tasks, key=lambda t: not(t["status"] !="Done" and t["due_date"] <today))
    departments = db().execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("tasks.html", tasks=tasks, departments=departments,
                           selected=dept)


@app.route("/tasks/new", methods=["GET", "POST"])
@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@admin_only
def task_form(task_id=None):
    task = None
    if task_id:
        task = db().execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not task:
            abort(404)
    departments = db().execute("SELECT * FROM departments ORDER BY name").fetchall()
    if request.method == "POST":
        f = request.form
        title, assignee = f.get("title", "").strip(), f.get("assignee", "").strip()
        status, dept = f.get("status"), f.get("department_id", type=int)
        try:
            due = date.fromisoformat(f.get("due_date", "")).isoformat()
            completed = None
            if status == "Done":
                completed = date.fromisoformat(
                    f.get("completed_date") or date.today().isoformat()).isoformat()
        except ValueError:
            due = None
        if (not title or not assignee or status not in STATUSES or not due
                or dept not in [d["id"] for d in departments]
                or (completed and completed > date.today().isoformat())):
            flash("Fill in every field. Completion date cannot be in the future.")
        else:
            values = (title, assignee, dept, status, due, completed)
            if task_id:
                db().execute("UPDATE tasks SET title=?, assignee=?, department_id=?, "
                             "status=?, due_date=?, completed_date=? WHERE id=?",
                             values + (task_id,))
            else:
                db().execute("INSERT INTO tasks (title, assignee, department_id, status,"
                             " due_date, completed_date) VALUES (?,?,?,?,?,?)", values)
            db().commit()
            flash("Task saved.")
            return redirect(url_for("task_list"))
    form = request.form if request.method == "POST" else (task or {})
    return render_template("task_form.html", form=form, task_id=task_id,
                           departments=departments, statuses=STATUSES)


@app.post("/tasks/<int:task_id>/delete")
@admin_only
def delete_task(task_id):
    db().execute("DELETE FROM tasks WHERE id=?", (task_id,))
    db().commit()
    flash("Task deleted.")
    return redirect(url_for("task_list"))


@app.route("/departments", methods=["GET", "POST"])
@admin_only
def departments():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        dept_id = request.form.get("id", type=int)
        if not name:
            flash("Enter a department name.")
        else:
            try:
                if dept_id:
                    db().execute("UPDATE departments SET name=? WHERE id=?", (name, dept_id))
                else:
                    db().execute("INSERT INTO departments (name) VALUES (?)", (name,))
                db().commit()
                flash("Department saved.")
            except sqlite3.IntegrityError:
                flash("That department already exists.")
        return redirect(url_for("departments"))
    rows = db().execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("departments.html", departments=rows)


@app.post("/departments/<int:dept_id>/delete")
@admin_only
def delete_department(dept_id):
    try:
        db().execute("DELETE FROM departments WHERE id=?", (dept_id,))
        db().commit()
        flash("Department deleted.")
    except sqlite3.IntegrityError:
        flash("Move or delete this department's tasks first.")
    return redirect(url_for("departments"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        expected = app.config["ADMIN_PASSWORD"]
        if expected and secrets.compare_digest(
                request.form.get("password", "").encode(), expected.encode()):
            session["admin"] = True
            return redirect(url_for("dashboard"))
        flash("Wrong password." if expected else "Set ADMIN_PASSWORD first (see README).")
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard"))


@app.cli.command("seed")
def seed():
    """Fill an empty database with made-up demo data."""
    if db().execute("SELECT 1 FROM departments").fetchone():
        print("Database already has data; nothing added.")
        return
    today = date.today()
    # (days from today to deadline, days finished after deadline or None if open)
    demo = {
        "Finance": [(-20, -1), (-14, 0), (-9, -2), (-4, 0), (6, None)],
        "IT Support": [(-18, -1), (-12, 3), (-8, 0), (-3, -1), (5, None)],
        "Sales": [(-21, 4), (-15, None), (-10, 0), (-5, None), (4, None)],
        "Human Resources": [(-7, 0), (8, None)],
    }
    for name, items in demo.items():
        dept = db().execute("INSERT INTO departments (name) VALUES (?)", (name,)).lastrowid
        for i, (offset, delay) in enumerate(items, 1):
            due = today + timedelta(days=offset)
            done = None if delay is None else (due + timedelta(days=delay)).isoformat()
            db().execute("INSERT INTO tasks (title, assignee, department_id, status,"
                         " due_date, completed_date) VALUES (?,?,?,?,?,?)",
                         (f"{name} task {i}", f"Staff {i}", dept,
                          "Done" if done else "In progress", due.isoformat(), done))
    db().commit()
    print("Demo data added.")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
