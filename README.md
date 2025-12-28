# Camera Management System

A web-based camera device management system with role-based access control, change approval workflow, and Prometheus integration.

## Features

- **Role-Based Access Control**
  - Admin: Full access to all devices, can approve/reject changes
  - BDE Users: Access only to devices in their assigned BDE

- **Change Approval Workflow**
  - BDE users submit change requests
  - Admin reviews, modifies if needed, and approves/rejects
  - Full change history with audit trail

- **Device Management**
  - Add, edit, and delete camera devices
  - Manage IP addresses, ports, locations, and equipment info
  - Organized by BDE (Business Development Executive)

- **Prometheus Integration**
  - Auto-updates Prometheus target files
  - Triggers Prometheus reload after changes
  - File-based service discovery

- **Modern UI**
  - Responsive design for desktop and mobile
  - Offline-capable (all assets served locally)
  - Premium look with gradients and animations

## Requirements

- Linux (Ubuntu/Debian or CentOS/RHEL)
- Python 3.8 or higher
- Prometheus (for monitoring integration)

## Quick Installation

### Automated Installation (Recommended)

```bash
# Clone or download the repository
git clone https://github.com/your-org/camera-management.git
cd camera-management

# Run the installation script as root
sudo bash deploy/install.sh
```

The installer will:
1. Install system dependencies
2. Create a dedicated service user
3. Set up the application in `/opt/camera-management`
4. Configure Python virtual environment
5. Install the systemd service
6. Configure firewall rules
7. Start the service

### Manual Installation

#### 1. Install Dependencies

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv
```

**CentOS/RHEL:**
```bash
sudo dnf install -y python3 python3-pip
```

#### 2. Create Application Directory

```bash
sudo mkdir -p /opt/camera-management
sudo mkdir -p /var/log/camera-management
```

#### 3. Copy Application Files

```bash
sudo cp -r app.py config.py utils/ templates/ static/ requirements.txt /opt/camera-management/
sudo mkdir -p /opt/camera-management/data
```

#### 4. Create Virtual Environment

```bash
cd /opt/camera-management
sudo python3 -m venv venv
sudo ./venv/bin/pip install -r requirements.txt
```

#### 5. Create Service User

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin camera-mgmt
sudo chown -R camera-mgmt:camera-mgmt /opt/camera-management
sudo chown -R camera-mgmt:camera-mgmt /var/log/camera-management
```

#### 6. Install Systemd Service

```bash
sudo cp deploy/camera-management.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable camera-management
sudo systemctl start camera-management
```

#### 7. Configure Prometheus Targets Directory

```bash
sudo mkdir -p /etc/prometheus/targets
sudo chown camera-mgmt:camera-mgmt /etc/prometheus/targets
```

## Configuration

### Environment Variables

Create `/opt/camera-management/.env` from the template:

```bash
sudo cp deploy/.env.example /opt/camera-management/.env
sudo nano /opt/camera-management/.env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | auto-generated | Flask secret key for sessions |
| `FLASK_DEBUG` | false | Enable debug mode |
| `HOST` | 0.0.0.0 | Server bind address |
| `PORT` | 5000 | Server port |
| `DATA_DIR` | /opt/camera-management/data | Data files location |
| `PROMETHEUS_TARGETS_DIR` | /etc/prometheus/targets | Prometheus targets directory |
| `PROMETHEUS_RELOAD_URL` | http://localhost:9090/-/reload | Prometheus reload endpoint |

### Prometheus Configuration

Add file-based service discovery to your `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: 'cameras'
    file_sd_configs:
      - files:
          - '/etc/prometheus/targets/cameras-*.json'
        refresh_interval: 30s
```

Enable the lifecycle API in Prometheus:

```bash
# Add to prometheus service or command line
--web.enable-lifecycle
```

## Usage

### Access the Application

Open your browser and navigate to:
```
http://YOUR_SERVER_IP:5000
```

### Default Credentials

| Username | Password | Role |
|----------|----------|------|
| admin | admin123 | Administrator |

**Important:** Change the default password after first login!

### Creating BDE Users

1. Login as admin
2. Go to Admin > Manage Users
3. Enter username in format: `user_<BDE_NUMBER>` (e.g., `user_104`)
4. Set password and role
5. Click "Add User"

### Managing Devices

**As Admin:**
- Add devices: Admin > Add Device
- Edit devices: Click "Edit" on device row (changes apply immediately)
- Delete devices: Click "Delete" on device row

**As BDE User:**
- Edit devices: Click "Edit" on device row
- Submit change request (requires admin approval)
- View request status in "My Requests"

### Approving Changes (Admin)

1. Go to Admin > Pending Reviews
2. Click "Review" on a change request
3. Modify values if needed (fix casing, formatting)
4. Click "Approve" or "Reject"

## Service Management

```bash
# Check service status
sudo systemctl status camera-management

# View logs
sudo journalctl -u camera-management -f

# Restart service
sudo systemctl restart camera-management

# Stop service
sudo systemctl stop camera-management

# Start service
sudo systemctl start camera-management
```

## File Locations

| Path | Description |
|------|-------------|
| `/opt/camera-management/` | Application files |
| `/opt/camera-management/data/` | User and pending changes data |
| `/opt/camera-management/venv/` | Python virtual environment |
| `/var/log/camera-management/` | Application logs |
| `/etc/prometheus/targets/` | Prometheus target files |
| `/etc/systemd/system/camera-management.service` | Systemd service file |

## Backup

### Backup Data

```bash
# Backup users and pending changes
sudo cp /opt/camera-management/data/users.json /backup/
sudo cp /opt/camera-management/data/pending_changes.json /backup/

# Backup Prometheus targets
sudo cp -r /etc/prometheus/targets/ /backup/
```

### Restore Data

```bash
# Restore data files
sudo cp /backup/users.json /opt/camera-management/data/
sudo cp /backup/pending_changes.json /opt/camera-management/data/

# Set permissions
sudo chown camera-mgmt:camera-mgmt /opt/camera-management/data/*.json

# Restart service
sudo systemctl restart camera-management
```

## Uninstallation

```bash
# Run the uninstall script
sudo bash deploy/uninstall.sh
```

The uninstaller will:
- Stop and remove the systemd service
- Optionally backup data files
- Remove application files
- Remove the service user
- Remove firewall rules

## Troubleshooting

### Service Won't Start

```bash
# Check service status
sudo systemctl status camera-management

# View detailed logs
sudo journalctl -u camera-management -n 50 --no-pager

# Check log files
sudo tail -f /var/log/camera-management/error.log
```

### Permission Denied Errors

```bash
# Fix ownership
sudo chown -R camera-mgmt:camera-mgmt /opt/camera-management
sudo chown -R camera-mgmt:camera-mgmt /etc/prometheus/targets
sudo chown -R camera-mgmt:camera-mgmt /var/log/camera-management
```

### Prometheus Reload Fails

1. Ensure Prometheus is running with `--web.enable-lifecycle` flag
2. Check Prometheus URL in configuration
3. Verify network connectivity between app and Prometheus

### Cannot Access Web Interface

```bash
# Check if service is running
sudo systemctl status camera-management

# Check if port is open
sudo ss -tlnp | grep 5000

# Check firewall
sudo ufw status        # Ubuntu
sudo firewall-cmd --list-all  # CentOS
```

## Security Considerations

1. **Change Default Password:** Immediately after installation
2. **Use HTTPS:** Deploy behind a reverse proxy (nginx/Apache) with SSL
3. **Firewall:** Limit access to port 5000 to trusted networks
4. **Regular Backups:** Backup data files regularly
5. **Updates:** Keep the system and dependencies updated

## Nginx Reverse Proxy (Optional)

```nginx
server {
    listen 80;
    server_name cameras.example.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## License

MIT License - See LICENSE file for details.

## Support

For issues and feature requests, please open an issue on the repository.
