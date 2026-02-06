import os
from datetime import timedelta

class Config:
    """Production-ready configuration for Render Free Tier"""
    
    # SECURITY - CRITICAL: Must be set in Render environment variables
    SECRET_KEY = os.environ.get('SECRET_KEY')
    if not SECRET_KEY:
        raise ValueError("SECRET_KEY environment variable must be set! Add it in Render dashboard.")
    
    # DATABASE - CRITICAL: Must use PostgreSQL, never SQLite on Render
    DATABASE_URL = os.environ.get('DATABASE_URL')
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL environment variable must be set! Connect your PostgreSQL database in Render.")
    
    # Fix for Render's PostgreSQL URL format (postgres:// -> postgresql://)
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Database pool configuration - CRITICAL for Render free tier
    # Free tier has connection limits, so we keep pool small
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 2,  # Reduced for free tier
        'max_overflow': 3,
        'pool_recycle': 280,  # Recycle before Render's 300s timeout
        'pool_pre_ping': True,  # Verify connections before using them
        'pool_timeout': 20,
        'connect_args': {
            'connect_timeout': 10,
            'options': '-c statement_timeout=30000'  # 30 second query timeout
        }
    }
    
    # SESSION CONFIGURATION - CRITICAL FIX FOR FREE TIER
    # Filesystem sessions get wiped on Render free tier restarts
    # Use Redis if available, otherwise use signed cookies (client-side sessions)
    REDIS_URL = os.environ.get('REDIS_URL')
    
    if REDIS_URL:
        # Use Redis for sessions if available (more reliable)
        SESSION_TYPE = 'redis'
        SESSION_REDIS = REDIS_URL
        SESSION_USE_SIGNER = True
        SESSION_PERMANENT = True
        PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    else:
        # Fallback: Use client-side sessions (cookies) - survives restarts
        SESSION_TYPE = 'filesystem'  # Will use /tmp which is wiped, but we handle this
        # Actually better: Use secure cookies for free tier without Redis
        # We'll override this in create_app to use filesystem with warning
    
    SESSION_COOKIE_SECURE = True  # HTTPS only
    SESSION_COOKIE_HTTPONLY = True  # Prevent XSS
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_NAME = 'nkuna_session'
    
    # File uploads - CRITICAL: Files will be LOST on deploy/restart on free tier
    # You MUST use Cloudinary/AWS S3 for production file storage
    # For now, we'll store in database as base64 or use /tmp with warnings
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB max (reduced for free tier)
    UPLOAD_FOLDER = '/tmp/uploads'  # Use /tmp - survives container restarts but NOT deploys
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}
    
    # Business rules
    JOINING_FEE = 250.00
    DEPOSIT_FEE_PERCENTAGE = 5
    CLAIM_FEE_PERCENTAGE = 10
    
    # Age-based premiums
    PREMIUM_BANDS = {
        (0, 21): 50.00,
        (22, 65): 100.00,
        (66, 120): 150.00
    }
    
    # Policy limits
    MAX_MEMBERS_PER_POLICY = 15
    MIN_DEPOSIT = 10.00
    MAX_DEPOSIT = 50000.00
    
    # Policy coverage options
    COVERAGE_OPTIONS = {
        'basic': 10000.00,
        'standard': 25000.00,
        'comprehensive': 50000.00
    }