from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "voxora_demo_secret_key"

DATABASE = "complaints.db"


# INDIA TIME
def get_india_time():
    return datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).strftime("%d-%m-%Y %I:%M %p")


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE TABLES
def create_tables():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            college TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            title TEXT NOT NULL,
            department TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            description TEXT NOT NULL,
            tracking_code TEXT,
            is_anonymous INTEGER DEFAULT 0,
            created_at TEXT,
            year TEXT,
            FOREIGN KEY(student_id) REFERENCES students(id)
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(complaints)"
        ).fetchall()
    ]

    if "tracking_code" not in columns:
        conn.execute(
            "ALTER TABLE complaints ADD COLUMN tracking_code TEXT"
        )

    if "is_anonymous" not in columns:
        conn.execute(
            "ALTER TABLE complaints ADD COLUMN is_anonymous INTEGER DEFAULT 0"
        )

    if "created_at" not in columns:
        conn.execute(
            "ALTER TABLE complaints ADD COLUMN created_at TEXT"
        )

    # NEW YEAR COLUMN
    if "year" not in columns:
        conn.execute(
            "ALTER TABLE complaints ADD COLUMN year TEXT"
        )

    student_columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(students)"
        ).fetchall()
    ]

    if "college" not in student_columns:
        conn.execute(
            "ALTER TABLE students ADD COLUMN college TEXT"
        )

    conn.commit()
    conn.close()


# TRACKING ID
def generate_tracking_code(conn):
    while True:
        code = "VOX-" + secrets.token_hex(4).upper()

        exists = conn.execute(
            "SELECT id FROM complaints WHERE tracking_code=?",
            (code,)
        ).fetchone()

        if not exists:
            return code


# PREVENT CACHE
@app.after_request
def prevent_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response


# HOME
@app.route("/")
def home():
    return render_template("home.html")


# LOGIN SELECTION
@app.route("/login")
def login():
    return render_template("login.html")


# STUDENT LOGIN
@app.route("/student-login", methods=["GET", "POST"])
def student_login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        conn = get_db()

        student = conn.execute(
            """
            SELECT * FROM students
            WHERE lower(trim(email)) = ?
            """,
            (email,)
        ).fetchone()

        if student:

            stored_password = student["password"]
            password_valid = False

            try:
                password_valid = check_password_hash(
                    stored_password,
                    password
                )
            except (ValueError, TypeError):
                password_valid = False

            if not password_valid and stored_password == password:

                new_password = generate_password_hash(password)

                conn.execute(
                    "UPDATE students SET password=? WHERE id=?",
                    (new_password, student["id"])
                )

                conn.commit()
                password_valid = True

            if password_valid:

                session.clear()
                session["student_id"] = student["id"]
                session["student_name"] = student["name"]

                conn.close()

                return redirect(url_for("student"))

        conn.close()

        flash("Invalid email or password.", "error")

    return render_template("student_login.html")


# STUDENT AUTH
@app.route("/student-auth", methods=["POST"])
def student_auth():
    return redirect(url_for("student_login"))


# STUDENT REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        college = request.form.get("college", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([name, college, email, password]):
            flash("Please fill in all fields.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match!", "error")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return render_template("register.html")

        conn = get_db()

        try:

            hashed_password = generate_password_hash(password)

            conn.execute(
                """
                INSERT INTO students
                (name, college, email, password)
                VALUES (?, ?, ?, ?)
                """,
                (name, college, email, hashed_password)
            )

            conn.commit()

            flash(
                "Registration successful! Please login.",
                "success"
            )

            return redirect(url_for("student_login"))

        except sqlite3.IntegrityError:

            flash(
                "Email already registered. Please login.",
                "error"
            )

        finally:
            conn.close()

    return render_template("register.html")


# STUDENT DASHBOARD
@app.route("/student")
def student():

    if "student_id" not in session or session.get("admin"):
        return redirect(url_for("student_login"))

    conn = get_db()

    complaints = conn.execute(
        """
        SELECT id, title, department, status, description, year
        FROM complaints
        WHERE student_id=?
        ORDER BY id DESC
        """,
        (session["student_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "student.html",
        complaints=complaints
    )


# NORMAL COMPLAINT SUBMISSION
@app.route("/submit", methods=["POST"])
def submit():

    if "student_id" not in session or session.get("admin"):
        return redirect(url_for("student_login"))

    title = request.form.get("title", "").strip()
    department = request.form.get("department", "").strip()
    year = request.form.get("year", "").strip()
    description = request.form.get("description", "").strip()

    allowed_years = [
        "1st Year",
        "2nd Year",
        "3rd Year",
        "4th Year"
    ]

    if (
        not title
        or not department
        or not description
        or year not in allowed_years
    ):
        flash("Please fill in all complaint details correctly.", "error")
        return redirect(url_for("student"))

    created_at = get_india_time()

    conn = get_db()

    conn.execute(
        """
        INSERT INTO complaints
        (student_id, title, department, description,
         is_anonymous, created_at, year)
        VALUES (?, ?, ?, ?, 0, ?, ?)
        """,
        (
            session["student_id"],
            title,
            department,
            description,
            created_at,
            year
        )
    )

    conn.commit()
    conn.close()

    flash("Complaint submitted successfully!", "success")

    return redirect(url_for("student"))


# ANONYMOUS COMPLAINT
@app.route("/anonymous", methods=["GET", "POST"])
def anonymous():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        department = request.form.get("department", "").strip()
        description = request.form.get("description", "").strip()

        if not title or not department or not description:
            flash("Please fill in all complaint details.", "error")
            return render_template("anonymous.html")

        conn = get_db()

        tracking_code = generate_tracking_code(conn)
        created_at = get_india_time()

        conn.execute(
            """
            INSERT INTO complaints
            (student_id, title, department, description,
             tracking_code, is_anonymous, created_at)
            VALUES (NULL, ?, ?, ?, ?, 1, ?)
            """,
            (
                title,
                department,
                description,
                tracking_code,
                created_at
            )
        )

        conn.commit()
        conn.close()

        return render_template(
            "anonymous.html",
            submitted=True,
            tracking_code=tracking_code
        )

    return render_template("anonymous.html")


# TRACK ANONYMOUS COMPLAINT
@app.route("/track-anonymous", methods=["GET", "POST"])
def track_anonymous():

    complaint = None

    if request.method == "POST":

        tracking_code = request.form.get(
            "tracking_code", ""
        ).strip().upper()

        conn = get_db()

        complaint = conn.execute(
            """
            SELECT title, department, status, tracking_code
            FROM complaints
            WHERE tracking_code=? AND is_anonymous=1
            """,
            (tracking_code,)
        ).fetchone()

        conn.close()

        if not complaint:
            flash(
                "Invalid tracking ID. Please check and try again.",
                "error"
            )

    return render_template(
        "track_anonymous.html",
        complaint=complaint
    )


# ADMIN LOGIN
@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username == "admin" and password == "admin123":

            session.clear()
            session["admin"] = True

            return redirect(url_for("admin"))

        flash("Invalid admin login.", "error")

    return render_template("admin_login.html")


# ADMIN DASHBOARD
@app.route("/admin")
def admin():

    if not session.get("admin") or "student_id" in session:
        return redirect(url_for("admin_login"))

    conn = get_db()

    complaints = conn.execute(
        """
        SELECT complaints.id, complaints.title,
        complaints.department, complaints.status,
        complaints.description, complaints.tracking_code,
        complaints.is_anonymous, complaints.created_at,
        complaints.year,

        CASE
            WHEN complaints.is_anonymous=1 THEN 'Anonymous'
            ELSE students.name
        END AS name,

        CASE
            WHEN complaints.is_anonymous=1 THEN 'Hidden'
            ELSE students.college
        END AS college

        FROM complaints

        LEFT JOIN students
        ON complaints.student_id=students.id

        ORDER BY complaints.id DESC
        """
    ).fetchall()

    conn.close()

    return render_template(
        "admin.html",
        complaints=complaints
    )


# UPDATE COMPLAINT STATUS
@app.route("/update/<int:complaint_id>", methods=["POST"])
def update(complaint_id):

    if not session.get("admin") or "student_id" in session:
        return redirect(url_for("admin_login"))

    status = request.form.get("status", "")

    if status not in [
        "Pending",
        "In Progress",
        "Resolved"
    ]:
        return redirect(url_for("admin"))

    conn = get_db()

    conn.execute(
        "UPDATE complaints SET status=? WHERE id=?",
        (status, complaint_id)
    )

    conn.commit()
    conn.close()

    flash("Complaint status updated.", "success")

    return redirect(url_for("admin"))


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# INITIALIZE DATABASE
create_tables()


if __name__ == "__main__":
    app.run(debug=False)