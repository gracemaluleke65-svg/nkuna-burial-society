from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, current_app, send_file
from flask_login import login_required, current_user
from extensions import db
from models_db import UserModel, PolicyModel, CoveredMemberModel, ClaimModel, TransactionModel
from forms import DepositForm, PolicyForm, MemberForm, ClaimForm, PremiumPaymentForm
from utils import (
    validate_sa_id, calculate_age, calculate_premium, 
    generate_policy_number, generate_claim_number, save_uploaded_file
)
from datetime import datetime, timedelta, date
import os
import io
import logging

logger = logging.getLogger(__name__)

member_bp = Blueprint('member', __name__)

def check_joining_fee_paid(f):
    """Decorator to check if user paid joining fee"""
    from functools import wraps
    
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.registration_fee_paid:
            flash('Please pay the R250 joining fee to access this feature.', 'warning')
            return redirect(url_for('member.deposit'))
        return f(*args, **kwargs)
    return decorated_function

@member_bp.route('/dashboard')
@login_required
def dashboard():
    """Member dashboard"""
    current_date = date.today()
    
    # Get active policies
    active_policies = current_user.policies.filter_by(is_active=True).all()
    
    # Get recent transactions
    recent_transactions = current_user.transactions.order_by(
        TransactionModel.created_at.desc()
    ).limit(5).all()
    
    # Check for overdue premiums
    overdue_policies = []
    for policy in active_policies:
        if policy.next_payment_date and policy.next_payment_date < current_date:
            overdue_policies.append(policy)
    
    return render_template('member/dashboard.html',
                         user=current_user,
                         policies=active_policies,
                         transactions=recent_transactions,
                         overdue_policies=overdue_policies,
                         current_date=current_date)

@member_bp.route('/deposit', methods=['GET', 'POST'])
@login_required
def deposit():
    """Deposit money with 5% fee"""
    form = DepositForm()
    
    if form.validate_on_submit():
        try:
            amount = float(form.amount.data)
            if amount <= 0:
                flash('Invalid amount.', 'danger')
                return redirect(url_for('member.deposit'))
                
            admin_fee = amount * 0.05  # 5% fee
            net_amount = amount - admin_fee
            
            # Special handling for first deposit (joining fee)
            if not current_user.registration_fee_paid:
                if amount < 250:
                    flash('First deposit must be at least R250 to pay the joining fee.', 'warning')
                    return redirect(url_for('member.deposit'))
                
                # Deduct joining fee first
                joining_fee = 250.00
                net_after_joining = net_amount - joining_fee
                
                if net_after_joining < 0:
                    required = (250 / 0.95)
                    flash(f'Deposit too small. Need at least R{required:.2f} to cover joining fee.', 'warning')
                    return redirect(url_for('member.deposit'))
                
                # Update user
                current_user.registration_fee_paid = True
                current_user.virtual_balance += net_after_joining
                
                # Create joining fee transaction
                joining_transaction = TransactionModel(
                    user_id=current_user.id,
                    transaction_type='joining_fee',
                    reference='JOINING-FEE',
                    description='One-time registration fee',
                    gross_amount=250.00,
                    admin_fee=0.00,
                    net_amount=-250.00,
                    balance_after=current_user.virtual_balance
                )
                db.session.add(joining_transaction)
                
                flash('✓ R250 joining fee paid! Platform unlocked.', 'success')
            else:
                # Normal deposit
                current_user.virtual_balance += net_amount
            
            # Create deposit transaction
            deposit_transaction = TransactionModel(
                user_id=current_user.id,
                transaction_type='deposit',
                reference=f'DEP-{datetime.now().strftime("%Y%m%d%H%M%S")}',
                description='Deposit to virtual balance',
                gross_amount=amount,
                admin_fee=admin_fee,
                net_amount=net_amount,
                balance_after=current_user.virtual_balance
            )
            db.session.add(deposit_transaction)
            
            db.session.commit()
            
            flash(f'✓ Deposit successful! R{net_amount:.2f} added to your balance (R{admin_fee:.2f} fee deducted).', 'success')
            return redirect(url_for('member.dashboard'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f'Deposit error: {str(e)}')
            flash('An error occurred. Please try again.', 'danger')
    
    # Calculate fee preview for display
    fee_preview = {
        '100': 5.00,
        '1000': 50.00,
        '10000': 500.00,
        '50000': 2500.00
    }
    
    return render_template('member/deposit.html', 
                         form=form, 
                         fee_preview=fee_preview,
                         user=current_user)

@member_bp.route('/policy/create', methods=['GET', 'POST'])
@login_required
@check_joining_fee_paid
def create_policy():
    """Create a new policy"""
    form = PolicyForm()
    
    if form.validate_on_submit():
        try:
            # Generate policy number
            policy_number = generate_policy_number()
            
            # Get coverage amount from config
            from config import Config
            coverage_amount = Config.COVERAGE_OPTIONS[form.policy_type.data]
            
            # Create policy
            policy = PolicyModel(
                policy_number=policy_number,
                user_id=current_user.id,
                name=form.name.data,
                policy_type=form.policy_type.data,
                coverage_amount=coverage_amount,
                next_payment_date=date.today() + timedelta(days=30)
            )
            db.session.add(policy)
            db.session.flush()  # Get policy ID without committing
            
            # Add policy holder as first member
            # FIXED: Properly parse SA ID number (YYMMDD format)
            id_number = current_user.id_number
            if len(id_number) >= 6:
                try:
                    # Extract YYMMDD from ID
                    yy = int(id_number[0:2])
                    mm = int(id_number[2:4])
                    dd = int(id_number[4:6])
                    
                    # Determine century (00-49 = 2000s, 50-99 = 1900s)
                    current_year = date.today().year
                    century = 2000 if yy <= int(str(current_year)[2:4]) else 1900
                    year = century + yy
                    
                    # Validate date components
                    if mm < 1 or mm > 12 or dd < 1 or dd > 31:
                        raise ValueError("Invalid date components")
                    
                    est_dob = date(year, mm, dd)
                    
                    # Validate the date is reasonable (not in future, not too old)
                    age = calculate_age(est_dob)
                    if age < 0 or age > 120:
                        raise ValueError("Age out of valid range")
                        
                except Exception as e:
                    logger.warning(f"Could not parse ID date for user {current_user.id}, using fallback: {e}")
                    # Fallback: estimate age 35 as middle ground
                    est_dob = date(1988, 1, 1)
            else:
                est_dob = date(1988, 1, 1)
            
            member_age = calculate_age(est_dob)
            member_premium = calculate_premium(member_age)
            
            policy_holder_member = CoveredMemberModel(
                policy_id=policy.id,
                first_name=current_user.first_name,
                last_name=current_user.last_name,
                id_number=current_user.id_number,
                date_of_birth=est_dob,
                relationship='policy_holder',
                monthly_premium=member_premium,
                is_active=True
            )
            db.session.add(policy_holder_member)
            
            # Update policy premium
            policy.monthly_premium = member_premium
            
            db.session.commit()
            
            logger.info(f"Policy created: {policy_number} by user {current_user.email}")
            flash(f'✓ Policy created! Policy number: {policy_number}', 'success')
            return redirect(url_for('member.view_policy', policy_id=policy.id))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f'Policy creation error: {str(e)}')
            flash('An error occurred. Please try again.', 'danger')
    
    return render_template('member/policy_create.html', form=form)

@member_bp.route('/policy/<int:policy_id>')
@login_required
@check_joining_fee_paid
def view_policy(policy_id):
    """View policy details"""
    policy = PolicyModel.query.get_or_404(policy_id)
    
    # Security check
    if policy.user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('member.dashboard'))
    
    active_members = policy.members.filter_by(is_active=True).all()
    total_monthly_premium = sum(m.monthly_premium for m in active_members)
    
    current_date = date.today()
    
    return render_template('member/policy_view.html',
                         policy=policy,
                         members=active_members,
                         total_premium=total_monthly_premium,
                         max_members=current_app.config['MAX_MEMBERS_PER_POLICY'],
                         current_date=current_date)

@member_bp.route('/policy/<int:policy_id>/add-member', methods=['GET', 'POST'])
@login_required
@check_joining_fee_paid
def add_member(policy_id):
    """Add member to policy"""
    policy = PolicyModel.query.get_or_404(policy_id)
    
    # Security check
    if policy.user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('member.dashboard'))
    
    # Check member limit
    active_members_count = policy.members.filter_by(is_active=True).count()
    if active_members_count >= current_app.config['MAX_MEMBERS_PER_POLICY']:
        flash(f'Maximum {current_app.config["MAX_MEMBERS_PER_POLICY"]} members per policy reached.', 'warning')
        return redirect(url_for('member.view_policy', policy_id=policy_id))
    
    form = MemberForm()
    
    if form.validate_on_submit():
        try:
            # Check if ID number already exists in this policy
            existing = policy.members.filter_by(id_number=form.id_number.data, is_active=True).first()
            if existing:
                flash('This ID number is already added to this policy.', 'warning')
                return redirect(url_for('member.add_member', policy_id=policy_id))
            
            # Calculate premium based on age
            age = calculate_age(form.date_of_birth.data)
            premium = calculate_premium(age)
            
            # CRITICAL FIX: Read file data for database storage
            id_doc_file = form.id_document.data
            file_data = id_doc_file.read()
            filename = id_doc_file.filename
            mimetype = id_doc_file.content_type
            
            # Also save to filesystem as backup (but will be lost on deploy)
            id_doc_file.seek(0)  # Reset file pointer
            filepath = save_uploaded_file(
                id_doc_file, 
                'ids',
                f"{policy_id}_{form.id_number.data}"
            )
            
            # Create member with file stored in database
            member = CoveredMemberModel(
                policy_id=policy_id,
                first_name=form.first_name.data.title().strip(),
                last_name=form.last_name.data.title().strip(),
                id_number=form.id_number.data.strip(),
                date_of_birth=form.date_of_birth.data,
                relationship=form.relationship.data,
                monthly_premium=premium,
                id_document_path=filepath,  # May be None if filesystem save failed
                id_document_data=file_data,  # CRITICAL: Stored in PostgreSQL (persistent)
                id_document_filename=filename,
                id_document_mimetype=mimetype,
                is_active=True
            )
            db.session.add(member)
            
            # Update policy premium
            policy.monthly_premium += premium
            
            db.session.commit()
            
            logger.info(f"Member added to policy {policy_id}: {member.get_full_name()}")
            flash(f'✓ {member.get_full_name()} added to policy. Monthly premium: R{premium:.2f}', 'success')
            return redirect(url_for('member.view_policy', policy_id=policy_id))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f'Add member error: {str(e)}')
            flash('An error occurred. Please try again.', 'danger')
    
    return render_template('member/member_add.html', form=form, policy=policy)

@member_bp.route('/policy/<int:policy_id>/pay-premium', methods=['GET', 'POST'])
@login_required
@check_joining_fee_paid
def pay_premium(policy_id):
    """Pay policy premium"""
    policy = PolicyModel.query.get_or_404(policy_id)
    
    # Security check
    if policy.user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('member.dashboard'))
    
    form = PremiumPaymentForm()
    form.policy_id.choices = [(p.id, p.name) for p in current_user.policies.filter_by(is_active=True).all()]
    
    if form.validate_on_submit():
        try:
            selected_policy = PolicyModel.query.get(form.policy_id.data)
            
            if not selected_policy or selected_policy.user_id != current_user.id:
                flash('Invalid policy selected.', 'danger')
                return redirect(url_for('member.dashboard'))
            
            # Calculate total premium
            active_members = selected_policy.members.filter_by(is_active=True).all()
            total_premium = sum(m.monthly_premium for m in active_members)
            
            if total_premium <= 0:
                flash('No premium due for this policy.', 'info')
                return redirect(url_for('member.view_policy', policy_id=policy_id))
            
            # Check balance
            if current_user.virtual_balance < total_premium:
                flash(f'Insufficient balance. Required: R{total_premium:.2f}', 'danger')
                return redirect(url_for('member.pay_premium', policy_id=policy_id))
            
            # Deduct from balance
            current_user.virtual_balance -= total_premium
            
            # Update next payment date
            selected_policy.next_payment_date = date.today() + timedelta(days=30)
            
            # Set auto-deduction if selected
            if form.enable_auto_deduction.data == 'auto':
                selected_policy.auto_deduction = True
            
            # Create transaction
            transaction = TransactionModel(
                user_id=current_user.id,
                transaction_type='premium_payment',
                reference=selected_policy.policy_number,
                description=f'Premium payment for {selected_policy.name}',
                gross_amount=total_premium,
                admin_fee=0.00,
                net_amount=-total_premium,
                balance_after=current_user.virtual_balance
            )
            db.session.add(transaction)
            
            db.session.commit()
            
            flash(f'✓ Premium paid! R{total_premium:.2f} deducted. Next payment due: {selected_policy.next_payment_date}', 'success')
            return redirect(url_for('member.dashboard'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f'Premium payment error: {str(e)}')
            flash('An error occurred. Please try again.', 'danger')
    
    # Calculate premium for display
    active_members = policy.members.filter_by(is_active=True).all()
    total_premium = sum(m.monthly_premium for m in active_members)
    
    return render_template('member/pay_premium.html',
                         form=form,
                         policy=policy,
                         total_premium=total_premium,
                         user=current_user,
                         days30=timedelta(days=30))

@member_bp.route('/claim/submit', methods=['GET', 'POST'])
@login_required
@check_joining_fee_paid
def submit_claim():
    """Submit a claim (auto-approved)"""
    # Get all active members from user's policies
    all_members = []
    for policy in current_user.policies.filter_by(is_active=True).all():
        active_members = policy.members.filter_by(is_active=True, has_claim=False).all()
        all_members.extend([(m.id, f"{m.get_full_name()} - {policy.name}") for m in active_members])
    
    if not all_members:
        flash('No eligible members found for claim.', 'warning')
        return redirect(url_for('member.dashboard'))
    
    form = ClaimForm()
    form.member_id.choices = all_members
    
    if form.validate_on_submit():
        try:
            member = CoveredMemberModel.query.get(form.member_id.data)
            if not member:
                flash('Invalid member selected.', 'danger')
                return redirect(url_for('member.submit_claim'))
                
            policy = member.policy
            
            # Verify member belongs to user
            if policy.user_id != current_user.id:
                flash('Invalid member selected.', 'danger')
                return redirect(url_for('member.submit_claim'))
            
            # Verify member is active and has no claim
            if not member.is_active or member.has_claim:
                flash('This member is not eligible for a claim.', 'danger')
                return redirect(url_for('member.submit_claim'))
            
            # Generate claim number
            claim_number = generate_claim_number()
            
            # CRITICAL FIX: Read death certificate file data
            death_cert_file = form.death_certificate.data
            file_data = death_cert_file.read()
            filename = death_cert_file.filename
            mimetype = death_cert_file.content_type
            
            # Also try to save to filesystem (will be lost on deploy)
            death_cert_file.seek(0)
            death_cert_filename = save_uploaded_file(
                death_cert_file,
                'death_certs',
                f"{claim_number}"
            )
            
            # Calculate payout (coverage - 10% fee)
            admin_fee = policy.coverage_amount * 0.10
            net_payout = policy.coverage_amount - admin_fee
            
            # Create claim (always approved) with file in database
            claim = ClaimModel(
                claim_number=claim_number,
                policy_id=policy.id,
                member_id=member.id,
                deceased_name=member.get_full_name(),
                deceased_id_number=member.id_number,
                deceased_age=calculate_age(member.date_of_birth),
                date_of_death=form.date_of_death.data,
                cause_of_death=form.cause_of_death.data,
                place_of_death=form.place_of_death.data,
                death_certificate_path=death_cert_filename,  # May be None
                death_certificate_data=file_data,  # CRITICAL: Stored in PostgreSQL
                death_certificate_filename=filename,
                death_certificate_mimetype=mimetype,
                coverage_amount=policy.coverage_amount,
                admin_fee=admin_fee,
                net_payout=net_payout
            )
            db.session.add(claim)
            
            # Update member status
            member.is_active = False
            member.has_claim = True
            
            # Add payout to user balance
            current_user.virtual_balance += net_payout
            
            # Create transaction
            transaction = TransactionModel(
                user_id=current_user.id,
                transaction_type='claim_payout',
                reference=claim_number,
                description=f'Claim payout for {member.get_full_name()}',
                gross_amount=policy.coverage_amount,
                admin_fee=admin_fee,
                net_amount=net_payout,
                balance_after=current_user.virtual_balance
            )
            db.session.add(transaction)
            
            db.session.commit()
            
            logger.info(f"Claim submitted and approved: {claim_number} for {member.get_full_name()}")
            flash(f'✓ Claim approved! R{net_payout:.2f} has been added to your balance (R{admin_fee:.2f} admin fee deducted).', 'success')
            return redirect(url_for('member.dashboard'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f'Claim submission error: {str(e)}')
            flash('An error occurred. Please try again.', 'danger')
    
    return render_template('member/claim_submit.html', form=form)

@member_bp.route('/get-member-details/<int:member_id>')
@login_required
def get_member_details(member_id):
    """Get member details for auto-filling claim form (JSON)"""
    member = CoveredMemberModel.query.get_or_404(member_id)
    policy = member.policy
    
    # Security check
    if policy.user_id != current_user.id:
        return jsonify({'error': 'Access denied'}), 403
    
    if not member.is_active:
        return jsonify({'error': 'Member is not active'}), 400
    
    return jsonify({
        'name': member.get_full_name(),
        'id_number': member.id_number,
        'age': calculate_age(member.date_of_birth),
        'coverage': policy.coverage_amount,
        'policy_name': policy.name
    })

@member_bp.route('/transactions')
@login_required
def transactions():
    """View transaction history"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    transactions_query = current_user.transactions.order_by(
        TransactionModel.created_at.desc()
    )
    
    paginated_transactions = transactions_query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('member/transactions.html',
                         transactions=paginated_transactions,
                         user=current_user)

# CRITICAL FIX: Route to serve uploaded files from database
@member_bp.route('/document/member/<int:member_id>')
@login_required
def view_member_document(member_id):
    """Serve member ID document from database"""
    member = CoveredMemberModel.query.get_or_404(member_id)
    policy = member.policy
    
    # Security check
    if policy.user_id != current_user.id and not current_user.is_admin:
        flash('Access denied.', 'danger')
        return redirect(url_for('member.dashboard'))
    
    if not member.id_document_data:
        flash('Document not found.', 'danger')
        return redirect(url_for('member.view_policy', policy_id=policy.id))
    
    return send_file(
        io.BytesIO(member.id_document_data),
        mimetype=member.id_document_mimetype or 'application/octet-stream',
        as_attachment=True,
        download_name=member.id_document_filename or 'document.pdf'
    )

@member_bp.route('/document/claim/<int:claim_id>')
@login_required
def view_claim_document(claim_id):
    """Serve claim death certificate from database"""
    claim = ClaimModel.query.get_or_404(claim_id)
    
    # Security check
    if claim.policy.user_id != current_user.id and not current_user.is_admin:
        flash('Access denied.', 'danger')
        return redirect(url_for('member.dashboard'))
    
    if not claim.death_certificate_data:
        flash('Document not found.', 'danger')
        return redirect(url_for('member.dashboard'))
    
    return send_file(
        io.BytesIO(claim.death_certificate_data),
        mimetype=claim.death_certificate_mimetype or 'application/octet-stream',
        as_attachment=True,
        download_name=claim.death_certificate_filename or 'death_certificate.pdf'
    )