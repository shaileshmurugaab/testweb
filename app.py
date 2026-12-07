from datetime import date, datetime
import io
import os
import secrets
import string
import threading

from flask import (
    Flask,
    make_response,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
import mysql.connector
from mysql.connector import Error
import qrcode

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "attendance_demo_secret_key")

# MySQL Database Configuration (update password if your MySQL root user has one)
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "attendance_db"),
}

# Fixed Admin Credentials for Demonstration
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


def get_db_connection():
    """Create and return a new MySQL database connection."""
    return mysql.connector.connect(**DB_CONFIG)


_db_init_lock = threading.Lock()
_db_initialized = False


def init_db():
    """Create database tables and seed sample employees if empty."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS employees (
                id INT AUTO_INCREMENT PRIMARY KEY,
                emp_code VARCHAR(20) NOT NULL UNIQUE,
                name VARCHAR(100) NOT NULL,
                department VARCHAR(100) NOT NULL,
                username VARCHAR(50) NOT NULL UNIQUE,
                password VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_codes (
                id INT AUTO_INCREMENT PRIMARY KEY,
                code_date DATE NOT NULL UNIQUE,
                verification_code VARCHAR(20) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                employee_id INT NOT NULL,
                attendance_date DATE NOT NULL,
                login_time TIME NOT NULL,
                logout_time TIME NULL,
                FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
                UNIQUE KEY unique_employee_date (employee_id, attendance_date)
            )
            """
        )
        cursor.execute("SELECT COUNT(*) FROM employees")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                """
                INSERT IGNORE INTO employees (emp_code, name, department, username, password) VALUES
                ('EMP001', 'John Doe', 'IT', 'emp1', 'emp123'),
                ('EMP002', 'Jane Smith', 'HR', 'emp2', 'emp234')
                """
            )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


@app.before_request
def ensure_db_initialized():
    """Initialize required MySQL tables once on first request."""
    global _db_initialized
    if _db_initialized:
        return
    with _db_init_lock:
        if not _db_initialized:
            init_db()
            _db_initialized = True


def generate_random_code(length=6):
    """Generate a random uppercase alphanumeric verification code."""
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def get_or_create_daily_code(today):
    """Fetch today's verification code from MySQL, or generate and store a new one."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT verification_code FROM daily_codes WHERE code_date = %s",
            (today,),
        )
        row = cursor.fetchone()
        if row:
            return row["verification_code"]

        new_code = generate_random_code()
        try:
            cursor.execute(
                "INSERT INTO daily_codes (code_date, verification_code) VALUES (%s, %s)",
                (today, new_code),
            )
            conn.commit()
            return new_code
        except Error:
            # Handle concurrent request inserting today's code first
            conn.rollback()
            cursor.execute(
                "SELECT verification_code FROM daily_codes WHERE code_date = %s",
                (today,),
            )
            row = cursor.fetchone()
            if row:
                return row["verification_code"]
            raise
    finally:
        cursor.close()
        conn.close()


def get_today_code(today):
    """Return today's verification code if it has been generated, else None."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT verification_code FROM daily_codes WHERE code_date = %s",
            (today,),
        )
        row = cursor.fetchone()
        return row["verification_code"] if row else None
    finally:
        cursor.close()
        conn.close()


def format_time_value(value):
    """Format MySQL TIME/timedelta values cleanly as HH:MM:SS."""
    if value is None:
        return None
    total_seconds = getattr(value, "seconds", None)
    if total_seconds is not None:
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return str(value)


@app.route("/")
def index():
    """Render the home page with links to Admin and Employee portals."""
    return render_template("index.html")


# -------------------- ADMIN ROUTES --------------------


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Handle admin login."""
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session.clear()
            session["is_admin"] = True
            return redirect(url_for("admin_dashboard"))
        error = "Invalid admin username or password."

    return render_template("admin_login.html", error=error)


@app.route("/admin/dashboard")
def admin_dashboard():
    """Display the Admin Dashboard with today's date, verification code, and QR code."""
    if not session.get("is_admin"):
        return redirect(url_for("admin_login"))

    today = date.today()
    verification_code = get_or_create_daily_code(today)

    return render_template(
        "admin_dashboard.html",
        today_date=today.strftime("%Y-%m-%d"),
        verification_code=verification_code,
    )


@app.route("/admin/qr-code")
def admin_qr_code():
    """Generate and serve today's QR code image containing the daily verification code."""
    if not session.get("is_admin"):
        return redirect(url_for("admin_login"))

    today = date.today()
    verification_code = get_or_create_daily_code(today)

    qr_img = qrcode.make(verification_code)
    buffer = io.BytesIO()
    qr_img.save(buffer, format="PNG")
    buffer.seek(0)

    response = make_response(send_file(buffer, mimetype="image/png"))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


@app.route("/admin/attendance")
def admin_attendance():
    """Display all employee attendance records, with optional date filtering."""
    if not session.get("is_admin"):
        return redirect(url_for("admin_login"))

    filter_date = request.args.get("date", "").strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT
                a.id,
                e.emp_code,
                e.name,
                e.department,
                a.attendance_date,
                a.login_time,
                a.logout_time
            FROM attendance a
            JOIN employees e ON a.employee_id = e.id
        """
        params = ()
        if filter_date:
            query += " WHERE a.attendance_date = %s"
            params = (filter_date,)

        query += " ORDER BY a.attendance_date DESC, a.login_time DESC"
        cursor.execute(query, params)
        records = cursor.fetchall()

        for record in records:
            record["login_time"] = format_time_value(record["login_time"])
            record["logout_time"] = format_time_value(record["logout_time"])
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "admin_attendance.html",
        records=records,
        filter_date=filter_date,
    )


@app.route("/admin/logout")
def admin_logout():
    """Log out the administrator."""
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))


# -------------------- EMPLOYEE ROUTES --------------------


@app.route("/employee/register", methods=["GET", "POST"])
def employee_register():
    """Register a new employee account."""
    error = None
    success = None

    if request.method == "POST":
        emp_code = request.form.get("emp_code", "").strip()
        name = request.form.get("name", "").strip()
        department = request.form.get("department", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not all([emp_code, name, department, username, password]):
            error = "All fields are required."
        else:
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute(
                    """
                    INSERT INTO employees (emp_code, name, department, username, password)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (emp_code, name, department, username, password),
                )
                conn.commit()
                success = "Registration successful! You can now log in."
            except Error as exc:
                conn.rollback()
                error = f"Could not register employee: {exc.msg}"
            finally:
                cursor.close()
                conn.close()

    return render_template("employee_register.html", error=error, success=success)


@app.route("/employee/login", methods=["GET", "POST"])
def employee_login():
    """Handle employee login."""
    if session.get("employee_id"):
        return redirect(url_for("employee_dashboard"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, emp_code, name, department FROM employees WHERE username = %s AND password = %s",
                (username, password),
            )
            employee = cursor.fetchone()
        finally:
            cursor.close()
            conn.close()

        if employee:
            session.clear()
            session["employee_id"] = employee["id"]
            session["employee_name"] = employee["name"]
            session["employee_code"] = employee["emp_code"]
            return redirect(url_for("employee_dashboard"))

        error = "Invalid employee username or password."

    return render_template("employee_login.html", error=error)


def fetch_employee_dashboard_data(employee_id, today):
    """Fetch employee profile, today's attendance, and past attendance history."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, emp_code, name, department FROM employees WHERE id = %s",
            (employee_id,),
        )
        employee = cursor.fetchone()

        cursor.execute(
            """
            SELECT id, attendance_date, login_time, logout_time
            FROM attendance
            WHERE employee_id = %s AND attendance_date = %s
            """,
            (employee_id, today),
        )
        today_attendance = cursor.fetchone()
        if today_attendance:
            today_attendance["login_time"] = format_time_value(today_attendance["login_time"])
            today_attendance["logout_time"] = format_time_value(today_attendance["logout_time"])

        cursor.execute(
            """
            SELECT attendance_date, login_time, logout_time
            FROM attendance
            WHERE employee_id = %s
            ORDER BY attendance_date DESC
            """,
            (employee_id,),
        )
        history = cursor.fetchall()
        for row in history:
            row["login_time"] = format_time_value(row["login_time"])
            row["logout_time"] = format_time_value(row["logout_time"])

        return employee, today_attendance, history
    finally:
        cursor.close()
        conn.close()


@app.route("/employee/dashboard")
def employee_dashboard():
    """Display the Employee Dashboard for marking login/logout attendance."""
    employee_id = session.get("employee_id")
    if not employee_id:
        return redirect(url_for("employee_login"))

    today = date.today()
    employee, today_attendance, history = fetch_employee_dashboard_data(employee_id, today)
    if not employee:
        session.clear()
        return redirect(url_for("employee_login"))

    message = request.args.get("message")
    error = request.args.get("error")

    return render_template(
        "employee_dashboard.html",
        employee=employee,
        today_date=today.strftime("%Y-%m-%d"),
        today_attendance=today_attendance,
        history=history,
        message=message,
        error=error,
    )


@app.route("/employee/mark-login", methods=["POST"])
def employee_mark_login():
    """Verify the daily code and record the employee's login time in MySQL."""
    employee_id = session.get("employee_id")
    if not employee_id:
        return redirect(url_for("employee_login"))

    entered_code = request.form.get("verification_code", "").strip().upper()
    today = date.today()
    daily_code = get_today_code(today)

    if not daily_code:
        return redirect(
            url_for(
                "employee_dashboard",
                error="Today's verification code has not been generated by the Admin yet.",
            )
        )

    if entered_code != daily_code:
        return redirect(
            url_for("employee_dashboard", error="Invalid verification code. Please try again.")
        )

    now_time = datetime.now().strftime("%H:%M:%S")
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id FROM attendance WHERE employee_id = %s AND attendance_date = %s",
            (employee_id, today),
        )
        if cursor.fetchone():
            return redirect(
                url_for("employee_dashboard", error="Login attendance already marked for today.")
            )

        cursor.execute(
            """
            INSERT INTO attendance (employee_id, attendance_date, login_time)
            VALUES (%s, %s, %s)
            """,
            (employee_id, today, now_time),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return redirect(
        url_for("employee_dashboard", message=f"Login time recorded at {now_time}.")
    )


@app.route("/employee/mark-logout", methods=["POST"])
def employee_mark_logout():
    """Record the employee's logout time for today in MySQL."""
    employee_id = session.get("employee_id")
    if not employee_id:
        return redirect(url_for("employee_login"))

    today = date.today()
    now_time = datetime.now().strftime("%H:%M:%S")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, logout_time
            FROM attendance
            WHERE employee_id = %s AND attendance_date = %s
            """,
            (employee_id, today),
        )
        record = cursor.fetchone()

        if not record:
            return redirect(
                url_for("employee_dashboard", error="Please mark your login attendance first.")
            )
        if record["logout_time"] is not None:
            return redirect(
                url_for("employee_dashboard", error="Logout attendance already marked for today.")
            )

        cursor.execute(
            "UPDATE attendance SET logout_time = %s WHERE id = %s",
            (now_time, record["id"]),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return redirect(
        url_for("employee_dashboard", message=f"Logout time recorded at {now_time}.")
    )


@app.route("/employee/logout")
def employee_logout():
    """Log out the employee."""
    session.pop("employee_id", None)
    session.pop("employee_name", None)
    session.pop("employee_code", None)
    return redirect(url_for("employee_login"))


if __name__ == "__main__":
    app.run(debug=True)
