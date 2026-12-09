from datetime import date, timedelta
from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, StringField, SubmitField, TextAreaField, TimeField
from wtforms.validators import DataRequired, Length, Regexp, ValidationError

from app.auth.forms import DEPARTMENTS


def _strip(value):
    return value.strip() if isinstance(value, str) else value


class GatePassApplicationForm(FlaskForm):
    applicant_name = StringField(
        "Full Name",
        filters=[_strip],
        validators=[
            DataRequired(message="Name is required."),
            Length(min=2, max=100, message="Name must be between 2 and 100 characters."),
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
        validators=[DataRequired(message="Department is required.")],
    )
    leaving_date = DateField(
        "Date of Leaving",
        format="%Y-%m-%d",
        validators=[DataRequired(message="Leaving date is required.")],
    )
    leaving_time = TimeField(
        "Out-Time",
        format="%H:%M",
        validators=[DataRequired(message="Planned out-time is required.")],
    )
    expected_return_time = TimeField(
        "Expected Return Time",
        format="%H:%M",
        validators=[DataRequired(message="Expected return time is required.")],
    )
    reason = TextAreaField(
        "Reason for Leaving",
        filters=[_strip],
        validators=[
            DataRequired(message="Reason is required."),
            Length(
                min=10,
                max=500,
                message="Please provide a clear reason between 10 and 500 characters.",
            ),
        ],
    )
    submit = SubmitField("Submit Gate Pass Request")

    def validate_leaving_date(self, field):
        if field.data is None:
            return
        today = date.today()
        if field.data < today:
            raise ValidationError("Leaving date cannot be in the past.")
        if field.data > today + timedelta(days=30):
            raise ValidationError("Gate pass can only be requested up to 30 days in advance.")

    def validate_expected_return_time(self, field):
        if field.data is None or self.leaving_time.data is None:
            return
        if field.data <= self.leaving_time.data:
            raise ValidationError("Expected return time must be later than out-time.")
