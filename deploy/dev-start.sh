#!/bin/bash
#
# Camera Management System - Development Server
# ==============================================
# Quick start script for local development
#

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"

cd "$APP_DIR"

echo -e "${BLUE}Starting Camera Management System (Development Mode)${NC}"
echo -e "========================================================\n"

# Check if virtual environment exists
if [[ ! -d "venv" ]]; then
    echo -e "${BLUE}Creating virtual environment...${NC}"
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install/update dependencies
echo -e "${BLUE}Installing dependencies...${NC}"
pip install -r requirements.txt --quiet

# Set development environment
export FLASK_DEBUG=true
export FLASK_ENV=development

echo -e "\n${GREEN}Starting Flask development server...${NC}"
echo -e "Access at: ${BLUE}http://localhost:5000${NC}"
echo -e "Press Ctrl+C to stop\n"

# Run the application
python app.py
