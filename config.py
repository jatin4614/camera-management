import os

# Base paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Prometheus configuration
PROMETHEUS_TARGETS_DIR = '/etc/prometheus/targets'
PROMETHEUS_RELOAD_URL = 'http://localhost:9090/-/reload'

# Data files
USERS_FILE = os.path.join(BASE_DIR, 'users.json')
PENDING_CHANGES_FILE = os.path.join(BASE_DIR, 'pending_changes.json')

# Flask configuration
SECRET_KEY = os.environ.get('SECRET_KEY', 'change-this-in-production-camera-mgmt-2024')
DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true'

# Server configuration
HOST = '0.0.0.0'
PORT = 5000
