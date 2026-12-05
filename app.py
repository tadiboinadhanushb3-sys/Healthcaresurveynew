import csv
import io
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   Response, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "instance", "healthcare.db")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("HEALTHCARE360_SECRET", secrets.token_hex(32)),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)
    db = sqlite3.connect(DATABASE)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('admin','volunteer')),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS survey_responses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        submitted_by INTEGER,
        age_group TEXT NOT NULL,
        gender TEXT,
        locality TEXT NOT NULL,
        chronic_awareness TEXT NOT NULL,
        exercise_frequency TEXT NOT NULL,
        dietary_habits TEXT NOT NULL,
        stress_management TEXT NOT NULL,
        sleep_habits TEXT NOT NULL,
        regular_checkups TEXT NOT NULL,
        bp_awareness TEXT NOT NULL,
        sugar_awareness TEXT NOT NULL,
        risk_factor_knowledge TEXT NOT NULL,
        observations TEXT,
        participation_confirmed INTEGER NOT NULL DEFAULT 0,
        is_demo INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (submitted_by) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS activity_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT NOT NULL,
        details TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    """)
    response_columns = {
        row[1] for row in db.execute("PRAGMA table_info(survey_responses)").fetchall()
    }
    if "is_demo" not in response_columns:
        db.execute(
            "ALTER TABLE survey_responses ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0"
        )
    seed_demo_responses(db)
    admin = db.execute("SELECT id FROM users WHERE email = ?", ("admin@healthcare360.local",)).fetchone()
    if not admin:
        db.execute(
            "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
            ("Demo Administrator", "admin@healthcare360.local",
             generate_password_hash("Admin@360"), "admin"),
        )
    db.commit()
    db.close()


def seed_demo_responses(db):
    if db.execute("SELECT COUNT(*) FROM survey_responses WHERE is_demo = 1").fetchone()[0]:
        return

    ages = ["18-30", "31-45", "46-60", "18-30", "61+", "31-45",
            "46-60", "18-30", "Under 18", "31-45", "61+", "46-60"]
    localities = ["Powerpet", "Powerpet", "Eluru Town", "Sanivarapupeta",
                  "Powerpet", "Near Eluru", "Eluru Town", "Powerpet"]
    awareness = ["Yes", "Yes", "Somewhat", "Yes", "Somewhat", "No"]
    exercise = ["Regularly (5+ days/week)", "Sometimes (2-4 days/week)",
                "Rarely (once/week)", "Never"]
    diets = ["Balanced, mostly home-prepared", "Mixed diet",
             "Frequently processed foods", "Balanced, mostly home-prepared"]
    stress = ["I use healthy coping practices", "I sometimes manage stress",
              "I find it difficult to manage stress"]
    sleep = ["7-8 hours consistently", "6-7 hours",
             "Less than 6 hours", "Irregular sleep"]
    checkups = ["Yes, every year", "Yes, when needed",
                "No, not regularly", "Not sure"]
    awareness_level = ["Yes", "Somewhat", "No"]
    risk_knowledge = ["Good knowledge", "Basic knowledge",
                      "Limited knowledge", "No knowledge"]

    for index in range(36):
        created_at = (datetime.now() - timedelta(days=(index * 3) % 42)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        db.execute(
            """INSERT INTO survey_responses (
            age_group,gender,locality,chronic_awareness,exercise_frequency,
            dietary_habits,stress_management,sleep_habits,regular_checkups,
            bp_awareness,sugar_awareness,risk_factor_knowledge,
            participation_confirmed,is_demo,created_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,1,?)""",
            (
                ages[index % len(ages)],
                ["Female", "Male", None][index % 3],
                localities[index % len(localities)],
                awareness[index % len(awareness)],
                exercise[index % len(exercise)],
                diets[index % len(diets)],
                stress[index % len(stress)],
                sleep[index % len(sleep)],
                checkups[index % len(checkups)],
                awareness_level[index % len(awareness_level)],
                awareness_level[(index + 1) % len(awareness_level)],
                risk_knowledge[index % len(risk_knowledge)],
                created_at,
            ),
        )


@app.before_request
def ensure_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    if request.method == "POST":
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not sent or sent != session["csrf_token"]:
            abort(400, "Invalid or missing CSRF token")


@app.context_processor
def inject_globals():
    return {
        "current_user": session.get("user"),
        "csrf_token": session.get("csrf_token"),
        "now": datetime.now(),
    }


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login", next=request.path))
        if session["user"]["role"] != "admin":
            flash("Administrator access is required.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped


def log_activity(action, details=""):
    if session.get("user"):
        get_db().execute(
            "INSERT INTO activity_logs (user_id,action,details) VALUES (?,?,?)",
            (session["user"]["id"], action, details),
        )
        get_db().commit()


@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("user") else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.permanent = True
            session["user"] = {"id": user["id"], "name": user["name"],
                               "email": user["email"], "role": user["role"]}
            log_activity("login", "Signed in")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(name) < 2:
            flash("Enter your full name.", "danger")
        elif "@" not in email:
            flash("Enter a valid email address.", "danger")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        else:
            db = get_db()
            if db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
                flash("An account with this email already exists.", "danger")
            else:
                db.execute(
                    "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
                    (name, email, generate_password_hash(password), "volunteer"),
                )
                db.commit()
                flash("Registration successful. Please sign in.", "success")
                return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        flash("For this demonstration, contact the administrator to reset a password.", "info")
    return render_template("forgot_password.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    log_activity("logout", "Signed out")
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


SURVEY_FIELDS = [
    "age_group", "gender", "locality", "chronic_awareness",
    "exercise_frequency", "dietary_habits", "stress_management",
    "sleep_habits", "regular_checkups", "bp_awareness",
    "sugar_awareness", "risk_factor_knowledge", "observations",
]


def percentage(db, field, affirmative):
    total = db.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0]
    if not total:
        return 0
    count = db.execute(
        f"SELECT COUNT(*) FROM survey_responses WHERE {field} = ?",
        (affirmative,),
    ).fetchone()[0]
    return round(count * 100 / total)


def percentage_in(db, field, values):
    total = db.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0]
    if not total:
        return 0
    placeholders = ",".join("?" for _ in values)
    count = db.execute(
        f"SELECT COUNT(*) FROM survey_responses WHERE {field} IN ({placeholders})",
        values,
    ).fetchone()[0]
    return round(count * 100 / total)


def screening_awareness_percentage(db):
    total = db.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0]
    if not total:
        return 0
    aware_of_both = db.execute(
        """SELECT COUNT(*) FROM survey_responses
        WHERE bp_awareness = 'Yes' AND sugar_awareness = 'Yes'"""
    ).fetchone()[0]
    return round(aware_of_both * 100 / total)


def distribution(db, field, date_from=None, date_to=None):
    clauses = []
    params = []
    if date_from:
        clauses.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        clauses.append("date(created_at) <= date(?)")
        params.append(date_to)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = db.execute(
        f"SELECT {field} AS label, COUNT(*) AS value FROM survey_responses{where} "
        f"GROUP BY {field} ORDER BY value DESC",
        params,
    ).fetchall()
    return [r["label"] or "Not specified" for r in rows], [r["value"] for r in rows]


def dashboard_stats(db):
    total = db.execute("SELECT COUNT(*) FROM survey_responses").fetchone()[0]
    demo_total = db.execute(
        "SELECT COUNT(*) FROM survey_responses WHERE is_demo = 1"
    ).fetchone()[0]
    return {
        "total": total,
        "demo_total": demo_total,
        "awareness": percentage(db, "chronic_awareness", "Yes"),
        "exercise": percentage_in(db, "exercise_frequency", [
            "Regularly (5+ days/week)", "Sometimes (2-4 days/week)"
        ]),
        "checkups": percentage(db, "regular_checkups", "Yes, every year"),
        "monitoring": screening_awareness_percentage(db),
    }


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    stats = dashboard_stats(db)
    recent = db.execute(
        "SELECT * FROM survey_responses ORDER BY created_at DESC, id DESC LIMIT 5"
    ).fetchall()
    age_labels, age_values = distribution(db, "age_group")
    awareness_labels, awareness_values = distribution(db, "chronic_awareness")
    exercise_labels, exercise_values = distribution(db, "exercise_frequency")
    chart_data = {
        "age": {"labels": age_labels, "values": age_values},
        "awareness": {"labels": awareness_labels, "values": awareness_values},
        "exercise": {"labels": exercise_labels, "values": exercise_values},
    }
    return render_template("dashboard.html", stats=stats, recent=recent,
                           chart_data=chart_data)


@app.route("/survey", methods=["GET", "POST"])
@login_required
def survey():
    if request.method == "POST":
        data = {field: request.form.get(field, "").strip() for field in SURVEY_FIELDS}
        required = ["age_group", "locality", "chronic_awareness", "exercise_frequency",
                    "dietary_habits", "stress_management", "sleep_habits",
                    "regular_checkups", "bp_awareness", "sugar_awareness",
                    "risk_factor_knowledge"]
        if any(not data[field] for field in required):
            flash("Please complete all required fields.", "danger")
        elif request.form.get("participation_confirmed") != "on":
            flash("Please confirm voluntary participation.", "danger")
        else:
            db = get_db()
            db.execute(
                """INSERT INTO survey_responses (
                submitted_by,age_group,gender,locality,chronic_awareness,
                exercise_frequency,dietary_habits,stress_management,sleep_habits,
                regular_checkups,bp_awareness,sugar_awareness,risk_factor_knowledge,
                observations,participation_confirmed
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (session["user"]["id"], data["age_group"], data["gender"],
                 data["locality"], data["chronic_awareness"],
                 data["exercise_frequency"], data["dietary_habits"],
                 data["stress_management"], data["sleep_habits"],
                 data["regular_checkups"], data["bp_awareness"],
                 data["sugar_awareness"], data["risk_factor_knowledge"],
                 data["observations"], 1),
            )
            db.commit()
            record_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            log_activity("survey_submitted", f"Survey #{record_id}")
            flash("Survey submitted successfully.", "success")
            return redirect(url_for("survey"))
    return render_template("survey.html")


@app.route("/analytics")
@login_required
def analytics():
    db = get_db()
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    search = request.args.get("search", "").strip()
    clauses = []
    params = []
    if date_from:
        clauses.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        clauses.append("date(created_at) <= date(?)")
        params.append(date_to)
    if search:
        clauses.append("(locality LIKE ? OR age_group LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    total = db.execute("SELECT COUNT(*) FROM survey_responses" + where, params).fetchone()[0]
    demo_total = db.execute(
        "SELECT COUNT(*) FROM survey_responses" + where + (" AND " if where else " WHERE ")
        + "is_demo = 1",
        params,
    ).fetchone()[0]

    def dist(field):
        rows = db.execute(
            f"SELECT {field} AS label, COUNT(*) AS value FROM survey_responses{where} "
            f"GROUP BY {field} ORDER BY value DESC",
            params,
        ).fetchall()
        return {"labels": [r["label"] for r in rows],
                "values": [r["value"] for r in rows]}

    data = {
        "age": dist("age_group"),
        "awareness": dist("chronic_awareness"),
        "exercise": dist("exercise_frequency"),
        "diet": dist("dietary_habits"),
        "checkups": dist("regular_checkups"),
        "bp": dist("bp_awareness"),
    }
    return render_template("analytics.html", data=data, total=total, demo_total=demo_total,
                           date_from=date_from, date_to=date_to, search=search)


@app.route("/awareness")
@login_required
def awareness():
    topics = [
        ("Diabetes awareness", "diabetes", "Know the common warning signs and discuss screening with a qualified healthcare professional.",
         ["Family history", "Low physical activity", "Unhealthy diet", "Excess weight"],
         ["Choose nutritious meals", "Stay physically active", "Attend recommended screenings"]),
        ("Hypertension awareness", "heart-pulse", "High blood pressure often has no clear symptoms and should be monitored regularly.",
         ["High salt intake", "Stress", "Low activity", "Family history"],
         ["Monitor blood pressure", "Limit excess salt", "Maintain healthy weight"]),
        ("Cardiovascular disease awareness", "heartbeat", "Heart health depends on daily habits and appropriate medical care.",
         ["Smoking", "High cholesterol", "Hypertension", "Physical inactivity"],
         ["Avoid tobacco", "Exercise regularly", "Follow clinician guidance"]),
        ("Obesity prevention", "apple-alt", "Balanced nutrition and regular movement support healthy weight.",
         ["Sedentary behavior", "Highly processed foods", "Poor sleep"],
         ["Build balanced meals", "Move throughout the day", "Prioritize sleep"]),
        ("Healthy nutrition", "carrot", "Use a variety of fruits, vegetables, whole grains and adequate hydration.",
         ["Frequent sugary drinks", "Ultra-processed foods", "Low vegetable intake"],
         ["Reduce added sugars", "Increase fiber", "Choose healthy fats"]),
        ("Physical activity", "running", "Regular movement supports heart, metabolic and mental health.",
         ["Long sitting periods", "Limited access to safe activity", "Low motivation"],
         ["Start gradually", "Choose enjoyable activity", "Ask a professional before high-intensity exercise"]),
        ("Stress management", "spa", "Healthy coping practices can support emotional wellbeing.",
         ["Work pressure", "Financial stress", "Poor sleep", "Social isolation"],
         ["Breathing and relaxation", "Social connection", "Regular sleep", "Professional support when needed"]),
        ("Sleep importance", "moon", "Consistent, adequate sleep supports recovery and healthy routines.",
         ["Late-night screens", "Irregular schedules", "High caffeine intake"],
         ["Keep a regular schedule", "Create a restful environment", "Limit late caffeine"]),
        ("Regular health checkups", "stethoscope", "Periodic screening helps healthcare professionals monitor health over time.",
         ["Delayed screening", "Limited access", "No regular medical contact"],
         ["Follow local screening guidance", "Keep health records", "Discuss concerns promptly"]),
        ("Tobacco avoidance", "ban", "Avoiding tobacco lowers risks for many chronic diseases.",
         ["Tobacco use", "Second-hand smoke", "Social exposure"],
         ["Do not start", "Seek cessation support", "Avoid smoke exposure"]),
    ]
    return render_template("awareness.html", topics=topics)


@app.route("/records")
@login_required
def records():
    db = get_db()
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = 10
    search = request.args.get("search", "").strip()
    age = request.args.get("age", "")
    locality = request.args.get("locality", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    clauses = []
    params = []
    if session["user"]["role"] != "admin":
        clauses.append("submitted_by = ?")
        params.append(session["user"]["id"])
    if search:
        clauses.append("(locality LIKE ? OR observations LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])
    if age:
        clauses.append("age_group = ?")
        params.append(age)
    if locality:
        clauses.append("locality = ?")
        params.append(locality)
    if date_from:
        clauses.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        clauses.append("date(created_at) <= date(?)")
        params.append(date_to)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    total = db.execute("SELECT COUNT(*) FROM survey_responses" + where, params).fetchone()[0]
    rows = db.execute(
        "SELECT * FROM survey_responses" + where +
        " ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page],
    ).fetchall()
    pages = max((total + per_page - 1) // per_page, 1)
    ages = db.execute("SELECT DISTINCT age_group FROM survey_responses ORDER BY age_group").fetchall()
    localities = db.execute("SELECT DISTINCT locality FROM survey_responses ORDER BY locality").fetchall()
    return render_template("records.html", rows=rows, page=page, pages=pages,
                           total=total, ages=ages, localities=localities,
                           search=search, age=age, locality=locality,
                           date_from=date_from, date_to=date_to)


@app.route("/records/<int:record_id>")
@login_required
def record_detail(record_id):
    db = get_db()
    row = db.execute("SELECT * FROM survey_responses WHERE id = ?", (record_id,)).fetchone()
    if not row:
        abort(404)
    if session["user"]["role"] != "admin" and row["submitted_by"] != session["user"]["id"]:
        abort(403)
    return render_template("record_detail.html", row=row)


@app.route("/records/<int:record_id>/edit", methods=["GET", "POST"])
@admin_required
def record_edit(record_id):
    db = get_db()
    row = db.execute("SELECT * FROM survey_responses WHERE id = ?", (record_id,)).fetchone()
    if not row:
        abort(404)
    if request.method == "POST":
        data = {field: request.form.get(field, "").strip() for field in SURVEY_FIELDS}
        db.execute(
            """UPDATE survey_responses SET age_group=?,gender=?,locality=?,
            chronic_awareness=?,exercise_frequency=?,dietary_habits=?,
            stress_management=?,sleep_habits=?,regular_checkups=?,
            bp_awareness=?,sugar_awareness=?,risk_factor_knowledge=?,observations=?
            WHERE id=?""",
            (data["age_group"], data["gender"], data["locality"],
             data["chronic_awareness"], data["exercise_frequency"],
             data["dietary_habits"], data["stress_management"], data["sleep_habits"],
             data["regular_checkups"], data["bp_awareness"], data["sugar_awareness"],
             data["risk_factor_knowledge"], data["observations"], record_id),
        )
        db.commit()
        log_activity("survey_edited", f"Survey #{record_id}")
        flash("Survey record updated.", "success")
        return redirect(url_for("record_detail", record_id=record_id))
    return render_template("record_edit.html", row=row)


@app.route("/records/<int:record_id>/delete", methods=["POST"])
@admin_required
def record_delete(record_id):
    db = get_db()
    db.execute("DELETE FROM survey_responses WHERE id = ?", (record_id,))
    db.commit()
    log_activity("survey_deleted", f"Survey #{record_id}")
    flash("Survey record deleted.", "success")
    return redirect(url_for("records"))


@app.route("/reports")
@login_required
def reports():
    db = get_db()
    stats = dashboard_stats(db)
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    return render_template("reports.html", stats=stats,
                           date_from=date_from, date_to=date_to)


def filtered_survey_rows(db, args):
    clauses = []
    params = []
    date_from = args.get("date_from", "")
    date_to = args.get("date_to", "")
    search = args.get("search", "").strip()
    if date_from:
        clauses.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        clauses.append("date(created_at) <= date(?)")
        params.append(date_to)
    if search:
        clauses.append("(locality LIKE ? OR observations LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    return db.execute("SELECT * FROM survey_responses" + where +
                      " ORDER BY created_at DESC", params).fetchall()


@app.route("/export/csv")
@login_required
def export_csv():
    rows = filtered_survey_rows(get_db(), request.args)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Age Group", "Gender", "Locality", "Chronic Disease Awareness",
                     "Exercise Frequency", "Dietary Habits", "Stress Management",
                     "Sleep Habits", "Regular Checkups", "BP Awareness",
                     "Sugar Awareness", "Risk Factor Knowledge", "Observations",
                     "Participation Confirmed", "Data Classification", "Created At"])
    for r in rows:
        writer.writerow([r["id"], r["age_group"], r["gender"], r["locality"],
                         r["chronic_awareness"], r["exercise_frequency"],
                         r["dietary_habits"], r["stress_management"], r["sleep_habits"],
                         r["regular_checkups"], r["bp_awareness"], r["sugar_awareness"],
                         r["risk_factor_knowledge"], r["observations"],
                         r["participation_confirmed"],
                         "Illustrative demo data" if r["is_demo"] else "Survey response",
                         r["created_at"]])
    log_activity("csv_exported", f"{len(rows)} records")
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=healthcare360_survey_report.csv"},
    )


@app.route("/export/pdf")
@login_required
def export_pdf():
    if not REPORTLAB_AVAILABLE:
        flash("PDF export is unavailable because ReportLab is not installed.", "danger")
        return redirect(url_for("reports"))
    db = get_db()
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    rows = filtered_survey_rows(db, request.args)
    demo_count = sum(row["is_demo"] for row in rows)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("HEALTHCARE 360", styles["Title"]),
        Paragraph("Community Health Awareness & Chronic Disease Prevention Report", styles["Heading2"]),
        Paragraph("Powerpet, Eluru, Andhra Pradesh", styles["Normal"]),
        Spacer(1, 12),
        Paragraph(f"Survey date range: {date_from or 'Beginning'} to {date_to or 'Present'}", styles["Normal"]),
        Paragraph(f"Total responses in this export: {len(rows)} ({demo_count} illustrative demo responses)", styles["Heading3"]),
        Spacer(1, 12),
        Paragraph("Database summary (includes illustrative data)", styles["Heading2"]),
    ]
    def report_rate(field, accepted):
        if not rows:
            return 0
        matching = sum(row[field] in accepted for row in rows)
        return round(matching * 100 / len(rows))

    story.append(Paragraph(
        f"Chronic disease awareness: {report_rate('chronic_awareness', ['Yes'])}%. "
        f"Regular exercise (2+ days/week): {report_rate('exercise_frequency', ['Regularly (5+ days/week)', 'Sometimes (2-4 days/week)'])}%. "
        f"Annual health checkups: {report_rate('regular_checkups', ['Yes, every year'])}%. "
        f"Blood pressure monitoring awareness: {report_rate('bp_awareness', ['Yes'])}%.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Conclusion", styles["Heading2"]))
    story.append(Paragraph(
        f"This database contains {demo_count} synthetic illustrative demo responses. "
        "The displayed aggregate percentages include these examples and must not be presented "
        "as actual field findings or population-wide evidence for Powerpet.",
        styles["Normal"],
    ))
    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    log_activity("pdf_exported", f"{len(rows)} records")
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=healthcare360_report.pdf"})


@app.route("/profile")
@login_required
def profile():
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (session["user"]["id"],)).fetchone()
    activity = db.execute(
        "SELECT * FROM activity_logs WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (session["user"]["id"],),
    ).fetchall()
    return render_template("profile.html", user=user, activity=activity)


@app.route("/users")
@admin_required
def users():
    db = get_db()
    rows = db.execute("SELECT id,name,email,role,created_at FROM users ORDER BY created_at DESC").fetchall()
    return render_template("users.html", rows=rows)


@app.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def change_user_role(user_id):
    role = request.form.get("role")
    if role not in ("admin", "volunteer"):
        flash("Invalid role.", "danger")
    elif user_id == session["user"]["id"]:
        flash("You cannot change your own role.", "danger")
    else:
        get_db().execute("UPDATE users SET role=? WHERE id=?", (role, user_id))
        get_db().commit()
        log_activity("role_updated", f"User #{user_id} changed to {role}")
        flash("User role updated.", "success")
    return redirect(url_for("users"))


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404,
                           title="Page not found",
                           message="The page you requested does not exist."), 404


@app.errorhandler(500)
def server_error(_error):
    return render_template("error.html", code=500,
                           title="Something went wrong",
                           message="The server encountered an unexpected error."), 500


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403,
                           title="Access denied",
                           message="You do not have permission to perform this action."), 403


init_db()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=True,
    )
