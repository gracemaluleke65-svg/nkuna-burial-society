from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

# We'll import db inside the functions that need it
# This avoids circular imports

class User(UserMixin):
    """User model (both members and admin)"""
    
    # We'll define __init__ and other methods, but table creation
    # will be handled separately
    
    def __init__(self, **kwargs):
        self.id = kwargs.get('id')
        self.email = kwargs.get('email', '')
        self.password_hash = kwargs.get('password_hash', '')
        self.first_name = kwargs.get('first_name', '')
        self.last_name = kwargs.get('last_name', '')
        self.id_number = kwargs.get('id_number', '')
        self.phone_number = kwargs.get('phone_number', '')
        self.address = kwargs.get('address', '')
        self.virtual_balance = kwargs.get('virtual_balance', 0.00)
        self.registration_fee_paid = kwargs.get('registration_fee_paid', False)
        self.is_admin = kwargs.get('is_admin', False)
        self.is_active = kwargs.get('is_active', True)
        self.created_at = kwargs.get('created_at', datetime.utcnow())
        self.updated_at = kwargs.get('updated_at', datetime.utcnow())
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f'<User {self.email}>'

class Policy:
    """Insurance policy model"""
    
    def __init__(self, **kwargs):
        self.id = kwargs.get('id')
        self.policy_number = kwargs.get('policy_number', '')
        self.user_id = kwargs.get('user_id')
        self.name = kwargs.get('name', '')
        self.policy_type = kwargs.get('policy_type', '')
        self.coverage_amount = kwargs.get('coverage_amount', 0.00)
        self.monthly_premium = kwargs.get('monthly_premium', 0.00)
        self.next_payment_date = kwargs.get('next_payment_date')
        self.auto_deduction = kwargs.get('auto_deduction', False)
        self.is_active = kwargs.get('is_active', True)
        self.created_at = kwargs.get('created_at', datetime.utcnow())
    
    def get_total_members(self):
        # This will be implemented when we have the database
        return 0
    
    def __repr__(self):
        return f'<Policy {self.policy_number}>'

class CoveredMember:
    """Member covered under a policy"""
    
    def __init__(self, **kwargs):
        self.id = kwargs.get('id')
        self.policy_id = kwargs.get('policy_id')
        self.first_name = kwargs.get('first_name', '')
        self.last_name = kwargs.get('last_name', '')
        self.id_number = kwargs.get('id_number', '')
        self.date_of_birth = kwargs.get('date_of_birth')
        self.relationship = kwargs.get('relationship', '')
        self.monthly_premium = kwargs.get('monthly_premium', 0.00)
        self.is_active = kwargs.get('is_active', True)
        self.has_claim = kwargs.get('has_claim', False)
        self.id_document_path = kwargs.get('id_document_path', '')
        self.created_at = kwargs.get('created_at', datetime.utcnow())
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f'<CoveredMember {self.id_number}>'

class Claim:
    """Claim model - always approved automatically"""
    
    def __init__(self, **kwargs):
        self.id = kwargs.get('id')
        self.claim_number = kwargs.get('claim_number', '')
        self.policy_id = kwargs.get('policy_id')
        self.member_id = kwargs.get('member_id')
        self.deceased_name = kwargs.get('deceased_name', '')
        self.deceased_id_number = kwargs.get('deceased_id_number', '')
        self.deceased_age = kwargs.get('deceased_age', 0)
        self.date_of_death = kwargs.get('date_of_death')
        self.cause_of_death = kwargs.get('cause_of_death', '')
        self.place_of_death = kwargs.get('place_of_death', '')
        self.death_certificate_path = kwargs.get('death_certificate_path', '')
        self.coverage_amount = kwargs.get('coverage_amount', 0.00)
        self.admin_fee = kwargs.get('admin_fee', 0.00)
        self.net_payout = kwargs.get('net_payout', 0.00)
        self.created_at = kwargs.get('created_at', datetime.utcnow())
    
    def __repr__(self):
        return f'<Claim {self.claim_number}>'

class Transaction:
    """Transaction history for auditing"""
    
    def __init__(self, **kwargs):
        self.id = kwargs.get('id')
        self.user_id = kwargs.get('user_id')
        self.transaction_type = kwargs.get('transaction_type', '')
        self.reference = kwargs.get('reference', '')
        self.description = kwargs.get('description', '')
        self.gross_amount = kwargs.get('gross_amount', 0.00)
        self.admin_fee = kwargs.get('admin_fee', 0.00)
        self.net_amount = kwargs.get('net_amount', 0.00)
        self.balance_after = kwargs.get('balance_after', 0.00)
        self.created_at = kwargs.get('created_at', datetime.utcnow())
    
    def __repr__(self):
        return f'<Transaction {self.reference}>'