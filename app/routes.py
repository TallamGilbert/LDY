import os
import uuid
from decimal import Decimal
from functools import wraps

from flask import current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from . import db
from .forms import (
    AdminLoginForm,
    ContactForm,
    OrderStatusForm,
    ProductForm,
    ServiceForm,
)
from .models import CustomerOrder, Product, Service
from .payments import initialize_paystack_payment, verify_paystack_payment


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Please log in as admin.", "warning")
            return redirect(url_for("admin_login"))
        return view_func(*args, **kwargs)

    return wrapper


def money_to_minor_units(amount):
    amount_decimal = Decimal(amount)
    return int(amount_decimal * 100)


def generate_reference(prefix="LDY"):
    token = uuid.uuid4().hex[:10].upper()
    return f"{prefix}-{token}"


def build_direct_checkout_email(reference):
    return f"guest+{reference.lower()}@laundryhub.com"


def save_uploaded_image(file_obj):
    if not file_obj or not file_obj.filename:
        return None

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    filename = secure_filename(file_obj.filename)
    unique_name = f"{uuid.uuid4().hex}_{filename}"
    save_path = upload_dir / unique_name
    file_obj.save(save_path)
    return f"images/uploads/{unique_name}"


def init_routes(app):
    @app.route("/")
    def index():
        featured_products = Product.query.filter_by(active=True, featured=True).limit(6).all()
        shop_products = Product.query.filter_by(active=True).order_by(Product.created_at.desc()).all()
        services = Service.query.filter_by(active=True).limit(6).all()
        return render_template(
            "index.html",
            featured_products=featured_products,
            shop_products=shop_products,
            services=services,
            title="LaundryHub - Equipment & Laundry Services",
            meta_description="Buy laundry equipment and pay for professional laundry services online.",
        )

    @app.route("/shop")
    def shop():
        query = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()

        products_query = Product.query.filter_by(active=True)
        if query:
            products_query = products_query.filter(
                or_(
                    Product.name.ilike(f"%{query}%"),
                    Product.short_description.ilike(f"%{query}%"),
                    Product.category.ilike(f"%{query}%"),
                )
            )
        if category:
            products_query = products_query.filter_by(category=category)

        products = products_query.order_by(Product.created_at.desc()).all()
        categories = (
            db.session.query(Product.category)
            .filter(Product.active.is_(True))
            .distinct()
            .order_by(Product.category.asc())
            .all()
        )

        return render_template(
            "shop.html",
            products=products,
            categories=[c[0] for c in categories],
            selected_category=category,
            search_query=query,
            title="Laundry Equipment Shop",
            meta_description="Shop washing machines, dryers, irons, steamers, detergents, and accessories.",
        )

    @app.route("/services")
    def services():
        service_items = Service.query.filter_by(active=True).order_by(Service.created_at.desc()).all()
        return render_template(
            "services.html",
            services=service_items,
            title="Laundry Services",
            meta_description="Pay for shirt washing, suit cleaning, duvet cleaning, and more.",
        )

    @app.route("/product/<slug>")
    def product_detail(slug):
        product = Product.query.filter_by(slug=slug, active=True).first_or_404()
        return render_template(
            "product_detail.html",
            product=product,
            title=f"{product.name} - Laundry Equipment",
            meta_description=product.short_description,
        )

    @app.route("/service/<slug>")
    def service_detail(slug):
        service = Service.query.filter_by(slug=slug, active=True).first_or_404()
        return render_template(
            "service_detail.html",
            service=service,
            title=f"{service.name} - Laundry Service",
            meta_description=service.description[:155],
        )

    @app.route("/buy/product/<int:product_id>")
    def buy_product(product_id):
        product = Product.query.filter_by(id=product_id, active=True).first_or_404()
        quantity = max(request.args.get("quantity", default=1, type=int) or 1, 1)
        total_amount = Decimal(product.price) * quantity

        if product.stock_quantity < quantity:
            flash("Requested quantity is not available in stock.", "danger")
            return redirect(url_for("shop"))

        reference = generate_reference("PRD")
        order = CustomerOrder(
            order_type="product",
            item_id=product.id,
            item_name=product.name,
            customer_name="Direct Checkout Customer",
            email=build_direct_checkout_email(reference),
            phone="N/A",
            address_or_pickup_location="Not provided (direct checkout)",
            quantity=quantity,
            unit_price=product.price,
            total_amount=total_amount,
            payment_reference=reference,
            payment_status="pending",
            order_status="new",
        )
        db.session.add(order)
        db.session.commit()

        callback_url = url_for("paystack_callback", _external=True)
        metadata = {
            "order_id": order.id,
            "order_type": "product",
            "customer_name": order.customer_name,
            "item_name": order.item_name,
            "quantity": quantity,
            "direct_checkout": True,
        }

        try:
            response_data = initialize_paystack_payment(
                email=order.email,
                amount=money_to_minor_units(total_amount),
                reference=reference,
                callback_url=callback_url,
                metadata=metadata,
            )
            if not response_data.get("status"):
                raise ValueError(response_data.get("message", "Unable to initialize transaction."))

            pay_data = response_data["data"]
            order.paystack_access_code = pay_data.get("access_code")
            order.payment_status = "initiated"
            db.session.commit()
            return redirect(pay_data["authorization_url"])
        except Exception as exc:  # noqa: BLE001
            order.payment_status = "failed"
            db.session.commit()
            flash(f"Payment initialization failed: {exc}", "danger")
            return redirect(url_for("payment_failed", reference=reference))

    @app.route("/buy/service/<int:service_id>")
    def buy_service(service_id):
        service = Service.query.filter_by(id=service_id, active=True).first_or_404()
        quantity = max(request.args.get("quantity", default=1, type=int) or 1, 1)
        total_amount = Decimal(service.unit_price) * quantity

        reference = generate_reference("SRV")
        order = CustomerOrder(
            order_type="service",
            item_id=service.id,
            item_name=service.name,
            customer_name="Direct Checkout Customer",
            email=build_direct_checkout_email(reference),
            phone="N/A",
            address_or_pickup_location="Not provided (direct checkout)",
            quantity=quantity,
            unit_price=service.unit_price,
            total_amount=total_amount,
            payment_reference=reference,
            payment_status="pending",
            order_status="new",
        )
        db.session.add(order)
        db.session.commit()

        callback_url = url_for("paystack_callback", _external=True)
        metadata = {
            "order_id": order.id,
            "order_type": "service",
            "customer_name": order.customer_name,
            "item_name": order.item_name,
            "quantity": quantity,
            "direct_checkout": True,
        }

        try:
            response_data = initialize_paystack_payment(
                email=order.email,
                amount=money_to_minor_units(total_amount),
                reference=reference,
                callback_url=callback_url,
                metadata=metadata,
            )
            if not response_data.get("status"):
                raise ValueError(response_data.get("message", "Unable to initialize transaction."))

            pay_data = response_data["data"]
            order.paystack_access_code = pay_data.get("access_code")
            order.payment_status = "initiated"
            db.session.commit()
            return redirect(pay_data["authorization_url"])
        except Exception as exc:  # noqa: BLE001
            order.payment_status = "failed"
            db.session.commit()
            flash(f"Payment initialization failed: {exc}", "danger")
            return redirect(url_for("payment_failed", reference=reference))

    @app.route("/paystack/callback")
    def paystack_callback():
        reference = request.args.get("reference")
        if not reference:
            flash("Missing payment reference.", "danger")
            return redirect(url_for("payment_failed"))

        order = CustomerOrder.query.filter_by(payment_reference=reference).first()
        if not order:
            flash("Order not found for this payment reference.", "danger")
            return redirect(url_for("payment_failed"))

        try:
            verification = verify_paystack_payment(reference)
            verified = verification.get("status") and verification.get("data", {}).get("status") == "success"

            if verified:
                order.mark_paid()
                if order.order_type == "product":
                    product = Product.query.get(order.item_id)
                    if product:
                        product.stock_quantity = max(product.stock_quantity - order.quantity, 0)
                db.session.commit()
                return redirect(url_for("payment_success", reference=reference))

            order.payment_status = "failed"
            db.session.commit()
            return redirect(url_for("payment_failed", reference=reference))
        except Exception:  # noqa: BLE001
            order.payment_status = "failed"
            db.session.commit()
            return redirect(url_for("payment_failed", reference=reference))

    @app.route("/payment/success")
    def payment_success():
        reference = request.args.get("reference")
        order = CustomerOrder.query.filter_by(payment_reference=reference).first() if reference else None
        return render_template(
            "payment_success.html",
            order=order,
            title="Payment Successful",
            meta_description="Your payment was successful.",
        )

    @app.route("/payment/failed")
    def payment_failed():
        reference = request.args.get("reference")
        order = CustomerOrder.query.filter_by(payment_reference=reference).first() if reference else None
        return render_template(
            "payment_failed.html",
            order=order,
            title="Payment Failed",
            meta_description="Your payment was not completed.",
        )

    @app.route("/about")
    def about():
        return render_template(
            "about.html",
            title="About Us",
            meta_description="About our laundry business and mission.",
        )

    @app.route("/contact", methods=["GET", "POST"])
    def contact():
        form = ContactForm()
        if form.validate_on_submit():
            flash("Message received. We will contact you shortly.", "success")
            return redirect(url_for("contact"))
        return render_template(
            "contact.html",
            form=form,
            title="Contact Us",
            meta_description="Contact our laundry team for support and inquiries.",
        )

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        form = AdminLoginForm()
        if form.validate_on_submit():
            if (
                form.username.data == current_app.config["ADMIN_USERNAME"]
                and form.password.data == current_app.config["ADMIN_PASSWORD"]
            ):
                session["admin_logged_in"] = True
                flash("Welcome back, admin.", "success")
                return redirect(url_for("admin_dashboard"))
            flash("Invalid admin credentials.", "danger")
        return render_template("admin/login.html", form=form, title="Admin Login")

    @app.route("/admin/logout")
    @admin_required
    def admin_logout():
        session.pop("admin_logged_in", None)
        flash("Logged out successfully.", "success")
        return redirect(url_for("admin_login"))

    @app.route("/admin/dashboard")
    @admin_required
    def admin_dashboard():
        return render_template(
            "admin/dashboard.html",
            product_count=Product.query.count(),
            service_count=Service.query.count(),
            order_count=CustomerOrder.query.count(),
            paid_count=CustomerOrder.query.filter_by(payment_status="paid").count(),
            title="Admin Dashboard",
        )

    @app.route("/admin/products", methods=["GET", "POST"])
    @admin_required
    def admin_products():
        form = ProductForm()
        if form.validate_on_submit():
            image_path = save_uploaded_image(form.image.data)
            product = Product(
                name=form.name.data.strip(),
                slug=form.slug.data.strip().lower(),
                category=form.category.data,
                short_description=form.short_description.data.strip(),
                description=form.description.data.strip(),
                price=form.price.data,
                stock_quantity=form.stock_quantity.data,
                featured=form.featured.data,
                active=form.active.data,
                image=image_path,
            )
            db.session.add(product)
            db.session.commit()
            flash("Product created.", "success")
            return redirect(url_for("admin_products"))
        products = Product.query.order_by(Product.created_at.desc()).all()
        return render_template("admin/products.html", form=form, products=products, title="Manage Products")

    @app.route("/admin/products/<int:product_id>/edit", methods=["GET", "POST"])
    @admin_required
    def admin_edit_product(product_id):
        product = Product.query.get_or_404(product_id)
        form = ProductForm(obj=product)
        if form.validate_on_submit():
            product.name = form.name.data.strip()
            product.slug = form.slug.data.strip().lower()
            product.category = form.category.data
            product.short_description = form.short_description.data.strip()
            product.description = form.description.data.strip()
            product.price = form.price.data
            product.stock_quantity = form.stock_quantity.data
            product.featured = form.featured.data
            product.active = form.active.data
            image_path = save_uploaded_image(form.image.data)
            if image_path:
                product.image = image_path
            db.session.commit()
            flash("Product updated.", "success")
            return redirect(url_for("admin_products"))
        return render_template("admin/edit_product.html", form=form, product=product, title="Edit Product")

    @app.route("/admin/products/<int:product_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_product(product_id):
        product = Product.query.get_or_404(product_id)
        db.session.delete(product)
        db.session.commit()
        flash("Product deleted.", "info")
        return redirect(url_for("admin_products"))

    @app.route("/admin/services", methods=["GET", "POST"])
    @admin_required
    def admin_services():
        form = ServiceForm()
        if form.validate_on_submit():
            image_path = save_uploaded_image(form.image.data)
            service = Service(
                name=form.name.data.strip(),
                slug=form.slug.data.strip().lower(),
                description=form.description.data.strip(),
                unit_price=form.unit_price.data,
                active=form.active.data,
                image=image_path,
            )
            db.session.add(service)
            db.session.commit()
            flash("Service created.", "success")
            return redirect(url_for("admin_services"))
        services = Service.query.order_by(Service.created_at.desc()).all()
        return render_template("admin/services.html", form=form, services=services, title="Manage Services")

    @app.route("/admin/services/<int:service_id>/edit", methods=["GET", "POST"])
    @admin_required
    def admin_edit_service(service_id):
        service = Service.query.get_or_404(service_id)
        form = ServiceForm(obj=service)
        if form.validate_on_submit():
            service.name = form.name.data.strip()
            service.slug = form.slug.data.strip().lower()
            service.description = form.description.data.strip()
            service.unit_price = form.unit_price.data
            service.active = form.active.data
            image_path = save_uploaded_image(form.image.data)
            if image_path:
                service.image = image_path
            db.session.commit()
            flash("Service updated.", "success")
            return redirect(url_for("admin_services"))
        return render_template("admin/edit_service.html", form=form, service=service, title="Edit Service")

    @app.route("/admin/services/<int:service_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_service(service_id):
        service = Service.query.get_or_404(service_id)
        db.session.delete(service)
        db.session.commit()
        flash("Service deleted.", "info")
        return redirect(url_for("admin_services"))

    @app.route("/admin/orders", methods=["GET", "POST"])
    @admin_required
    def admin_orders():
        status_form = OrderStatusForm()
        if request.method == "POST" and status_form.validate_on_submit():
            order_id = request.form.get("order_id", type=int)
            order = CustomerOrder.query.get_or_404(order_id)
            order.order_status = status_form.order_status.data
            db.session.commit()
            flash("Order status updated.", "success")
            return redirect(url_for("admin_orders"))

        orders = CustomerOrder.query.order_by(CustomerOrder.created_at.desc()).all()
        return render_template(
            "admin/orders.html",
            orders=orders,
            status_form=status_form,
            title="Manage Orders",
        )

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html", title="Page Not Found"), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("errors/500.html", title="Server Error"), 500
