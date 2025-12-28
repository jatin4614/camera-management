#!/bin/bash
#
# Camera Management System - Uninstall Script
# =============================================
# This script removes the Camera Management System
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
LOG_DIR="/var/log/camera-management"
SERVICE_USER="camera-mgmt"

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

confirm_uninstall() {
    print_header "Camera Management System Uninstaller"

    echo -e "${YELLOW}WARNING: This will remove the Camera Management System.${NC}"
    echo -e ""
    read -p "Do you want to keep the data files (users, pending changes)? [Y/n]: " keep_data
    read -p "Do you want to keep the log files? [Y/n]: " keep_logs
    echo -e ""
    read -p "Are you sure you want to proceed with uninstallation? [y/N]: " confirm

    if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
        print_info "Uninstallation cancelled."
        exit 0
    fi
}

stop_service() {
    print_header "Stopping Service"

    if systemctl is-active --quiet camera-management 2>/dev/null; then
        systemctl stop camera-management
        print_success "Service stopped"
    else
        print_warning "Service was not running"
    fi
}

remove_service() {
    print_header "Removing Systemd Service"

    if [[ -f /etc/systemd/system/camera-management.service ]]; then
        systemctl disable camera-management 2>/dev/null || true
        rm -f /etc/systemd/system/camera-management.service
        systemctl daemon-reload
        print_success "Systemd service removed"
    else
        print_warning "Service file not found"
    fi
}

remove_application() {
    print_header "Removing Application Files"

    if [[ -d $APP_DIR ]]; then
        # Backup data if requested
        if [[ ! "$keep_data" =~ ^[Nn]$ ]]; then
            if [[ -d $APP_DIR/data ]]; then
                BACKUP_DIR="/tmp/camera-management-backup-$(date +%Y%m%d-%H%M%S)"
                mkdir -p $BACKUP_DIR
                cp -r $APP_DIR/data/* $BACKUP_DIR/ 2>/dev/null || true
                print_info "Data backed up to: $BACKUP_DIR"
            fi
        fi

        rm -rf $APP_DIR
        print_success "Application directory removed"
    else
        print_warning "Application directory not found"
    fi
}

remove_logs() {
    print_header "Removing Log Files"

    if [[ "$keep_logs" =~ ^[Nn]$ ]]; then
        if [[ -d $LOG_DIR ]]; then
            rm -rf $LOG_DIR
            print_success "Log directory removed"
        else
            print_warning "Log directory not found"
        fi
    else
        print_info "Keeping log files at: $LOG_DIR"
    fi
}

remove_user() {
    print_header "Removing Service User"

    if id "$SERVICE_USER" &>/dev/null; then
        userdel $SERVICE_USER 2>/dev/null || true
        print_success "Service user removed"
    else
        print_warning "Service user not found"
    fi
}

remove_firewall_rules() {
    print_header "Removing Firewall Rules"

    if command -v ufw &> /dev/null; then
        ufw delete allow 5000/tcp 2>/dev/null || true
        print_success "UFW rule removed"
    elif command -v firewall-cmd &> /dev/null; then
        firewall-cmd --permanent --remove-port=5000/tcp 2>/dev/null || true
        firewall-cmd --reload 2>/dev/null || true
        print_success "Firewalld rule removed"
    else
        print_warning "No firewall detected"
    fi
}

print_summary() {
    print_header "Uninstallation Complete"

    echo -e "${GREEN}Camera Management System has been removed.${NC}"
    echo -e ""

    if [[ ! "$keep_data" =~ ^[Nn]$ ]]; then
        echo -e "${YELLOW}Data backup location:${NC} $BACKUP_DIR"
    fi

    if [[ ! "$keep_logs" =~ ^[Nn]$ ]]; then
        echo -e "${YELLOW}Log files preserved at:${NC} $LOG_DIR"
    fi

    echo -e ""
    echo -e "${BLUE}Note:${NC} Prometheus target files in /etc/prometheus/targets/ were not removed."
    echo -e "Remove them manually if no longer needed."
    echo -e ""
}

# Main uninstall flow
main() {
    check_root
    confirm_uninstall
    stop_service
    remove_service
    remove_application
    remove_logs
    remove_user
    remove_firewall_rules
    print_summary
}

# Run main function
main "$@"
