from flask import Flask, render_template, request, redirect, url_for, flash, session
import config
from utils import auth, prometheus, pending

app = Flask(__name__)
app.secret_key = config.SECRET_KEY


@app.context_processor
def inject_globals():
    """Inject global variables into all templates."""
    current_user = auth.get_current_user()
    pending_count = 0
    if current_user and current_user.get('is_admin'):
        pending_count = pending.get_pending_count()
    return {
        'current_user': current_user,
        'pending_count': pending_count
    }


# ============================================
# Authentication Routes
# ============================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if auth.authenticate_user(username, password):
            session['username'] = username
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


@app.route('/change-password', methods=['GET', 'POST'])
@auth.login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Validate confirm password
        if new_password != confirm_password:
            flash('New passwords do not match.', 'danger')
            return render_template('change_password.html')

        success, message = auth.change_password(
            session['username'],
            current_password,
            new_password
        )

        if success:
            flash(message, 'success')
            return redirect(url_for('dashboard'))
        else:
            flash(message, 'danger')

    return render_template('change_password.html')


# ============================================
# Dashboard Routes
# ============================================

@app.route('/')
@auth.login_required
def dashboard():
    current_user = auth.get_current_user()

    # Filter by BDE for non-admin users
    user_bde = current_user.get('bde') if not current_user.get('is_admin') else None

    # Get filter parameters
    search = request.args.get('search', '').lower()
    filter_bde = request.args.get('bde', '')

    # Admin can filter by BDE, non-admin sees only their BDE
    if current_user.get('is_admin') and filter_bde:
        user_bde = filter_bde

    # Load devices
    devices = prometheus.load_targets(bde=user_bde)

    # Apply search filter
    if search:
        devices = [d for d in devices if (
            search in d.get('targets', [''])[0].lower() or
            search in d.get('labels', {}).get('loc', '').lower() or
            search in d.get('labels', {}).get('eqpt', '').lower() or
            search in d.get('labels', {}).get('bn', '').lower()
        )]

    # Get all BDEs for filter dropdown (admin only)
    bdes = prometheus.get_all_bdes() if current_user.get('is_admin') else []

    return render_template('dashboard.html', devices=devices, bdes=bdes)


# ============================================
# Device Edit Routes
# ============================================

@app.route('/device/<ip>/edit', methods=['GET', 'POST'])
@auth.login_required
def edit_device(ip):
    current_user = auth.get_current_user()
    device_info = prometheus.get_device_by_ip(ip)

    if not device_info:
        flash('Device not found.', 'danger')
        return redirect(url_for('dashboard'))

    device = device_info['target']
    device_bde = device.get('labels', {}).get('bde')

    # Check access permission
    if not current_user.get('is_admin') and not auth.can_access_bde(current_user['username'], device_bde):
        flash('You do not have permission to edit this device.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        # Collect form data
        new_values = {
            'ip': request.form.get('ip', '').strip(),
            'loc': request.form.get('loc', '').strip(),
            'eqpt': request.form.get('eqpt', '').strip(),
            'http_port': request.form.get('http_port', '80').strip(),
            'https_port': request.form.get('https_port', '443').strip(),
            'rtsp_port': request.form.get('rtsp_port', '554').strip(),
            'rtsp_port2': request.form.get('rtsp_port2', '8554').strip()
        }

        # Validate IP
        if not pending.validate_ip(new_values['ip']):
            flash('Invalid IP address format.', 'danger')
            return render_template('edit_device.html', device=device)

        # Validate ports
        for port_field in ['http_port', 'https_port', 'rtsp_port', 'rtsp_port2']:
            if not pending.validate_port(new_values[port_field]):
                flash(f'Invalid port number for {port_field}.', 'danger')
                return render_template('edit_device.html', device=device)

        # Build current values for comparison
        current_values = {
            'ip': ip,
            'loc': device.get('labels', {}).get('loc', ''),
            'eqpt': device.get('labels', {}).get('eqpt', ''),
            'http_port': device.get('labels', {}).get('http_port', '80'),
            'https_port': device.get('labels', {}).get('https_port', '443'),
            'rtsp_port': device.get('labels', {}).get('rtsp_port', '554'),
            'rtsp_port2': device.get('labels', {}).get('rtsp_port2', '8554')
        }

        if current_user.get('is_admin'):
            # Admin: Apply changes immediately
            success, message = prometheus.update_device(ip, new_values)
            if success:
                reload_success, reload_msg = prometheus.reload_prometheus()
                if reload_success:
                    flash('Device updated and Prometheus reloaded.', 'success')
                else:
                    flash(f'Device updated but Prometheus reload failed: {reload_msg}', 'warning')
            else:
                flash(f'Error updating device: {message}', 'danger')
        else:
            # BDE User: Create pending change request
            bn = device.get('labels', {}).get('bn', '')
            change_id = pending.create_change_request(
                username=current_user['username'],
                device_ip=ip,
                current_values=current_values,
                requested_values=new_values,
                bde=device_bde,
                bn=bn
            )
            flash(f'Change request submitted (ID: {change_id}). Awaiting admin approval.', 'success')

        return redirect(url_for('dashboard'))

    return render_template('edit_device.html', device=device)


# ============================================
# My Requests Route
# ============================================

@app.route('/my-requests')
@auth.login_required
def my_requests():
    current_user = auth.get_current_user()
    status_filter = request.args.get('status', 'all')

    if status_filter == 'all':
        changes = pending.get_pending_changes(user=current_user['username'])
    else:
        changes = pending.get_pending_changes(user=current_user['username'], status=status_filter)

    def get_diff(change):
        return pending.get_changes_diff(change)

    return render_template('my_requests.html', changes=changes, status=status_filter, get_diff=get_diff)


# ============================================
# Admin Routes
# ============================================

@app.route('/admin/pending')
@auth.admin_required
def admin_pending():
    filter_bde = request.args.get('bde', '')
    filter_user = request.args.get('user', '').strip()

    changes = pending.get_pending_changes(status='pending')

    if filter_bde:
        changes = [c for c in changes if c.get('bde') == filter_bde]

    if filter_user:
        changes = [c for c in changes if filter_user.lower() in c.get('submitted_by', '').lower()]

    bdes = prometheus.get_all_bdes()

    def get_diff(change):
        return pending.get_changes_diff(change)

    return render_template('admin/pending.html', changes=changes, bdes=bdes, get_diff=get_diff)


@app.route('/admin/pending/<change_id>/review', methods=['GET', 'POST'])
@auth.admin_required
def admin_review(change_id):
    change = pending.get_change_by_id(change_id)

    if not change:
        flash('Change request not found.', 'danger')
        return redirect(url_for('admin_pending'))

    if change.get('status') != 'pending':
        flash('This change has already been reviewed.', 'warning')
        return redirect(url_for('admin_pending'))

    diff = pending.get_changes_diff(change)

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'approve':
            # Collect final values (admin may have modified them)
            final_values = {}
            for field in ['ip', 'loc', 'eqpt', 'http_port', 'https_port', 'rtsp_port', 'rtsp_port2']:
                final_values[field] = request.form.get(f'final_{field}', '').strip()

            # Validate
            if not pending.validate_ip(final_values['ip']):
                flash('Invalid IP address format.', 'danger')
                return render_template('admin/review.html', change=change, diff=diff)

            for port_field in ['http_port', 'https_port', 'rtsp_port', 'rtsp_port2']:
                if not pending.validate_port(final_values[port_field]):
                    flash(f'Invalid port number for {port_field}.', 'danger')
                    return render_template('admin/review.html', change=change, diff=diff)

            success, message = pending.approve_change(
                change_id,
                session['username'],
                modified_values=final_values
            )

            if success:
                flash(message, 'success')
            else:
                flash(f'Error: {message}', 'danger')

        elif action == 'reject':
            reason = request.form.get('rejection_reason', '').strip()
            if not reason:
                flash('Rejection reason is required.', 'danger')
                return render_template('admin/review.html', change=change, diff=diff)

            success, message = pending.reject_change(change_id, session['username'], reason)
            if success:
                flash('Change request rejected.', 'info')
            else:
                flash(f'Error: {message}', 'danger')

        return redirect(url_for('admin_pending'))

    return render_template('admin/review.html', change=change, diff=diff)


@app.route('/admin/history')
@auth.admin_required
def admin_history():
    filter_status = request.args.get('status', '')
    filter_bde = request.args.get('bde', '')
    filter_user = request.args.get('user', '').strip()

    # Get all changes
    all_changes = pending.get_pending_changes()

    # Apply filters
    changes = all_changes
    if filter_status:
        changes = [c for c in changes if c.get('status') == filter_status]
    if filter_bde:
        changes = [c for c in changes if c.get('bde') == filter_bde]
    if filter_user:
        changes = [c for c in changes if filter_user.lower() in c.get('submitted_by', '').lower()]

    # Count by status
    approved_count = len([c for c in all_changes if c.get('status') == 'approved'])
    rejected_count = len([c for c in all_changes if c.get('status') == 'rejected'])
    pending_count = len([c for c in all_changes if c.get('status') == 'pending'])

    bdes = prometheus.get_all_bdes()

    def get_diff(change):
        return pending.get_changes_diff(change)

    return render_template('admin/history.html',
                           changes=changes,
                           bdes=bdes,
                           get_diff=get_diff,
                           approved_count=approved_count,
                           rejected_count=rejected_count,
                           pending_count=pending_count)


@app.route('/admin/users')
@auth.admin_required
def admin_users():
    users = auth.load_users()
    return render_template('admin/users.html', users=users)


@app.route('/admin/users/add', methods=['POST'])
@auth.admin_required
def admin_add_user():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    role = request.form.get('role', 'bde')

    if not username or not password:
        flash('Username and password are required.', 'danger')
        return redirect(url_for('admin_users'))

    if len(password) < 6:
        flash('Password must be at least 6 characters.', 'danger')
        return redirect(url_for('admin_users'))

    # Extract BDE from username for BDE users
    bde = None
    if role == 'bde':
        import re
        match = re.match(r'user_(\d+)', username)
        if match:
            bde = match.group(1)

    success, message = auth.create_user(username, password, role=role, bde=bde)
    if success:
        flash(f'User {username} created successfully.', 'success')
    else:
        flash(message, 'danger')

    return redirect(url_for('admin_users'))


@app.route('/admin/users/<username>/delete', methods=['POST'])
@auth.admin_required
def admin_delete_user(username):
    success, message = auth.delete_user(username)
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    return redirect(url_for('admin_users'))


@app.route('/admin/users/<username>/reset-password', methods=['POST'])
@auth.admin_required
def admin_reset_password(username):
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')

    if not new_password:
        flash('Password is required.', 'danger')
        return redirect(url_for('admin_users'))

    if new_password != confirm_password:
        flash('Passwords do not match.', 'danger')
        return redirect(url_for('admin_users'))

    success, message = auth.reset_password(username, new_password)
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    return redirect(url_for('admin_users'))


@app.route('/admin/device/add', methods=['GET', 'POST'])
@auth.admin_required
def admin_add_device():
    bdes = prometheus.get_all_bdes()

    if request.method == 'POST':
        # Get BDE (either selected or new)
        bde = request.form.get('bde', '')
        if bde == '_new':
            bde = request.form.get('new_bde', '').strip()
            if not bde:
                flash('Please enter a BDE number.', 'danger')
                return render_template('admin/add_device.html', bdes=bdes)

        device_data = {
            'ip': request.form.get('ip', '').strip(),
            'bn': request.form.get('bn', '').strip(),
            'loc': request.form.get('loc', '').strip(),
            'eqpt': request.form.get('eqpt', '').strip(),
            'http_port': request.form.get('http_port', '80').strip(),
            'https_port': request.form.get('https_port', '443').strip(),
            'rtsp_port': request.form.get('rtsp_port', '554').strip(),
            'rtsp_port2': request.form.get('rtsp_port2', '8554').strip()
        }

        # Validate IP
        if not pending.validate_ip(device_data['ip']):
            flash('Invalid IP address format.', 'danger')
            return render_template('admin/add_device.html', bdes=bdes)

        # Validate required fields
        if not all([device_data['bn'], device_data['loc'], device_data['eqpt']]):
            flash('All fields are required.', 'danger')
            return render_template('admin/add_device.html', bdes=bdes)

        success, message = prometheus.add_device(bde, device_data)
        if success:
            reload_success, reload_msg = prometheus.reload_prometheus()
            if reload_success:
                flash('Device added and Prometheus reloaded.', 'success')
            else:
                flash(f'Device added but Prometheus reload failed: {reload_msg}', 'warning')
            return redirect(url_for('dashboard'))
        else:
            flash(f'Error adding device: {message}', 'danger')

    return render_template('admin/add_device.html', bdes=bdes)


@app.route('/admin/device/<ip>/delete', methods=['POST'])
@auth.admin_required
def admin_delete_device(ip):
    success, message = prometheus.delete_device(ip)
    if success:
        reload_success, reload_msg = prometheus.reload_prometheus()
        if reload_success:
            flash('Device deleted and Prometheus reloaded.', 'success')
        else:
            flash(f'Device deleted but Prometheus reload failed: {reload_msg}', 'warning')
    else:
        flash(f'Error deleting device: {message}', 'danger')

    return redirect(url_for('dashboard'))


# ============================================
# Error Handlers
# ============================================

@app.errorhandler(404)
def not_found(e):
    return render_template('login.html'), 404


@app.errorhandler(500)
def server_error(e):
    flash('An internal error occurred.', 'danger')
    return redirect(url_for('dashboard'))


# ============================================
# Main Entry Point
# ============================================

if __name__ == '__main__':
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
