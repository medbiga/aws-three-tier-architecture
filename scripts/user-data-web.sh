#!/bin/bash
# ============================================================
# EC2 User Data Script - Web/App Tier
# This script runs automatically when the EC2 instance launches.
# It installs dependencies and starts the Flask application.
# ============================================================

set -e

# Update system packages
yum update -y

# Install Python 3 and pip
yum install -y python3 python3-pip git

# Create application directory
mkdir -p /opt/taskmanager
cd /opt/taskmanager

# Clone the application (replace with your repo URL)
# git clone https://github.com/YOUR_USERNAME/aws-three-tier-architecture.git .
# For now, we'll create the app inline for the walkthrough

# Copy app files (these will be placed via the deployment step)
# In production, you'd pull from git or S3

# Install Python dependencies
pip3 install flask pymysql gunicorn

# Create a systemd service for the application
cat > /etc/systemd/system/taskmanager.service << 'EOF'
[Unit]
Description=Task Manager Flask Application
After=network.target

[Service]
Type=simple
User=ec2-user
WorkingDirectory=/opt/taskmanager
Environment=DB_HOST=YOUR_RDS_ENDPOINT
Environment=DB_USER=admin
Environment=DB_PASSWORD=YOUR_DB_PASSWORD
Environment=DB_NAME=taskdb
Environment=DB_PORT=3306
ExecStart=/usr/local/bin/gunicorn --bind 0.0.0.0:5000 --workers 2 app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

# Enable and start the service
systemctl daemon-reload
systemctl enable taskmanager
systemctl start taskmanager

echo "=== Task Manager deployment complete ==="
