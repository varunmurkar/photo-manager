"""
Authentication routes for Photo Manager.

Provides login/logout functionality (optional, disabled by default).
"""

from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.models import User

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Login page."""
    # Check if auth is enabled
    from flask import current_app
    config = current_app.config['PHOTO_MANAGER_CONFIG']
    
    if not config.get('auth.enabled'):
        flash('Authentication is disabled', 'info')
        return redirect(url_for('main.index'))
    
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember', False)
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user, remember=remember)
            
            # Update last login
            from datetime import datetime
            user.last_login = datetime.utcnow()
            from app.models import db
            db.session.commit()
            
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('main.index'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    """Logout."""
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('main.index'))
