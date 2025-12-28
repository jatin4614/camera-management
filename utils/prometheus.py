import json
import os
import glob
import requests
import config


def get_all_target_files():
    """Get all camera target JSON files."""
    pattern = os.path.join(config.PROMETHEUS_TARGETS_DIR, 'cameras-*.json')
    return glob.glob(pattern)


def load_targets(bde=None):
    """Load all targets, optionally filtered by BDE."""
    all_targets = []
    target_files = get_all_target_files()

    for filepath in target_files:
        try:
            with open(filepath, 'r') as f:
                targets = json.load(f)
                for target in targets:
                    target_bde = target.get('labels', {}).get('bde')
                    if bde is None or target_bde == bde:
                        # Add file info for reference
                        target['_file'] = os.path.basename(filepath)
                        all_targets.append(target)
        except (json.JSONDecodeError, FileNotFoundError) as e:
            print(f"Error loading {filepath}: {e}")

    return all_targets


def load_targets_from_file(filename):
    """Load targets from a specific file."""
    filepath = os.path.join(config.PROMETHEUS_TARGETS_DIR, filename)
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def save_targets_to_file(filename, targets):
    """Save targets to a specific file."""
    filepath = os.path.join(config.PROMETHEUS_TARGETS_DIR, filename)
    with open(filepath, 'w') as f:
        json.dump(targets, f, indent=2)


def get_device_by_ip(ip):
    """Find a device by its IP address."""
    target_files = get_all_target_files()

    for filepath in target_files:
        try:
            with open(filepath, 'r') as f:
                targets = json.load(f)
                for target in targets:
                    if ip in target.get('targets', []):
                        return {
                            'target': target,
                            'file': os.path.basename(filepath),
                            'filepath': filepath
                        }
        except (json.JSONDecodeError, FileNotFoundError):
            continue

    return None


def update_device(old_ip, updates):
    """
    Update a device's properties.
    updates can include: ip, loc, eqpt, http_port, https_port, rtsp_port, rtsp_port2
    Does NOT allow changing bde or bn.
    """
    device_info = get_device_by_ip(old_ip)
    if not device_info:
        return False, "Device not found"

    filepath = device_info['filepath']
    filename = device_info['file']

    try:
        with open(filepath, 'r') as f:
            targets = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return False, "Error reading target file"

    # Find and update the device
    updated = False
    for target in targets:
        if old_ip in target.get('targets', []):
            # Update IP if changed
            new_ip = updates.get('ip', old_ip)
            if new_ip != old_ip:
                target['targets'] = [new_ip if t == old_ip else t for t in target['targets']]

            # Update labels (except bde and bn)
            labels = target.get('labels', {})
            for field in ['loc', 'eqpt', 'http_port', 'https_port', 'rtsp_port', 'rtsp_port2']:
                if field in updates:
                    labels[field] = updates[field]

            target['labels'] = labels
            updated = True
            break

    if not updated:
        return False, "Device not found in file"

    # Save updated targets
    save_targets_to_file(filename, targets)
    return True, "Device updated successfully"


def add_device(bde, device_data):
    """
    Add a new device to the appropriate BDE file.
    device_data should include: ip, bn, loc, eqpt, http_port, https_port, rtsp_port, rtsp_port2
    """
    filename = f'cameras-{bde}.json'
    filepath = os.path.join(config.PROMETHEUS_TARGETS_DIR, filename)

    # Load existing targets or create empty list
    try:
        with open(filepath, 'r') as f:
            targets = json.load(f)
    except FileNotFoundError:
        targets = []

    # Check if IP already exists
    ip = device_data.get('ip')
    for target in targets:
        if ip in target.get('targets', []):
            return False, "Device with this IP already exists"

    # Create new target entry
    new_target = {
        'targets': [ip],
        'labels': {
            'bde': bde,
            'bn': device_data.get('bn', ''),
            'loc': device_data.get('loc', ''),
            'eqpt': device_data.get('eqpt', ''),
            'http_port': device_data.get('http_port', '80'),
            'https_port': device_data.get('https_port', '443'),
            'rtsp_port': device_data.get('rtsp_port', '554'),
            'rtsp_port2': device_data.get('rtsp_port2', '8554')
        }
    }

    targets.append(new_target)
    save_targets_to_file(filename, targets)
    return True, "Device added successfully"


def delete_device(ip):
    """Delete a device by IP."""
    device_info = get_device_by_ip(ip)
    if not device_info:
        return False, "Device not found"

    filepath = device_info['filepath']
    filename = device_info['file']

    try:
        with open(filepath, 'r') as f:
            targets = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return False, "Error reading target file"

    # Remove the device
    targets = [t for t in targets if ip not in t.get('targets', [])]

    save_targets_to_file(filename, targets)
    return True, "Device deleted successfully"


def reload_prometheus():
    """Trigger Prometheus to reload configuration."""
    try:
        response = requests.post(config.PROMETHEUS_RELOAD_URL, timeout=5)
        if response.status_code == 200:
            return True, "Prometheus reloaded successfully"
        else:
            return False, f"Prometheus reload failed: {response.status_code}"
    except requests.RequestException as e:
        return False, f"Error connecting to Prometheus: {str(e)}"


def get_all_bdes():
    """Get list of all unique BDEs from target files."""
    bdes = set()
    target_files = get_all_target_files()

    for filepath in target_files:
        try:
            with open(filepath, 'r') as f:
                targets = json.load(f)
                for target in targets:
                    bde = target.get('labels', {}).get('bde')
                    if bde:
                        bdes.add(bde)
        except (json.JSONDecodeError, FileNotFoundError):
            continue

    return sorted(list(bdes))


def get_battalions_for_bde(bde):
    """Get list of battalions for a specific BDE."""
    battalions = set()
    targets = load_targets(bde=bde)

    for target in targets:
        bn = target.get('labels', {}).get('bn')
        if bn:
            battalions.add(bn)

    return sorted(list(battalions))
