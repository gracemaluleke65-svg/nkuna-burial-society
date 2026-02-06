from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models_db import UserModel, TransactionModel
from forms import RegistrationForm, LoginForm
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('member.dashboard'))
    
    form = RegistrationForm()
    
    if form.validate_on_submit():
        try:
            # Check if email already exists
            if UserModel.query.filter_by(email=form.email.data.lower()).first():
                flash('Email already registered.', 'danger')
                return redirect(url_for('auth.register'))
            
            # Check if ID number already exists
            if UserModel.query.filter_by(id_number=form.id_number.data).first():
                flash('ID number already registered.', 'danger')
                return redirect(url_for('auth.register'))
            
            # Create new user
            user = UserModel(
                email=form.email.data.lower().strip(),
                first_name=form.first_name.data.title().strip(),
                last_name=form.last_name.data.title().strip(),
                id_number=form.id_number.data.strip(),
                phone_number=form.phone_number.data.strip(),
                address=form.address.data.strip(),
                registration_fee_paid=False,
                virtual_balance=0.00,
                is_admin=False,
                is_active=True
            )
            user.set_password(form.password.data)
            
            db.session.add(user)
            db.session.commit()
            
            logger.info(f"New user registered: {user.email}")
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Registration error: {e}")
            flash('An error occurred during registration. Please try again.', 'danger')
    
    return render_template('auth/register.html', form=form)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('member.dashboard'))
    
    form = LoginForm()
    
    if form.validate_on_submit():
        try:
            user = UserModel.query.filter_by(email=form.email.data.lower().strip()).first()
            
            if user and user.check_password(form.password.data):
                if not user.is_active:
                    flash('Account is deactivated. Please contact admin.', 'danger')
                    logger.warning(f"Login attempt on deactivated account: {user.email}")
                    return redirect(url_for('auth.login'))
                
                login_user(user, remember=True)
                logger.info(f"User logged in: {user.email}")
                flash(f'Welcome back, {user.first_name}!', 'success')
                
                # Redirect based on user type
                next_page = request.args.get('next')
                if next_page:
                    return redirect(next_page)
                
                if user.is_admin:
                    return redirect(url_for('admin.dashboard'))
                else:
                    return redirect(url_for('member.dashboard'))
            else:
                flash('Invalid email or password.', 'danger')
                logger.warning(f"Failed login attempt for: {form.email.data}")
                
        except Exception as e:
            logger.error(f"Login error: {e}")
            flash('An error occurred. Please try again.', 'danger')
    
    return render_template('auth/login.html', form=form)

@auth_bp.route('/logout')
@login_required
def logout():
    """User logout"""
    logger.info(f"User logged out: {current_user.email}")
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))