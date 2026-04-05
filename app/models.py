from datetime import datetime, timezone

from . import db


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False, index=True)
    short_description = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    image = db.Column(db.String(255), nullable=True)
    stock_quantity = db.Column(db.Integer, default=0, nullable=False)
    featured = db.Column(db.Boolean, default=False, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    image = db.Column(db.String(255), nullable=True)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class CustomerOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_type = db.Column(db.String(20), nullable=False)  # product or service
    item_id = db.Column(db.Integer, nullable=False)
    item_name = db.Column(db.String(120), nullable=False)
    customer_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False, index=True)
    phone = db.Column(db.String(30), nullable=False)
    address_or_pickup_location = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    payment_reference = db.Column(db.String(80), unique=True, nullable=True, index=True)
    pesapal_tracking_id = db.Column(db.String(120), nullable=True, index=True)
    payment_gateway = db.Column(db.String(20), default="pesapal", nullable=False)
    payment_status = db.Column(db.String(20), default="pending", nullable=False, index=True)
    order_status = db.Column(db.String(20), default="new", nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    paid_at = db.Column(db.DateTime, nullable=True)

    def mark_paid(self):
        self.payment_status = "paid"
        self.paid_at = datetime.now(timezone.utc)
        if self.order_status == "cancelled":
            return
        self.order_status = "processing"


class SystemSetting(db.Model):
    """Key/value store for persisted runtime settings (e.g. Pesapal token, IPN ID).

    Using the database instead of in-process globals ensures all Gunicorn
    workers share the same cached values.
    """

    __tablename__ = "system_setting"

    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.Text, nullable=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
