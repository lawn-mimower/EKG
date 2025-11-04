-- ============================================================================
-- Cognitive Knowledge Fabric PoC - MySQL Setup
-- ============================================================================
-- This script creates the database schema and loads sample data
-- Run this script after connecting to the MySQL database
-- ============================================================================

-- Drop existing tables if they exist (for clean setup)
DROP TABLE IF EXISTS project_managers;
DROP TABLE IF EXISTS projects;
DROP TABLE IF EXISTS employees;

-- ============================================================================
-- CREATE TABLES
-- ============================================================================

-- Employees table
CREATE TABLE employees (
    emp_id INT PRIMARY KEY,
    emp_name VARCHAR(100) NOT NULL,
    gender VARCHAR(10),
    department VARCHAR(50)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Projects table
CREATE TABLE projects (
    project_id VARCHAR(10) PRIMARY KEY,
    project_name VARCHAR(100) NOT NULL,
    status VARCHAR(20)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Project Managers table (junction table)
CREATE TABLE project_managers (
    assignment_id INT PRIMARY KEY,
    project_id VARCHAR(10) NOT NULL,
    manager_emp_id INT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id),
    FOREIGN KEY (manager_emp_id) REFERENCES employees(emp_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- INSERT SAMPLE DATA
-- ============================================================================

-- Insert Employees
-- Note: These match the employees mentioned in the meeting notes
INSERT INTO employees (emp_id, emp_name, gender, department) VALUES
    (101, 'Bob Smith', 'Male', 'Legal'),
    (102, 'Jane Doe', 'Female', 'Engineering'),
    (103, 'Mark Wilson', 'Male', 'Engineering'),
    (104, 'Sarah Johnson', 'Female', 'Product'),
    (105, 'Michael Chen', 'Male', 'Engineering'),
    (106, 'Emily Rodriguez', 'Female', 'Legal'),
    (107, 'David Kim', 'Male', 'Product'),
    (108, 'Lisa Anderson', 'Female', 'Engineering');

-- Insert Projects
INSERT INTO projects (project_id, project_name, status) VALUES
    ('P-ALPHA', 'Project Alpha', 'on-track'),
    ('P-PHOENIX', 'Project Phoenix', 'at-risk'),
    ('P-GAMMA', 'Project Gamma', 'on-track'),
    ('P-DELTA', 'Project Delta', 'completed');

-- Insert Project Manager Assignments
-- Note: Sarah Johnson (104) manages 2 projects - she's the top female PM
-- Jane Doe (102) manages Project Alpha (referenced in meeting notes)
INSERT INTO project_managers (assignment_id, project_id, manager_emp_id) VALUES
    (1, 'P-ALPHA', 102),    -- Jane Doe manages Project Alpha
    (2, 'P-PHOENIX', 101),  -- Bob Smith manages Project Phoenix
    (3, 'P-GAMMA', 104),    -- Sarah Johnson manages Project Gamma
    (4, 'P-DELTA', 104);    -- Sarah Johnson also manages Project Delta

-- ============================================================================
-- VERIFICATION QUERIES (Optional - for testing)
-- ============================================================================

-- Verify data was inserted correctly
SELECT 'Employees Count' as check_type, COUNT(*) as count FROM employees
UNION ALL
SELECT 'Projects Count', COUNT(*) FROM projects
UNION ALL
SELECT 'Project Managers Count', COUNT(*) FROM project_managers;

-- Show all employees with their departments
SELECT emp_id, emp_name, gender, department FROM employees ORDER BY emp_id;

-- Show all projects with their status
SELECT project_id, project_name, status FROM projects ORDER BY project_id;

-- Show project manager assignments
SELECT
    pm.assignment_id,
    e.emp_name as manager_name,
    p.project_name,
    p.status
FROM project_managers pm
JOIN employees e ON pm.manager_emp_id = e.emp_id
JOIN projects p ON pm.project_id = p.project_id
ORDER BY pm.assignment_id;

-- Show which female employee manages the most projects (answer: Sarah Johnson with 2 projects)
SELECT
    e.emp_name,
    e.gender,
    COUNT(pm.project_id) as projects_managed
FROM employees e
JOIN project_managers pm ON e.emp_id = pm.manager_emp_id
WHERE e.gender = 'Female'
GROUP BY e.emp_id, e.emp_name, e.gender
ORDER BY projects_managed DESC;

-- ============================================================================
-- NOTES
-- ============================================================================
-- The sample data is designed to support the following test queries:
-- 1. "Which female employee manages the most projects?"
--    Answer: Sarah Johnson (manages 2 projects)
--
-- 2. "What concerns were raised by Jane Doe?"
--    Answer: Will be found in the meeting notes TXT file
--
-- 3. "Who attended the meeting on November 4th?"
--    Answer: Will be found in the meeting notes TXT file
-- ============================================================================
