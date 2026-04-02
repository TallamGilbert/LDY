from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField,
    DecimalField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional


class ProductCheckoutForm(FlaskForm):
    customer_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    phone = StringField("Phone", validators=[DataRequired(), Length(max=30)])
    address = TextAreaField("Delivery Address", validators=[DataRequired(), Length(max=255)])
    quantity = IntegerField("Quantity", validators=[DataRequired(), NumberRange(min=1)], default=1)
    submit = SubmitField("Proceed to Paystack")


class ServiceCheckoutForm(FlaskForm):
    customer_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    phone = StringField("Phone", validators=[DataRequired(), Length(max=30)])
    pickup_location = TextAreaField("Pickup Location", validators=[DataRequired(), Length(max=255)])
    quantity = IntegerField("Quantity", validators=[DataRequired(), NumberRange(min=1)], default=1)
    submit = SubmitField("Proceed to Paystack")


class ContactForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    message = TextAreaField("Message", validators=[DataRequired(), Length(max=500)])
    submit = SubmitField("Send Message")


class AdminLoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Login")


class ProductForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=120)])
    slug = StringField("Slug", validators=[DataRequired(), Length(max=140)])
    category = SelectField(
        "Category",
        validators=[DataRequired()],
        choices=[
            ("Washing Equipment", "Washing Equipment"),
            ("Drying Equipment", "Drying Equipment"),
            ("Ironing & Finishing Equipment", "Ironing & Finishing Equipment"),
            ("Cleaning & Chemical Supplies", "Cleaning & Chemical Supplies"),
            ("Laundry Handling & Storage", "Laundry Handling & Storage"),
            ("Commercial Laundry Equipment", "Commercial Laundry Equipment"),
            ("Specialized Cleaning Equipment", "Specialized Cleaning Equipment"),
            ("Accessories & Spare Parts", "Accessories & Spare Parts"),
        ],
    )
    short_description = StringField("Short Description", validators=[DataRequired(), Length(max=255)])
    description = TextAreaField("Full Description", validators=[DataRequired()])
    price = DecimalField("Price", validators=[DataRequired(), NumberRange(min=0)], places=2)
    stock_quantity = IntegerField("Stock Quantity", validators=[DataRequired(), NumberRange(min=0)])
    featured = BooleanField("Featured")
    active = BooleanField("Active", default=True)
    image = FileField(
        "Upload Image",
        validators=[Optional(), FileAllowed(["jpg", "jpeg", "png", "webp"], "Images only!")],
    )
    submit = SubmitField("Save Product")


class ServiceForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=120)])
    slug = StringField("Slug", validators=[DataRequired(), Length(max=140)])
    description = TextAreaField("Description", validators=[DataRequired()])
    unit_price = DecimalField("Unit Price", validators=[DataRequired(), NumberRange(min=0)], places=2)
    active = BooleanField("Active", default=True)
    image = FileField(
        "Upload Image",
        validators=[Optional(), FileAllowed(["jpg", "jpeg", "png", "webp"], "Images only!")],
    )
    submit = SubmitField("Save Service")


class OrderStatusForm(FlaskForm):
    order_status = SelectField(
        "Order Status",
        choices=[
            ("new", "new"),
            ("processing", "processing"),
            ("completed", "completed"),
            ("cancelled", "cancelled"),
        ],
    )
    submit = SubmitField("Update")
