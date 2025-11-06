#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

echo "Running safety check for known security vulnerabilities in dependencies..."

# Requires requirements.txt to be present
if [ ! -f requirements.txt ]; then
    echo "Error: requirements.txt not found! Cannot run safety check." >&2
    exit 1
fi

# Scan dependencies specified in requirements.txt
# --full-report: Provides detailed output
# Consider adding --fail-on-vulnerability or checking the exit code
# depending on CI/CD requirements.
safety check -r requirements.txt --full-report

echo "\nSafety check completed." 