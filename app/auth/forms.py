from flask_wtf import FlaskForm
from wtforms import BooleanField, HiddenField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from app.models import User

DEPARTMENTS = [
    ("Computer Science & Engineering", "Computer Science & Engineering"),
    ("Information Technology", "Information Technology"),
    ("Electronics & Communication", "Electronics & Communication"),
    ("Electrical & Electronics", "Electrical & Electronics"),
    ("Mechanical Engineering", "Mechanical Engineering"),
    ("Civil Engineering", "Civil Engineering"),
    ("Artificial Intelligence & Data Science", "Artificial Intelligence & Data Science"),
    ("Master of Business Administration", "Master of Business Administration"),
    ("Other", "Other"),
]


def _strip(value):
    return value.strip() if isinstance(value, str) else value


class StudentLoginForm(FlaskForm):
    email = StringField(
        "College Email",
        filters=[_strip],
        validators=[DataRequired(message="Email is required."), Email(), Length(max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password is required."), Length(min=1, max=128)],
    )
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In as Student")


class AdminLoginForm(FlaskForm):
    email = StringField(
        "Admin Email",
        filters=[_strip],
        validators=[DataRequired(message="Admin email is required."), Email(), Length(max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password is required."), Length(min=1, max=128)],
    )
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In to Admin Console")


class StudentRegisterForm(FlaskForm):
    name = StringField(
        "Full Name",
        filters=[_strip],
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=100, message="Name must be between 2 and 100 characters."),
        ],
    )
    email = StringField(
        "College Email",
        filters=[_strip],
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Enter a valid email address."),
            Length(max=120),
        ],
    )
    register_number = StringField(
        "Register Number",
        filters=[_strip],
        validators=[
            DataRequired(message="Register number is required."),
            Length(min=3, max=32, message="Register number must be 3–32 characters."),
            Regexp(
                r"^[A-Za-z0-9\-/]+$",
                message="Register number may only contain letters, numbers, hyphens, or slashes.",
            ),
        ],
    )
    department = SelectField(
        "Department",
        choices=DEPARTMENTS,
        validators=[DataRequired(message="Please select your department.")],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords do not match."),
        ],
    )
    submit = SubmitField("Create Student Account")

    def validate_email(self, field):
        normalized = field.data.strip().lower()
        if User.query.filter_by(email=normalized).first():
            raise ValidationError("An account with this email already exists.")

    def validate_register_number(self, field):
        normalized = field.data.strip().upper()
        if User.query.filter_by(register_number=normalized).first():
            raise ValidationError("This register number is already registered.")


class ForgotPasswordForm(FlaskForm):
    email = StringField(
        "College Email",
        filters=[_strip],
        validators=[DataRequired(message="Email is required."), Email(), Length(max=120)],
    )
    submit = SubmitField("Send Recovery Link")


class ResetPasswordForm(FlaskForm):
    access_token = HiddenField("Access Token", validators=[DataRequired(message="Missing recovery token.")])
    password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("password", message="Passwords do not match."),
        ],
    )
    submit = SubmitField("Update Password")
