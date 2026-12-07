-- Employee Attendance Management System Database Schema

CREATE DATABASE IF NOT EXISTS attendance_db;
USE attendance_db;

-- Table 1: Employees
CREATE TABLE IF NOT EXISTS employees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    emp_code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 2: Daily Verification Codes
CREATE TABLE IF NOT EXISTS daily_codes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code_date DATE NOT NULL UNIQUE,
    verification_code VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 3: Employee Attendance Records
CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    attendance_date DATE NOT NULL,
    login_time TIME NOT NULL,
    logout_time TIME NULL,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
    UNIQUE KEY unique_employee_date (employee_id, attendance_date)
);

-- Sample Employee Records for Demonstration
INSERT IGNORE INTO employees (emp_code, name, department, username, password) VALUES
('EMP001', 'John Doe', 'IT', 'emp1', 'emp123'),
('EMP002', 'Jane Smith', 'HR', 'emp2', 'emp234');
