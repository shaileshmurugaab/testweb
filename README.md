# Employee Attendance Management System

A simple, beginner-friendly college examination project built with **HTML5 (plain HTML only, no CSS/JS)**, **Python Flask**, **MySQL (`mysql-connector-python`)**, and **`qrcode`**.

## Project Structure

- `app.py` - Flask backend handling Admin & Employee login, daily QR code generation, and attendance recording.
- `schema.sql` - MySQL database and tables (`employees`, `daily_codes`, `attendance`) with sample employee records.
- `requirements.txt` - Python dependencies (`Flask`, `mysql-connector-python`, `qrcode[pil]`).
- `templates/` - Plain HTML5 pages:
  - `index.html`
  - `admin_login.html`
  - `admin_dashboard.html`
  - `admin_attendance.html`
  - `employee_login.html`
  - `employee_register.html`
  - `employee_dashboard.html`

## Setup Instructions (Visual Studio Code)

### 1. Create the MySQL Database

Open MySQL Workbench or MySQL Command Line Client and run `schema.sql`:

```sql
SOURCE d:/rough/employee_attendance_system/schema.sql;
```

Or copy and execute the contents of `schema.sql` directly in MySQL Workbench.

### 2. Configure Database Credentials (if needed)

By default, `app.py` connects using:
- Host: `localhost`
- Port: `3306`
- User: `root`
- Password: `""` (empty)
- Database: `attendance_db`

If your MySQL root user has a password, either update `DB_CONFIG` in `app.py` or set environment variables in PowerShell before running:

```powershell
$env:DB_PASSWORD = "your_mysql_password"
```

### 3. Install Python Dependencies

Open the terminal in Visual Studio Code inside `d:\rough\employee_attendance_system` and run:

```powershell
pip install -r requirements.txt
```

### 4. Run the Application

```powershell
python app.py
```

Open your browser and go to: `http://127.0.0.1:5000`

## Demo Credentials

### Admin
- **Username:** `admin`
- **Password:** `admin123`

### Sample Employees (seeded by `schema.sql`)
- **Employee 1:** Username `emp1`, Password `emp123` (`EMP001` - John Doe)
- **Employee 2:** Username `emp2`, Password `emp234` (`EMP002` - Jane Smith)

New employees can also register using the **Employee Registration** link on the home page.
