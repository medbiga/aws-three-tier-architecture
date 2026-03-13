-- ============================================================
-- Database Initialization Script
-- Run this after RDS instance is available.
-- Connect via: mysql -h <RDS_ENDPOINT> -u admin -p
-- ============================================================

CREATE DATABASE IF NOT EXISTS taskdb;
USE taskdb;

CREATE TABLE IF NOT EXISTS tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    status ENUM('pending', 'in_progress', 'completed') DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Insert sample data to verify the setup works
INSERT INTO tasks (title, description, status) VALUES
    ('Configure VPC', 'Set up VPC with public and private subnets', 'completed'),
    ('Deploy ALB', 'Create Application Load Balancer in public subnets', 'in_progress'),
    ('Set up RDS', 'Launch MySQL RDS in private subnets', 'pending');

SELECT '=== Database initialized successfully ===' AS status;
