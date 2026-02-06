from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from extensions import db
from models_db import UserModel, PolicyModel, ClaimModel, TransactionModel
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    """Decorator to require admin access"""
    from functools import wraps
    
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Admin access required.', 'danger')
            return redirect(url_for('member.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin/dashboard')
@login_required
@admin_required
def dashboard():
    """Admin dashboard with stats"""
    # Get statistics
    total_users = UserModel.query.count()
    total_policies = PolicyModel.query.count()
    total_claims = ClaimModel.query.count()
    
    # Calculate fees collected (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    recent_fees = TransactionModel.query.filter(
        TransactionModel.created_at >= thirty_days_ago,
        TransactionModel.admin_fee > 0
    ).all()
    fees_collected = sum(t.admin_fee for t in recent_fees)
    
    # Get recent activity
    recent_users = UserModel.query.order_by(UserModel.created_at.desc()).limit(5).all()
    recent_claims = ClaimModel.query.order_by(ClaimModel.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html',
                         total_users=total_users,
                         total_policies=total_policies,
                         total_claims=total_claims,
                         fees_collected=fees_collected,
                         recent_users=recent_users,
                         recent_claims=recent_claims)

@admin_bp.route('/admin/users')
@login_required
@admin_required
def user_management():
    """User management page"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    users_query = UserModel.query.order_by(UserModel.created_at.desc())
    paginated_users = users_query.paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('admin/users.html', users=paginated_users)

@admin_bp.route('/admin/user/<int:user_id>/toggle-active')
@login_required
@admin_required
def toggle_user_active(user_id):
    """Activate/deactivate user"""
    user = UserModel.query.get_or_404(user_id)
    
    # Prevent deactivating yourself
    if user.id == current_user.id:
        flash('Cannot deactivate your own account.', 'warning')
        return redirect(url_for('admin.user_management'))
    
    try:
        user.is_active = not user.is_active
        db.session.commit()
        
        status = 'activated' if user.is_active else 'deactivated'
        logger.info(f"User {user.email} {status} by admin {current_user.email}")
        flash(f'User {user.email} has been {status}.', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error toggling user status: {e}")
        flash('An error occurred.', 'danger')
    
    return redirect(url_for('admin.user_management'))

@admin_bp.route('/admin/user/<int:user_id>/toggle-admin')
@login_required
@admin_required
def toggle_user_admin(user_id):
    """Promote/demote user admin status"""
    user = UserModel.query.get_or_404(user_id)
    
    # Prevent demoting yourself
    if user.id == current_user.id:
        flash('Cannot remove admin from your own account.', 'warning')
        return redirect(url_for('admin.user_management'))
    
    try:
        user.is_admin = not user.is_admin
        db.session.commit()
        
        status = 'promoted to admin' if user.is_admin else 'demoted from admin'
        logger.info(f"User {user.email} {status} by admin {current_user.email}")
        flash(f'User {user.email} has been {status}.', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error toggling admin status: {e}")
        flash('An error occurred.', 'danger')
    
    return redirect(url_for('admin.user_management'))

@admin_bp.route('/admin/claims')
@login_required
@admin_required
def view_claims():
    """View all claims (read-only)"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    claims_query = ClaimModel.query.order_by(ClaimModel.created_at.desc())
    paginated_claims = claims_query.paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('admin/claims.html', claims=paginated_claims)

@admin_bp.route('/admin/transactions')
@login_required
@admin_required
def view_transactions():
    """View all transactions"""
    page = request.args.get('page', 1, type=int)
    per_page = 30
    
    # Filter options
    transaction_type = request.args.get('type', 'all')
    
    transactions_query = TransactionModel.query
    
    if transaction_type != 'all':
        transactions_query = transactions_query.filter_by(transaction_type=transaction_type)
    
    transactions_query = transactions_query.order_by(TransactionModel.created_at.desc())
    paginated_transactions = transactions_query.paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('admin/transactions.html',
                         transactions=paginated_transactions,
                         current_filter=transaction_type)