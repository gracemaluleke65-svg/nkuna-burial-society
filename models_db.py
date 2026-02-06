from datetime import datetime
from extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class UserModel(UserMixin, db.Model):
    """User model (both members and admin)"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    id_number = db.Column(db.String(13), unique=True, nullable=False, index=True)
    phone_number = db.Column(db.String(10), nullable=False)
    address = db.Column(db.String(200))
    
    # Financial
    virtual_balance = db.Column(db.Float, default=0.00)
    registration_fee_paid = db.Column(db.Boolean, default=False)
    
    # Permissions
    is_admin = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    policies = db.relationship('PolicyModel', backref='holder', lazy='dynamic', cascade='all, delete-orphan')
    transactions = db.relationship('TransactionModel', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f'<User {self.email}>'

class PolicyModel(db.Model):
    """Insurance policy model"""
    __tablename__ = 'policies'
    
    id = db.Column(db.Integer, primary_key=True)
    policy_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    
    # Policy details
    name = db.Column(db.String(100), nullable=False)
    policy_type = db.Column(db.String(20), nullable=False)  # basic, standard, comprehensive
    coverage_amount = db.Column(db.Float, nullable=False)
    
    # Payment tracking
    monthly_premium = db.Column(db.Float, default=0.00)
    next_payment_date = db.Column(db.Date, nullable=False, index=True)
    auto_deduction = db.Column(db.Boolean, default=False)
    
    # Status
    is_active = db.Column(db.Boolean, default=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    members = db.relationship('CoveredMemberModel', backref='policy', lazy='dynamic', cascade='all, delete-orphan')
    claims = db.relationship('ClaimModel', backref='policy', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_total_members(self):
        return self.members.filter_by(is_active=True).count()
    
    def __repr__(self):
        return f'<Policy {self.policy_number}>'

class CoveredMemberModel(db.Model):
    """Member covered under a policy"""
    __tablename__ = 'covered_members'
    
    id = db.Column(db.Integer, primary_key=True)
    policy_id = db.Column(db.Integer, db.ForeignKey('policies.id'), nullable=False, index=True)
    
    # Personal details
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    id_number = db.Column(db.String(13), nullable=False, index=True)
    date_of_birth = db.Column(db.Date, nullable=False)
    relationship = db.Column(db.String(20), nullable=False)  # spouse, child, parent, sibling
    
    # Financial
    monthly_premium = db.Column(db.Float, nullable=False)
    
    # Status
    is_active = db.Column(db.Boolean, default=True)
    has_claim = db.Column(db.Boolean, default=False)
    
    # Documents - CRITICAL FIX: Store file data in database for free tier persistence
    id_document_path = db.Column(db.String(200))  # Keep for backward compatibility
    id_document_data = db.Column(db.LargeBinary)  # Store actual file bytes
    id_document_filename = db.Column(db.String(200))
    id_document_mimetype = db.Column(db.String(100))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def __repr__(self):
        return f'<CoveredMember {self.id_number}>'

class ClaimModel(db.Model):
    """Claim model - always approved automatically"""
    __tablename__ = 'claims'
    
    id = db.Column(db.Integer, primary_key=True)
    claim_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    
    # References
    policy_id = db.Column(db.Integer, db.ForeignKey('policies.id'), nullable=False, index=True)
    member_id = db.Column(db.Integer, db.ForeignKey('covered_members.id'), nullable=False, index=True)
    
    # Deceased details (auto-filled from member)
    deceased_name = db.Column(db.String(100), nullable=False)
    deceased_id_number = db.Column(db.String(13), nullable=False)
    deceased_age = db.Column(db.Integer, nullable=False)
    
    # Claim details
    date_of_death = db.Column(db.Date, nullable=False)
    cause_of_death = db.Column(db.String(200))
    place_of_death = db.Column(db.String(200))
    
    # Documents - CRITICAL FIX: Store file data in database
    death_certificate_path = db.Column(db.String(200))
    death_certificate_data = db.Column(db.LargeBinary)
    death_certificate_filename = db.Column(db.String(200))
    death_certificate_mimetype = db.Column(db.String(100))
    
    # Financials
    coverage_amount = db.Column(db.Float, nullable=False)
    admin_fee = db.Column(db.Float, nullable=False)
    net_payout = db.Column(db.Float, nullable=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Relationship
    member = db.relationship('CoveredMemberModel', backref='claims')
    
    def __repr__(self):
        return f'<Claim {self.claim_number}>'

class TransactionModel(db.Model):
    """Transaction history for auditing"""
    __tablename__ = 'transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    
    # Transaction details
    transaction_type = db.Column(db.String(20), nullable=False, index=True)  # deposit, claim_payout, premium_payment, joining_fee
    reference = db.Column(db.String(50), nullable=False, index=True)
    description = db.Column(db.String(200))
    
    # Amounts
    gross_amount = db.Column(db.Float, nullable=False)
    admin_fee = db.Column(db.Float, default=0.00)
    net_amount = db.Column(db.Float, nullable=False)
    balance_after = db.Column(db.Float, nullable=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def __repr__(self):
        return f'<Transaction {self.reference}>'