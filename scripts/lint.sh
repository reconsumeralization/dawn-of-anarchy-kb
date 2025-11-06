#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

# Define directories to check
CHECK_DIRS="src tests"

# Run linters
echo "Running flake8..."
flake8 $CHECK_DIRS

echo "\nRunning black check..."
black --check $CHECK_DIRS

echo "\nRunning isort check..."
isort --check $CHECK_DIRS

echo "\nLinting checks passed!" 