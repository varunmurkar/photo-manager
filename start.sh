#!/bin/bash
# Photo Manager - Quick Start Script

cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

# Check if Photos directory exists, create if not
if [ ! -d "$HOME/Photos" ]; then
    echo "Creating Photos directory at $HOME/Photos"
    mkdir -p "$HOME/Photos"
fi

# Run the application
echo "Starting Photo Manager..."
echo "Visit http://localhost:5000 in your browser"
echo "Press Ctrl+C to stop"
echo ""

python run.py "$@"
