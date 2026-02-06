from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired, FileAllowed
from wtforms import StringField, PasswordField, SubmitField, DecimalField, SelectField, DateField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError, NumberRange, Regexp
from datetime import date
import re

class RegistrationForm(FlaskForm):
    """User registration form"""
    email = StringField('Email', validators=[
        DataRequired(),
        Email(message='Enter a valid email address.')
    ])
    first_name = StringField('First Name', validators=[
        DataRequired(),
        Length(min=2, max=50),
        Regexp(r'^[A-Za-z\s\-\'\.]+$', message='Name contains invalid characters.')
    ])
    last_name = StringField('Last Name', validators=[
        DataRequired(),
        Length(min=2, max=50),
        Regexp(r'^[A-Za-z\s\-\'\.]+$', message='Name contains invalid characters.')
    ])
    id_number = StringField('ID Number', validators=[
        DataRequired(),
        Length(min=13, max=13, message='ID number must be 13 digits.'),
        Regexp(r'^\d{13}$', message='ID number must be exactly 13 digits.')
    ])
    phone_number = StringField('Phone Number', validators=[
        DataRequired(),
        Length(min=10, max=10, message='Phone number must be 10 digits.'),
        Regexp(r'^\d{10}$', message='Phone number must be exactly 10 digits.')
    ])
    address = StringField('Address', validators=[
        DataRequired(),
        Length(min=5, max=200)
    ])
    password = PasswordField('Password', validators=[
        DataRequired(),
        Length(min=8, message='Password must be at least 8 characters.'),
        Regexp(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)', message='Password must contain uppercase, lowercase, and number.')
    ])
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(),
        EqualTo('password', message='Passwords must match.')
    ])
    submit = SubmitField('Register')
    
    def validate_id_number(self, field):
        """Validate South African ID number format"""
        if not field.data.isdigit():
            raise ValidationError('ID number must contain only digits.')
        
        # Basic SA ID validation (first 6 digits are YYMMDD)
        date_part = field.data[:6]
        try:
            year = int(date_part[:2])
            month = int(date_part[2:4])
            day = int(date_part[4:6])
            
            if month < 1 or month > 12:
                raise ValidationError('Invalid date in ID number (month).')
            if day < 1 or day > 31:
                raise ValidationError('Invalid date in ID number (day).')
        except ValueError:
            raise ValidationError('Invalid date format in ID number.')
    
    def validate_phone_number(self, field):
        """Validate phone number"""
        if not field.data.isdigit():
            raise ValidationError('Phone number must contain only digits.')
        
        # Basic SA mobile validation (starts with 0)
        if not field.data.startswith('0'):
            raise ValidationError('Phone number must start with 0 (e.g., 0821234567).')

class LoginForm(FlaskForm):
    """Login form"""
    email = StringField('Email', validators=[
        DataRequired(),
        Email()
    ])
    password = PasswordField('Password', validators=[
        DataRequired()
    ])
    submit = SubmitField('Login')

class DepositForm(FlaskForm):
    """Deposit form with preset amounts"""
    amount = DecimalField('Amount (R)', validators=[
        DataRequired(),
        NumberRange(min=10, max=50000, message='Amount must be between R10 and R50,000')
    ], places=2)
    submit = SubmitField('Deposit')

class PolicyForm(FlaskForm):
    """Create new policy form"""
    name = StringField('Policy Name (e.g., "Family Cover")', validators=[
        DataRequired(),
        Length(min=2, max=100),
        Regexp(r'^[\w\s\-\'\.]+$', message='Name contains invalid characters.')
    ])
    policy_type = SelectField('Coverage Type', choices=[
        ('basic', 'Basic (R10,000 coverage)'),
        ('standard', 'Standard (R25,000 coverage)'),
        ('comprehensive', 'Comprehensive (R50,000 coverage)')
    ], validators=[DataRequired()])
    submit = SubmitField('Create Policy')

class MemberForm(FlaskForm):
    """Add member to policy form"""
    first_name = StringField('First Name', validators=[
        DataRequired(),
        Length(min=2, max=50),
        Regexp(r'^[A-Za-z\s\-\'\.]+$', message='Name contains invalid characters.')
    ])
    last_name = StringField('Last Name', validators=[
        DataRequired(),
        Length(min=2, max=50),
        Regexp(r'^[A-Za-z\s\-\'\.]+$', message='Name contains invalid characters.')
    ])
    id_number = StringField('ID Number', validators=[
        DataRequired(),
        Length(min=13, max=13, message='ID number must be 13 digits.'),
        Regexp(r'^\d{13}$', message='ID number must be exactly 13 digits.')
    ])
    date_of_birth = DateField('Date of Birth', validators=[
        DataRequired()
    ], format='%Y-%m-%d')
    relationship = SelectField('Relationship', choices=[
        ('spouse', 'Spouse'),
        ('child', 'Child'),
        ('parent', 'Parent'),
        ('sibling', 'Sibling'),
        ('other', 'Other Relative')
    ], validators=[DataRequired()])
    id_document = FileField('ID Document (PDF/Image)', validators=[
        FileRequired(),
        FileAllowed(['pdf', 'png', 'jpg', 'jpeg'], 'PDF or images only!')
    ])
    submit = SubmitField('Add Member')
    
    def validate_date_of_birth(self, field):
        """Ensure date is in the past"""
        if field.data > date.today():
            raise ValidationError('Date of birth cannot be in the future.')
        
        # Calculate age
        today = date.today()
        age = today.year - field.data.year - ((today.month, today.day) < (field.data.month, field.data.day))
        
        if age > 120:
            raise ValidationError('Please enter a valid date of birth (age cannot exceed 120).')
        
        if age < 0:
            raise ValidationError('Date of birth cannot be in the future.')
    
    def validate_id_number(self, field):
        """Validate South African ID number"""
        if not field.data.isdigit():
            raise ValidationError('ID number must contain only digits.')

class ClaimForm(FlaskForm):
    """Submit claim form"""
    member_id = SelectField('Deceased Member', coerce=int, validators=[
        DataRequired()
    ])
    date_of_death = DateField('Date of Death', validators=[
        DataRequired()
    ], format='%Y-%m-%d')
    cause_of_death = StringField('Cause of Death', validators=[
        DataRequired(),
        Length(min=2, max=200)
    ])
    place_of_death = StringField('Place of Death', validators=[
        DataRequired(),
        Length(min=2, max=200)
    ])
    death_certificate = FileField('Death Certificate (PDF/Image)', validators=[
        FileRequired(),
        FileAllowed(['pdf', 'png', 'jpg', 'jpeg'], 'PDF or images only!')
    ])
    submit = SubmitField('Submit Claim')
    
    def validate_date_of_death(self, field):
        """Ensure death date is reasonable"""
        if field.data > date.today():
            raise ValidationError('Date of death cannot be in the future.')
        
        # Cannot be more than 1 year in the past for claim
        one_year_ago = date.today().replace(year=date.today().year - 1)
        if field.data < one_year_ago:
            raise ValidationError('Claims must be submitted within 1 year of death.')

class PremiumPaymentForm(FlaskForm):
    """Pay premium form"""
    policy_id = SelectField('Policy', coerce=int, validators=[
        DataRequired()
    ])
    enable_auto_deduction = SelectField('Payment Option', choices=[
        ('once', 'Pay Once'),
        ('auto', 'Enable Auto-Deduction')
    ], validators=[DataRequired()])
    submit = SubmitField('Pay Premium')