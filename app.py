from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "complaint_project_demo_key"

DATABASE = "complaints.db"


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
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
            FOREIGN KEY(student_id) REFERENCES students(id)
        )
    """)

    conn.commit()
    conn.close()


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO students (name, email, password) VALUES (?, ?, ?)",
                (name, email, password)
            )
            conn.commit()
            flash("Registration successful! Please login.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email already registered.")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()
        student = conn.execute(
            "SELECT * FROM students WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if student and check_password_hash(student["password"], password):
            session["student_id"] = student["id"]
            session["student_name"] = student["name"]
            return redirect(url_for("student"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/student")
def student():
    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    complaints = conn.execute(
        "SELECT id, title, department, status, description "
        "FROM complaints WHERE student_id = ?",
        (session["student_id"],)
    ).fetchall()
    conn.close()

    return render_template("student.html", complaints=complaints)


@app.route("/submit", methods=["POST"])
def submit():
    if "student_id" not in session:
        return redirect(url_for("login"))

    title = request.form["title"]
    department = request.form["department"]
    description = request.form["description"]

    conn = get_db()
    conn.execute(
        "INSERT INTO complaints (student_id, title, department, description) "
        "VALUES (?, ?, ?, ?)",
        (session["student_id"], title, department, description)
    )
    conn.commit()
    conn.close()

    flash("Complaint submitted successfully!")
    return redirect(url_for("student"))


@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username == "admin" and password == "admin123":
            session["admin"] = True
            return redirect(url_for("admin"))

        flash("Invalid admin login.")

    return render_template("admin_login.html")


@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    conn = get_db()
    complaints = conn.execute("""
        SELECT complaints.id, complaints.title,
        complaints.department, complaints.status,
        complaints.description, students.name
        FROM complaints
        JOIN students ON complaints.student_id = students.id
        ORDER BY complaints.id DESC
    """).fetchall()
    conn.close()

    return render_template("admin.html", complaints=complaints)


@app.route("/update/<int:complaint_id>", methods=["POST"])
def update(complaint_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    status = request.form["status"]

    if status not in ["Pending", "In Progress", "Resolved"]:
        return redirect(url_for("admin"))

    conn = get_db()
    conn.execute(
        "UPDATE complaints SET status = ? WHERE id = ?",
        (status, complaint_id)
    )
    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


create_tables()

if __name__ == "__main__":
    app.run(debug=False)
