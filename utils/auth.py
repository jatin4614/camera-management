import json
import re
import bcrypt
from functools import wraps
from flask import session, redirect, url_for, flash
import config


def load_users():
    """Load users from JSON file."""
    try:
        with open(config.USERS_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_users(users):
    """Save users to JSON file."""
    with open(config.USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)


def hash_password(password):
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password, password_hash):
    """Verify a password against its hash."""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def get_user_bde(username):
    """Extract BDE from username (e.g., user_104 -> 104)."""
    users = load_users()
    user = users.get(username, {})

    # If user has explicit BDE field, use it
    if 'bde' in user:
        return user['bde']

    # Try to extract from username pattern user_XXX
    match = re.match(r'user_(\d+)', username)
    if match:
        return match.group(1)

    return None


def is_admin(username):
    """Check if user is admin."""
    users = load_users()
    user = users.get(username, {})
    return user.get('role') == 'admin'


def can_access_bde(username, bde):
    """Check if user can access a specific BDE."""
    if is_admin(username):
        return True
    user_bde = get_user_bde(username)
    return user_bde == bde


def get_current_user():
    """Get current logged in user info."""
    username = session.get('username')
    if not username:
        return None
    users = load_users()
    if username not in users:
        return None
    return {
        'username': username,
        'role': users[username].get('role', 'bde'),
        'bde': get_user_bde(username),
        'is_admin': is_admin(username)
    }


def login_required(f):
    """Decorator to require login."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator to require admin role."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        if not is_admin(session['username']):
            flash('Admin access required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def authenticate_user(username, password):
    """Authenticate user credentials."""
    users = load_users()
    if username not in users:
        return False
    return verify_password(password, users[username]['password_hash'])


def create_user(username, password, role='bde', bde=None):
    """Create a new user."""
    users = load_users()
    if username in users:
        return False, "User already exists"

    user_data = {
        'password_hash': hash_password(password),
        'role': role
    }

    if bde:
        user_data['bde'] = bde

    users[username] = user_data
    save_users(users)
    return True, "User created successfully"


def delete_user(username):
    """Delete a user."""
    users = load_users()
    if username not in users:
        return False, "User not found"
    if username == 'admin':
        return False, "Cannot delete admin user"
    del users[username]
    save_users(users)
    return True, "User deleted successfully"


def change_password(username, current_password, new_password):
    """Change user's password (requires current password)."""
    users = load_users()
    if username not in users:
        return False, "User not found"

    # Verify current password
    if not verify_password(current_password, users[username]['password_hash']):
        return False, "Current password is incorrect"

    # Validate new password
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters"

    if current_password == new_password:
        return False, "New password must be different from current password"

    # Update password
    users[username]['password_hash'] = hash_password(new_password)
    save_users(users)
    return True, "Password changed successfully"


def reset_password(username, new_password):
    """Reset user's password (admin function, no current password required)."""
    users = load_users()
    if username not in users:
        return False, "User not found"

    # Validate new password
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters"

    # Update password
    users[username]['password_hash'] = hash_password(new_password)
    save_users(users)
    return True, f"Password reset successfully for {username}"
