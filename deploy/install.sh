#!/bin/bash
#
# Camera Management System - Installation Script
# ================================================
# This script installs and configures the Camera Management System
# Run as root or with sudo
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="camera-management"
APP_DIR="/opt/camera-management"
DATA_DIR="/opt/camera-management/data"
LOG_DIR="/var/log/camera-management"
SERVICE_USER="camera-mgmt"
SERVICE_GROUP="camera-mgmt"
PROMETHEUS_TARGETS_DIR="/etc/prometheus/targets"

# Functions
print_header() {
    echo -e "\n${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}\n"
}

print_success() {
    echo -e "${GREEN}[OK]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root or with sudo"
        exit 1
    fi
}

check_os() {
    if [[ -f /etc/os-release ]]; then
        . /etc/os-release
        OS=$ID
        VERSION=$VERSION_ID
        print_info "Detected OS: $PRETTY_NAME"
    else
        print_error "Cannot detect OS. This script supports Debian/Ubuntu and RHEL/CentOS."
        exit 1
    fi
}

install_dependencies() {
    print_header "Installing System Dependencies"

    case $OS in
        ubuntu|debian)
            apt-get update
            apt-get install -y python3 python3-pip python3-venv python3-dev \
                              build-essential libffi-dev curl wget
            ;;
        centos|rhel|rocky|almalinux|fedora)
            if command -v dnf &> /dev/null; then
                dnf install -y python3 python3-pip python3-devel gcc libffi-devel curl wget
            else
                yum install -y python3 python3-pip python3-devel gcc libffi-devel curl wget
            fi
            ;;
        *)
            print_warning "Unknown OS: $OS. Attempting to continue..."
            ;;
    esac

    print_success "System dependencies installed"
}

create_user() {
    print_header "Creating Service User"

    if id "$SERVICE_USER" &>/dev/null; then
        print_warning "User $SERVICE_USER already exists"
    else
        useradd --system --no-create-home --shell /usr/sbin/nologin $SERVICE_USER
        print_success "Created user: $SERVICE_USER"
    fi
}

create_directories() {
    print_header "Creating Directories"

    # Application directory
    mkdir -p $APP_DIR
    mkdir -p $DATA_DIR
    mkdir -p $LOG_DIR

    # Prometheus targets directory
    mkdir -p $PROMETHEUS_TARGETS_DIR

    print_success "Created directories"
}

copy_application() {
    print_header "Copying Application Files"

    # Get the directory where the install script is located
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    SOURCE_DIR="$(dirname "$SCRIPT_DIR")"

    # Copy application files
    cp -r "$SOURCE_DIR/app.py" $APP_DIR/
    cp -r "$SOURCE_DIR/config.py" $APP_DIR/
    cp -r "$SOURCE_DIR/requirements.txt" $APP_DIR/
    cp -r "$SOURCE_DIR/utils" $APP_DIR/
    cp -r "$SOURCE_DIR/templates" $APP_DIR/
    cp -r "$SOURCE_DIR/static" $APP_DIR/

    # Copy data files if they exist, otherwise create defaults
    if [[ -f "$SOURCE_DIR/users.json" ]]; then
        cp "$SOURCE_DIR/users.json" $DATA_DIR/
    else
        echo '{"admin":{"password_hash":"$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.V4ferE/EaH5mLy","role":"admin"}}' > $DATA_DIR/users.json
    fi

    if [[ -f "$SOURCE_DIR/pending_changes.json" ]]; then
        cp "$SOURCE_DIR/pending_changes.json" $DATA_DIR/
    else
        echo '[]' > $DATA_DIR/pending_changes.json
    fi

    print_success "Application files copied"
}

setup_virtualenv() {
    print_header "Setting Up Python Virtual Environment"

    python3 -m venv $APP_DIR/venv
    source $APP_DIR/venv/bin/activate

    pip install --upgrade pip
    pip install -r $APP_DIR/requirements.txt

    deactivate

    print_success "Virtual environment created and dependencies installed"
}

configure_application() {
    print_header "Configuring Application"

    # Create production config
    cat > $APP_DIR/config.py << 'EOF'
import os
import secrets

# Flask Configuration
SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

# Server Configuration
HOST = os.environ.get('HOST', '0.0.0.0')
PORT = int(os.environ.get('PORT', 5000))

# File Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('DATA_DIR', '/opt/camera-management/data')
USERS_FILE = os.path.join(DATA_DIR, 'users.json')
PENDING_FILE = os.path.join(DATA_DIR, 'pending_changes.json')

# Prometheus Configuration
PROMETHEUS_TARGETS_DIR = os.environ.get('PROMETHEUS_TARGETS_DIR', '/etc/prometheus/targets')
PROMETHEUS_RELOAD_URL = os.environ.get('PROMETHEUS_RELOAD_URL', 'http://localhost:9090/-/reload')
EOF

    print_success "Application configured for production"
}

set_permissions() {
    print_header "Setting Permissions"

    # Set ownership
    chown -R $SERVICE_USER:$SERVICE_GROUP $APP_DIR
    chown -R $SERVICE_USER:$SERVICE_GROUP $LOG_DIR
    chown -R $SERVICE_USER:$SERVICE_GROUP $PROMETHEUS_TARGETS_DIR

    # Set permissions
    chmod 750 $APP_DIR
    chmod 750 $DATA_DIR
    chmod 640 $DATA_DIR/*.json
    chmod 755 $LOG_DIR

    print_success "Permissions set"
}

install_service() {
    print_header "Installing Systemd Service"

    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

    cp "$SCRIPT_DIR/camera-management.service" /etc/systemd/system/

    systemctl daemon-reload
    systemctl enable camera-management

    print_success "Systemd service installed and enabled"
}

configure_firewall() {
    print_header "Configuring Firewall"

    if command -v ufw &> /dev/null; then
        ufw allow 5000/tcp comment "Camera Management System"
        print_success "UFW rule added for port 5000"
    elif command -v firewall-cmd &> /dev/null; then
        firewall-cmd --permanent --add-port=5000/tcp
        firewall-cmd --reload
        print_success "Firewalld rule added for port 5000"
    else
        print_warning "No firewall detected. Please manually open port 5000 if needed."
    fi
}

start_service() {
    print_header "Starting Service"

    systemctl start camera-management

    # Wait for service to start
    sleep 3

    if systemctl is-active --quiet camera-management; then
        print_success "Camera Management System is running"
    else
        print_error "Service failed to start. Check logs with: journalctl -u camera-management"
        exit 1
    fi
}

print_summary() {
    print_header "Installation Complete!"

    # Get IP address
    IP=$(hostname -I | awk '{print $1}')

    echo -e "${GREEN}Camera Management System has been installed successfully!${NC}\n"
    echo -e "Access the application at: ${BLUE}http://$IP:5000${NC}"
    echo -e ""
    echo -e "${YELLOW}Default Credentials:${NC}"
    echo -e "  Username: ${BLUE}admin${NC}"
    echo -e "  Password: ${BLUE}admin123${NC}"
    echo -e ""
    echo -e "${RED}IMPORTANT: Change the default password after first login!${NC}"
    echo -e ""
    echo -e "${YELLOW}Useful Commands:${NC}"
    echo -e "  Check status:    ${BLUE}sudo systemctl status camera-management${NC}"
    echo -e "  View logs:       ${BLUE}sudo journalctl -u camera-management -f${NC}"
    echo -e "  Restart service: ${BLUE}sudo systemctl restart camera-management${NC}"
    echo -e "  Stop service:    ${BLUE}sudo systemctl stop camera-management${NC}"
    echo -e ""
    echo -e "${YELLOW}File Locations:${NC}"
    echo -e "  Application:     ${BLUE}$APP_DIR${NC}"
    echo -e "  Data files:      ${BLUE}$DATA_DIR${NC}"
    echo -e "  Logs:            ${BLUE}$LOG_DIR${NC}"
    echo -e "  Service file:    ${BLUE}/etc/systemd/system/camera-management.service${NC}"
    echo -e ""
}

# Main installation flow
main() {
    print_header "Camera Management System Installer"

    check_root
    check_os
    install_dependencies
    create_user
    create_directories
    copy_application
    setup_virtualenv
    configure_application
    set_permissions
    install_service
    configure_firewall
    start_service
    print_summary
}

# Run main function
main "$@"
