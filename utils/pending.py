import json
import uuid
from datetime import datetime
import config
from utils import prometheus


def load_pending_changes():
    """Load pending changes from JSON file."""
    try:
        with open(config.PENDING_CHANGES_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {'changes': []}


def save_pending_changes(data):
    """Save pending changes to JSON file."""
    with open(config.PENDING_CHANGES_FILE, 'w') as f:
        json.dump(data, f, indent=2)


def create_change_request(username, device_ip, current_values, requested_values, bde, bn):
    """
    Create a new change request.
    Returns the change ID.
    """
    data = load_pending_changes()

    change_id = str(uuid.uuid4())[:8]
    change = {
        'id': change_id,
        'submitted_by': username,
        'submitted_at': datetime.now().isoformat(),
        'device_ip': device_ip,
        'bde': bde,
        'bn': bn,
        'current_values': current_values,
        'requested_values': requested_values,
        'status': 'pending',
        'reviewed_by': None,
        'reviewed_at': None,
        'rejection_reason': None
    }

    data['changes'].append(change)
    save_pending_changes(data)

    return change_id


def get_pending_changes(bde=None, user=None, status=None):
    """
    Get pending changes filtered by BDE, user, or status.
    If bde is None, returns all (for admin).
    """
    data = load_pending_changes()
    changes = data.get('changes', [])

    if bde:
        changes = [c for c in changes if c.get('bde') == bde]

    if user:
        changes = [c for c in changes if c.get('submitted_by') == user]

    if status:
        if isinstance(status, list):
            changes = [c for c in changes if c.get('status') in status]
        else:
            changes = [c for c in changes if c.get('status') == status]

    # Sort by submitted_at descending (newest first)
    changes.sort(key=lambda x: x.get('submitted_at', ''), reverse=True)

    return changes


def get_change_by_id(change_id):
    """Get a single change request by ID."""
    data = load_pending_changes()
    for change in data.get('changes', []):
        if change.get('id') == change_id:
            return change
    return None


def approve_change(change_id, admin_user, modified_values=None):
    """
    Approve a change request and apply it to the Prometheus targets.
    modified_values: optional dict of admin-corrected values (for fixing casing/formatting)
    """
    data = load_pending_changes()

    for change in data.get('changes', []):
        if change.get('id') == change_id:
            if change.get('status') != 'pending':
                return False, "Change is not pending"

            # Use modified values if provided, otherwise use original requested values
            values_to_apply = modified_values if modified_values else change['requested_values']

            # Apply the change to Prometheus targets
            old_ip = change['device_ip']
            success, message = prometheus.update_device(old_ip, values_to_apply)

            if not success:
                return False, f"Failed to apply change: {message}"

            # Reload Prometheus
            reload_success, reload_msg = prometheus.reload_prometheus()

            # Update change status
            change['status'] = 'approved'
            change['reviewed_by'] = admin_user
            change['reviewed_at'] = datetime.now().isoformat()
            if modified_values:
                change['applied_values'] = modified_values

            save_pending_changes(data)

            if reload_success:
                return True, "Change approved and applied successfully"
            else:
                return True, f"Change applied but Prometheus reload failed: {reload_msg}"

    return False, "Change not found"


def reject_change(change_id, admin_user, reason):
    """Reject a change request with a reason."""
    if not reason or not reason.strip():
        return False, "Rejection reason is required"

    data = load_pending_changes()

    for change in data.get('changes', []):
        if change.get('id') == change_id:
            if change.get('status') != 'pending':
                return False, "Change is not pending"

            change['status'] = 'rejected'
            change['reviewed_by'] = admin_user
            change['reviewed_at'] = datetime.now().isoformat()
            change['rejection_reason'] = reason.strip()

            save_pending_changes(data)
            return True, "Change rejected"

    return False, "Change not found"


def get_pending_count():
    """Get count of pending changes (for admin badge)."""
    changes = get_pending_changes(status='pending')
    return len(changes)


def get_changes_diff(change):
    """
    Get a diff between current and requested values.
    Returns list of dicts with field, current, requested, changed flag.
    """
    current = change.get('current_values', {})
    requested = change.get('requested_values', {})

    diff = []
    all_fields = ['ip', 'loc', 'eqpt', 'http_port', 'https_port', 'rtsp_port', 'rtsp_port2']

    for field in all_fields:
        current_val = current.get(field, '')
        requested_val = requested.get(field, '')
        diff.append({
            'field': field,
            'current': current_val,
            'requested': requested_val,
            'changed': current_val != requested_val
        })

    return diff


def validate_ip(ip):
    """Validate IPv4 address format."""
    import re
    pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
    if not re.match(pattern, ip):
        return False
    parts = ip.split('.')
    return all(0 <= int(part) <= 255 for part in parts)


def validate_port(port):
    """Validate port number."""
    try:
        port_num = int(port)
        return 1 <= port_num <= 65535
    except (ValueError, TypeError):
        return False
