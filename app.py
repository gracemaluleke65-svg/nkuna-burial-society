from flask import Flask, render_template, request
from extensions import db, login_manager
import os
import logging
import sys
from datetime import datetime

# Configure logging for Render
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s: %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)  # Render captures stdout
    ]
)
logger = logging.getLogger(__name__)

def create_app():
    """Application factory pattern with production safeguards"""
    app = Flask(__name__)
    
    # Load configuration - will raise ValueError if env vars missing
    try:
        app.config.from_object('config.Config')
        logger.info("Configuration loaded successfully")
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        raise
    
    # CRITICAL FIX: Ensure upload folder exists in /tmp (survives restarts, not deploys)
    try:
        upload_folder = app.config['UPLOAD_FOLDER']
        os.makedirs(os.path.join(upload_folder, 'ids'), exist_ok=True)
        os.makedirs(os.path.join(upload_folder, 'death_certs'), exist_ok=True)
        logger.info(f"Upload directories ensured at {upload_folder}")
    except Exception as e:
        logger.error(f"Failed to create upload directories: {e}")
        # Don't crash, but warn that file uploads may fail
    
    # Initialize extensions
    try:
        db.init_app(app)
        login_manager.init_app(app)
        logger.info("Database and login manager initialized")
    except Exception as e:
        logger.error(f"Failed to initialize extensions: {e}")
        raise
    
    # CRITICAL FIX: Configure session handling for free tier
    # Use filesystem sessions but store in /tmp with warning
    app.config['SESSION_FILE_DIR'] = '/tmp/flask_session'
    app.config['SESSION_FILE_THRESHOLD'] = 100
    os.makedirs('/tmp/flask_session', exist_ok=True)
    
    # Initialize Flask-Session for server-side sessions (more secure than client-side)
    from flask_session import Session
    Session(app)
    logger.info("Session management initialized")
    
    # Login configuration
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'
    
    # Register blueprints
    try:
        from auth import auth_bp
        from member import member_bp
        from admin import admin_bp
        
        app.register_blueprint(auth_bp)
        app.register_blueprint(member_bp)
        app.register_blueprint(admin_bp)
        logger.info("Blueprints registered")
    except Exception as e:
        logger.error(f"Failed to register blueprints: {e}")
        raise
    
    # Initialize database and create admin user
    with app.app_context():
        try:
            # Import models
            from models_db import UserModel
            
            # User loader for Flask-Login
            @login_manager.user_loader
            def load_user(user_id):
                try:
                    return UserModel.query.get(int(user_id))
                except (ValueError, TypeError):
                    return None
            
            # Create tables
            db.create_all()
            logger.info("Database tables created/verified")
            
            # Seed admin user
            seed_admin_user(app)
            
        except Exception as e:
            logger.error(f"Database initialization error: {e}")
            # Don't crash on startup, but log it
    
    # Routes
    @app.route('/')
    def index():
        return render_template('index.html')
    
    # Health check endpoint for Render
    @app.route('/health')
    def health_check():
        try:
            # Test database connection
            db.session.execute('SELECT 1')
            return {'status': 'healthy', 'database': 'connected', 'timestamp': datetime.utcnow().isoformat()}, 200
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {'status': 'unhealthy', 'error': str(e)}, 500
    
    # Error handlers
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template('403.html'), 403
    
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        logger.error(f"Internal server error: {error}")
        return render_template('500.html'), 500
    
    # Request logging
    @app.before_request
    def log_request():
        if request.path.startswith('/static/'):
            return
        logger.info(f"{request.method} {request.path} - {request.remote_addr}")
    
    # CRITICAL FIX: Database connection cleanup after each request
    @app.teardown_appcontext
    def shutdown_session(exception=None):
        db.session.remove()
    
    return app

def seed_admin_user(app):
    """Create admin user if not exists - WITH PROTECTION"""
    with app.app_context():
        from models_db import UserModel
        from werkzeug.security import generate_password_hash
        
        admin_email = os.environ.get('ADMIN_EMAIL', 'admin@nkuna.com')
        admin_password = os.environ.get('ADMIN_PASSWORD')
        
        # CRITICAL: Require admin password in production
        if not admin_password:
            logger.warning("=" * 60)
            logger.warning("WARNING: ADMIN_PASSWORD not set!")
            logger.warning("Set this in Render dashboard immediately after deploy.")
            logger.warning("=" * 60)
            # Generate temporary but log it
            import secrets
            admin_password = secrets.token_urlsafe(16)
            logger.info(f"Temporary admin password: {admin_password}")
        
        try:
            existing_admin = UserModel.query.filter_by(email=admin_email).first()
            if not existing_admin:
                admin = UserModel(
                    email=admin_email,
                    password_hash=generate_password_hash(admin_password),
                    first_name='Admin',
                    last_name='User',
                    id_number='0000000000000',
                    phone_number='0000000000',
                    is_admin=True,
                    registration_fee_paid=True,
                    virtual_balance=0.00
                )
                db.session.add(admin)
                db.session.commit()
                logger.info(f"✓ Admin user created: {admin_email}")
                if os.environ.get('ADMIN_PASSWORD'):
                    logger.info("✓ Admin password loaded from environment")
                else:
                    logger.warning("✗ Admin using temporary password - CHANGE IMMEDIATELY")
            else:
                logger.info("✓ Admin user already exists")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to seed admin user: {e}")

# CRITICAL: This is needed for Render to find the app
app = create_app()

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))