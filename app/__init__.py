"""
Photo Manager Flask Application.
"""

from flask import Flask
from flask_login import LoginManager
import logging
import os

from app.models import db, User
from app.config import Config


def create_app(config_file=None, cli_args=None):
    """
    Flask application factory.
    
    Args:
        config_file: Path to configuration file
        cli_args: Command-line arguments dictionary
        
    Returns:
        Flask application instance
    """
    app = Flask(__name__)
    
    # Load configuration
    config = Config(config_file=config_file, cli_args=cli_args)
    
    # Configure Flask app
    app.config['SECRET_KEY'] = config.secret_key
    app.config['SQLALCHEMY_DATABASE_URI'] = config.database_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max upload
    
    # Store config object in app
    app.config['PHOTO_MANAGER_CONFIG'] = config
    
    # Initialize database
    db.init_app(app)
    
    # Initialize login manager
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    # Create database tables
    with app.app_context():
        db.create_all()
        
        # Create default admin user if auth is enabled and no users exist
        if config.get('auth.enabled') and User.query.count() == 0:
            admin_password = config.get('auth.default_admin_password')
            if admin_password:
                admin = User(username=config.get('auth.default_admin_user'), is_admin=True)
                admin.set_password(admin_password)
                db.session.add(admin)
                db.session.commit()
                app.logger.info(f"Created default admin user: {admin.username}")
    
    # Configure logging
    log_level = getattr(logging, config.get('logging.level', 'INFO'))
    logging.basicConfig(
        level=log_level,
        format=config.get('logging.format'),
        handlers=[
            logging.FileHandler(config.get('logging.file')),
            logging.StreamHandler()
        ]
    )
    
    # Create necessary directories
    thumbnail_dir = config.get('thumbnails.cache_dir')
    os.makedirs(thumbnail_dir, exist_ok=True)
    
    # Register blueprints
    from app.routes.main import main_bp
    from app.routes.api import api_bp
    from app.routes.auth import auth_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(auth_bp)
    
    # Register error handlers
    @app.errorhandler(404)
    def not_found(error):
        return {'error': 'Not found'}, 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return {'error': 'Internal server error'}, 500
    
    app.logger.info(f"Photo Manager initialized. Photos directory: {config.photos_dir}")
    
    return app
