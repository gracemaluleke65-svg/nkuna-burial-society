import os
import random
import string
from datetime import datetime
from werkzeug.utils import secure_filename
from flask import current_app
import logging

logger = logging.getLogger(__name__)

def validate_sa_id(id_number):
    """
    Validate South African ID number
    Simple validation: 13 digits, all numeric
    """
    if not id_number or len(id_number) != 13:
        return False
    if not id_number.isdigit():
        return False
    return True

def calculate_age(date_of_birth):
    """Calculate age from date of birth"""
    from datetime import date
    
    today = date.today()
    
    # Handle both datetime and date objects
    if hasattr(date_of_birth, 'date'):
        dob = date_of_birth.date()
    else:
        dob = date_of_birth
    
    if not isinstance(dob, date):
        raise ValueError("Invalid date of birth")
    
    age = today.year - dob.year
    # Subtract one if birthday hasn't occurred yet this year
    if (today.month, today.day) < (dob.month, dob.day):
        age -= 1
    return age

def calculate_premium(age):
    """Calculate premium based on age bands"""
    from config import Config
    
    if age < 0:
        raise ValueError("Age cannot be negative")
    
    for (min_age, max_age), premium in Config.PREMIUM_BANDS.items():
        if min_age <= age <= max_age:
            return premium
    return Config.PREMIUM_BANDS[(66, 120)]  # Default to highest band

def generate_policy_number():
    """Generate unique policy number"""
    from models_db import PolicyModel
    
    max_attempts = 10
    attempts = 0
    
    while attempts < max_attempts:
        date_str = datetime.now().strftime('%Y%m%d')
        random_str = ''.join(random.choices(string.digits, k=4))
        policy_number = f"POL-{date_str}-{random_str}"
        
        # Check uniqueness
        existing = PolicyModel.query.filter_by(policy_number=policy_number).first()
        if not existing:
            return policy_number
        attempts += 1
    
    # Fallback with microseconds for uniqueness
    date_str = datetime.now().strftime('%Y%m%d%H%M%S%f')
    return f"POL-{date_str}"

def generate_claim_number():
    """Generate unique claim number"""
    from models_db import ClaimModel
    
    max_attempts = 10
    attempts = 0
    
    while attempts < max_attempts:
        date_str = datetime.now().strftime('%Y%m%d')
        random_str = ''.join(random.choices(string.digits, k=4))
        claim_number = f"CLM-{date_str}-{random_str}"
        
        # Check uniqueness
        existing = ClaimModel.query.filter_by(claim_number=claim_number).first()
        if not existing:
            return claim_number
        attempts += 1
    
    # Fallback with microseconds for uniqueness
    date_str = datetime.now().strftime('%Y%m%d%H%M%S%f')
    return f"CLM-{date_str}"

def allowed_file(filename):
    """Check if file extension is allowed"""
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in current_app.config['ALLOWED_EXTENSIONS']

def save_uploaded_file(file, folder, prefix=''):
    """Save uploaded file securely - HANDLES /tmp STORAGE"""
    if not file:
        logger.warning("No file provided to save_uploaded_file")
        return None
    
    # Check if file is allowed
    if not allowed_file(file.filename):
        logger.warning(f"Attempted upload of disallowed file type: {file.filename}")
        return None
    
    try:
        # Secure the filename
        original_filename = secure_filename(file.filename)
        if not original_filename:
            original_filename = 'upload.pdf'
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Create new filename
        if prefix:
            filename = f"{prefix}_{timestamp}_{original_filename}"
        else:
            filename = f"{timestamp}_{original_filename}"
        
        # Ensure directory exists (works for /tmp too)
        upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], folder)
        os.makedirs(upload_folder, exist_ok=True)
        
        # Save file
        file_path = os.path.join(upload_folder, filename)
        file.save(file_path)
        
        # Verify file was saved
        if not os.path.exists(file_path):
            logger.error(f"File was not saved to {file_path}")
            return None
        
        # Return relative path for database
        relative_path = os.path.join('uploads', folder, filename)
        logger.info(f"File saved successfully: {relative_path}")
        return relative_path
        
    except Exception as e:
        logger.error(f"Error saving file: {e}", exc_info=True)
        return None