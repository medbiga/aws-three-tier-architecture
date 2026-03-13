"""
AWS Three-Tier Architecture - Flask Application
A simple task management API demonstrating a three-tier web architecture on AWS.
"""

import os
from flask import Flask, jsonify, request, render_template
import pymysql

app = Flask(__name__)

# Database configuration from environment variables
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "admin"),
    "password": os.environ.get("DB_PASSWORD", "changeme"),
    "database": os.environ.get("DB_NAME", "taskdb"),
    "port": int(os.environ.get("DB_PORT", 3306)),
    "cursorclass": pymysql.cursors.DictCursor,
}


def get_db_connection():
    """Create and return a database connection."""
    return pymysql.connect(**DB_CONFIG)


def init_db():
    """Initialize the database schema."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    status ENUM('pending', 'in_progress', 'completed') DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """)
        conn.commit()
    finally:
        conn.close()


# ---------- Health Check ----------

@app.route("/health")
def health_check():
    """Health check endpoint for ALB target group."""
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify({"status": "healthy", "database": "connected"}), 200
    except Exception as e:
        return jsonify({"status": "unhealthy", "database": str(e)}), 500


# ---------- Web Tier (serves HTML) ----------

@app.route("/")
def index():
    """Serve the main page."""
    return render_template("index.html")


# ---------- App Tier (API endpoints) ----------

@app.route("/api/tasks", methods=["GET"])
def get_tasks():
    """Retrieve all tasks."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM tasks ORDER BY created_at DESC")
            tasks = cursor.fetchall()
            # Convert datetime objects to strings for JSON serialization
            for task in tasks:
                task["created_at"] = str(task["created_at"])
                task["updated_at"] = str(task["updated_at"])
        return jsonify(tasks), 200
    finally:
        conn.close()


@app.route("/api/tasks", methods=["POST"])
def create_task():
    """Create a new task."""
    data = request.get_json()
    if not data or not data.get("title"):
        return jsonify({"error": "Title is required"}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tasks (title, description) VALUES (%s, %s)",
                (data["title"], data.get("description", "")),
            )
        conn.commit()
        return jsonify({"message": "Task created", "id": cursor.lastrowid}), 201
    finally:
        conn.close()


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    """Update a task's status."""
    data = request.get_json()
    if not data or not data.get("status"):
        return jsonify({"error": "Status is required"}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE tasks SET status = %s WHERE id = %s",
                (data["status"], task_id),
            )
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Task not found"}), 404
        return jsonify({"message": "Task updated"}), 200
    finally:
        conn.close()


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    """Delete a task."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Task not found"}), 404
        return jsonify({"message": "Task deleted"}), 200
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
