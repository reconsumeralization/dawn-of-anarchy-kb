#!/bin/bash

# Basic Deployment Script Placeholder for Dawn of Anarchy KB
# This is a simplified example and needs adaptation for your specific server environment.

# Exit immediately if a command exits with a non-zero status.
set -e

# Variables (Customize these)
PROJECT_DIR="/path/to/your/shopifymcpfiles" # Absolute path on the server
VENV_DIR="${PROJECT_DIR}/.venv" # Path to your virtual environment
LOG_FILE="/var/log/doa_kb/deploy.log" # Deployment log file
SERVICE_NAME="doa-kb" # Systemd service name (example)
GIT_BRANCH="main" # Branch to deploy

# --- Deployment Steps ---

echo "Starting deployment at $(date)" | tee -a $LOG_FILE

# 1. Navigate to project directory
cd "$PROJECT_DIR" || exit
echo "Changed directory to $PROJECT_DIR" | tee -a $LOG_FILE

# 2. Pull latest changes from Git
echo "Pulling latest changes from branch '$GIT_BRANCH'..." | tee -a $LOG_FILE
git checkout $GIT_BRANCH
git pull origin $GIT_BRANCH | tee -a $LOG_FILE

# 3. Activate virtual environment
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate" || { echo "Failed to activate venv"; exit 1; }
echo "Activated virtual environment" | tee -a $LOG_FILE

# 4. Install/update dependencies
echo "Installing/updating Python dependencies..." | tee -a $LOG_FILE
pip install -r requirements.txt | tee -a $LOG_FILE

# 5. Run database migrations (if applicable)
# echo "Running database migrations..." | tee -a $LOG_FILE
# flask db upgrade # Example using Flask-Migrate

# 6. Collect static files (if applicable, Flask usually serves them in dev)
# echo "Collecting static files..." | tee -a $LOG_FILE
# python manage.py collectstatic --noinput # Example for Django-like setup

# 7. Restart application server (e.g., Gunicorn/uWSGI via systemd)
echo "Restarting application service ($SERVICE_NAME)..." | tee -a $LOG_FILE
sudo systemctl restart $SERVICE_NAME || { echo "Failed to restart service $SERVICE_NAME"; exit 1; }

# 8. Check service status (optional)
sleep 5 # Give the service a moment to start
echo "Checking service status..." | tee -a $LOG_FILE
sudo systemctl status $SERVICE_NAME --no-pager | tee -a $LOG_FILE

echo "Deployment finished successfully at $(date)" | tee -a $LOG_FILE

exit 0 