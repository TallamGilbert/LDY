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
    ProductCheckoutForm,
    ProductForm,
    ServiceCheckoutForm,
    ServiceForm,
)
from .models import CustomerOrder, Product, Service
from .payments import (
    get_or_register_pesapal_ipn,
    get_pesapal_transaction_status,
    submit_pesapal_order,
)


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Please log in as admin.", "warning")
            return redirect(url_for("admin_login"))
        return view_func(*args, **kwargs)

    return wrapper


def generate_reference(prefix="LDY"):
    token = uuid.uuid4().hex[:10].upper()
    return f"{prefix}-{token}"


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

    @app.route("/payment/success")
    def payment_success():
        reference = request.args.get("reference")
        order = CustomerOrder.query.filter_by(payment_reference=reference).first() if reference else None

        # If still initiated, query Pesapal for the latest status before rendering
        if order and order.payment_status == "initiated" and order.pesapal_tracking_id:
            try:
                # Re-fetch with row lock to prevent race with IPN/callback
                order = CustomerOrder.query.with_for_update().filter_by(
                    payment_reference=reference
                ).first()
                if order and order.payment_status == "initiated":
                    status_data = get_pesapal_transaction_status(order.pesapal_tracking_id)
                    if status_data.get("status_code") == 1:
                        paid_amount = Decimal(str(status_data.get("amount", 0)))
                        if paid_amount < order.total_amount:
                            current_app.logger.error(
                                "payment_success: amount mismatch for ref=%s: expected %s, paid %s",
                                reference, order.total_amount, paid_amount,
                            )
                        else:
                            order.mark_paid()
                            if order.order_type == "product":
                                product = Product.query.with_for_update().get(order.item_id)
                                if product:
                                    product.stock_quantity = max(product.stock_quantity - order.quantity, 0)
                            db.session.commit()
                            current_app.logger.info(
                                "payment_success: order %s confirmed paid on success page load", reference
                            )
            except Exception as exc:  # noqa: BLE001
                current_app.logger.warning(
                    "payment_success: status re-check failed for ref=%s: %s", reference, exc
                )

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

    # ------------------------------------------------------------------
    # Pesapal checkout routes
    # ------------------------------------------------------------------

    def _split_name(full_name):
        parts = full_name.strip().split(" ", 1)
        return parts[0], parts[1] if len(parts) > 1 else ""

    @app.route("/checkout/product/<int:product_id>", methods=["GET", "POST"])
    def checkout_product(product_id):
        product = Product.query.filter_by(id=product_id, active=True).first_or_404()
        form = ProductCheckoutForm()
        if form.validate_on_submit():
            quantity = max(form.quantity.data or 1, 1)
            total_amount = Decimal(product.price) * quantity

            if product.stock_quantity < quantity:
                flash("Requested quantity is not available in stock.", "danger")
                return redirect(url_for("shop"))

            reference = generate_reference("PPL")
            order = CustomerOrder(
                order_type="product",
                item_id=product.id,
                item_name=product.name,
                customer_name=form.customer_name.data.strip(),
                email=form.email.data.strip(),
                phone=form.phone.data.strip(),
                address_or_pickup_location=form.address.data.strip(),
                quantity=quantity,
                unit_price=product.price,
                total_amount=total_amount,
                payment_reference=reference,
                payment_status="pending",
                payment_gateway="pesapal",
                order_status="new",
            )
            db.session.add(order)
            db.session.commit()

            ipn_url = url_for("pesapal_ipn", _external=True)
            callback_url = url_for("pesapal_callback", _external=True)
            first_name, last_name = _split_name(order.customer_name)

            try:
                notification_id = get_or_register_pesapal_ipn(ipn_url)
                result = submit_pesapal_order(
                    merchant_reference=reference,
                    amount=total_amount,
                    description=f"{product.name} x{quantity}",
                    callback_url=callback_url,
                    notification_id=notification_id,
                    billing={
                        "email_address": order.email,
                        "phone_number": order.phone,
                        "first_name": first_name,
                        "last_name": last_name,
                        "country_code": current_app.config.get("PESAPAL_COUNTRY_CODE", "KE"),
                    },
                )
                if result.get("error") or not result.get("redirect_url"):
                    err = result.get("error")
                    err_msg = err.get("message") if isinstance(err, dict) else str(err) if err else None
                    raise ValueError(err_msg or "Failed to create Pesapal order.")

                order.pesapal_tracking_id = result.get("order_tracking_id")
                order.payment_status = "initiated"
                db.session.commit()
                current_app.logger.info(
                    "Checkout product: order %s initiated, redirecting to Pesapal", reference
                )
                return redirect(result["redirect_url"])
            except Exception as exc:  # noqa: BLE001
                current_app.logger.error(
                    "Checkout product: payment init failed for ref=%s: %s", reference, exc
                )
                order.payment_status = "failed"
                db.session.commit()
                flash("Payment initialization failed. Please try again or contact support.", "danger")
                return redirect(url_for("payment_failed", reference=reference))

        return render_template(
            "checkout_product.html",
            form=form,
            product=product,
            title=f"Buy {product.name}",
            meta_description=product.short_description,
        )

    @app.route("/checkout/service/<int:service_id>", methods=["GET", "POST"])
    def checkout_service(service_id):
        service = Service.query.filter_by(id=service_id, active=True).first_or_404()
        form = ServiceCheckoutForm()
        if form.validate_on_submit():
            quantity = max(form.quantity.data or 1, 1)
            total_amount = Decimal(service.unit_price) * quantity

            reference = generate_reference("PPL")
            order = CustomerOrder(
                order_type="service",
                item_id=service.id,
                item_name=service.name,
                customer_name=form.customer_name.data.strip(),
                email=form.email.data.strip(),
                phone=form.phone.data.strip(),
                address_or_pickup_location=form.pickup_location.data.strip(),
                quantity=quantity,
                unit_price=service.unit_price,
                total_amount=total_amount,
                payment_reference=reference,
                payment_status="pending",
                payment_gateway="pesapal",
                order_status="new",
            )
            db.session.add(order)
            db.session.commit()

            ipn_url = url_for("pesapal_ipn", _external=True)
            callback_url = url_for("pesapal_callback", _external=True)
            first_name, last_name = _split_name(order.customer_name)

            try:
                notification_id = get_or_register_pesapal_ipn(ipn_url)
                result = submit_pesapal_order(
                    merchant_reference=reference,
                    amount=total_amount,
                    description=f"{service.name} x{quantity}",
                    callback_url=callback_url,
                    notification_id=notification_id,
                    billing={
                        "email_address": order.email,
                        "phone_number": order.phone,
                        "first_name": first_name,
                        "last_name": last_name,
                        "country_code": current_app.config.get("PESAPAL_COUNTRY_CODE", "KE"),
                    },
                )
                if result.get("error") or not result.get("redirect_url"):
                    err = result.get("error")
                    err_msg = err.get("message") if isinstance(err, dict) else str(err) if err else None
                    raise ValueError(err_msg or "Failed to create Pesapal order.")

                order.pesapal_tracking_id = result.get("order_tracking_id")
                order.payment_status = "initiated"
                db.session.commit()
                current_app.logger.info(
                    "Checkout service: order %s initiated, redirecting to Pesapal", reference
                )
                return redirect(result["redirect_url"])
            except Exception as exc:  # noqa: BLE001
                current_app.logger.error(
                    "Checkout service: payment init failed for ref=%s: %s", reference, exc
                )
                order.payment_status = "failed"
                db.session.commit()
                flash("Payment initialization failed. Please try again or contact support.", "danger")
                return redirect(url_for("payment_failed", reference=reference))

        return render_template(
            "checkout_service.html",
            form=form,
            service=service,
            title=f"Pay for {service.name}",
            meta_description=service.description[:155],
        )

    @app.route("/pesapal/callback")
    def pesapal_callback():
        """Pesapal redirects the customer here after payment."""
        tracking_id = request.args.get("OrderTrackingId")
        merchant_reference = request.args.get("OrderMerchantReference")

        current_app.logger.info(
            "Callback: received ref=%s tracking_id=%s", merchant_reference, tracking_id
        )

        order = CustomerOrder.query.with_for_update().filter_by(
            payment_reference=merchant_reference
        ).first()
        if not order or not tracking_id:
            current_app.logger.warning(
                "Callback: order not found for ref=%s tracking_id=%s", merchant_reference, tracking_id
            )
            flash("Payment reference not found.", "danger")
            return redirect(url_for("payment_failed"))

        try:
            status_data = get_pesapal_transaction_status(tracking_id)
            # status_code: 1=Completed, 2=Failed, 3=Reversed, 0=Pending/Invalid
            status_code = status_data.get("status_code")
            if status_code == 1:
                if order.payment_status != "paid":
                    paid_amount = Decimal(str(status_data.get("amount", 0)))
                    if paid_amount < order.total_amount:
                        current_app.logger.error(
                            "Callback: amount mismatch for ref=%s: expected %s, paid %s",
                            merchant_reference, order.total_amount, paid_amount,
                        )
                        db.session.commit()
                        return redirect(url_for("payment_failed", reference=merchant_reference))
                    order.mark_paid()
                    if order.order_type == "product":
                        product = Product.query.with_for_update().get(order.item_id)
                        if product:
                            product.stock_quantity = max(product.stock_quantity - order.quantity, 0)
                db.session.commit()
                current_app.logger.info("Callback: order %s marked paid", merchant_reference)
                return redirect(url_for("payment_success", reference=merchant_reference))
            elif status_code == 2:
                # Explicitly failed — mark and redirect to failure page
                current_app.logger.warning(
                    "Callback: order %s payment failed (status_code=2)", merchant_reference
                )
                order.payment_status = "failed"
                db.session.commit()
                return redirect(url_for("payment_failed", reference=merchant_reference))
            elif status_code == 0:
                # Invalid/cancelled — user did not complete payment
                current_app.logger.warning(
                    "Callback: order %s cancelled or invalid (status_code=0)", merchant_reference
                )
                order.payment_status = "failed"
                db.session.commit()
                return redirect(url_for("payment_failed", reference=merchant_reference))
            else:
                # Reversed (3) — leave as "initiated" so IPN can update later
                current_app.logger.info(
                    "Callback: order %s reversed (status_code=%s), IPN will update",
                    merchant_reference,
                    status_code,
                )
                db.session.commit()
                return redirect(url_for("payment_failed", reference=merchant_reference))
        except Exception as exc:  # noqa: BLE001
            current_app.logger.error(
                "Callback: error processing ref=%s: %s", merchant_reference, exc
            )
            db.session.commit()
            return redirect(url_for("payment_failed", reference=merchant_reference))

    @app.route("/pesapal/ipn")
    def pesapal_ipn():
        """Pesapal IPN — receives GET notification when payment status changes."""
        from flask import jsonify

        tracking_id = request.args.get("OrderTrackingId")
        merchant_reference = request.args.get("OrderMerchantReference")
        notification_type = request.args.get("OrderNotificationType")

        current_app.logger.info(
            "IPN: received ref=%s tracking_id=%s type=%s",
            merchant_reference,
            tracking_id,
            notification_type,
        )

        order = CustomerOrder.query.with_for_update().filter_by(
            payment_reference=merchant_reference
        ).first()
        if not order or not order.pesapal_tracking_id:
            current_app.logger.warning(
                "IPN: order not found or missing tracking_id for ref=%s incoming_tracking_id=%s",
                merchant_reference, tracking_id,
            )
        else:
            try:
                # Always use the stored tracking ID — never trust the incoming param
                status_data = get_pesapal_transaction_status(order.pesapal_tracking_id)
                if status_data.get("status_code") == 1 and order.payment_status != "paid":
                    paid_amount = Decimal(str(status_data.get("amount", 0)))
                    if paid_amount < order.total_amount:
                        current_app.logger.error(
                            "IPN: amount mismatch for ref=%s: expected %s, paid %s",
                            merchant_reference, order.total_amount, paid_amount,
                        )
                    else:
                        order.mark_paid()
                        if order.order_type == "product":
                            product = Product.query.with_for_update().get(order.item_id)
                            if product:
                                product.stock_quantity = max(product.stock_quantity - order.quantity, 0)
                        db.session.commit()
                        current_app.logger.info("IPN: order %s marked paid via IPN", merchant_reference)
                else:
                    current_app.logger.info(
                        "IPN: order %s status_code=%s payment_status=%s — no update needed",
                        merchant_reference,
                        status_data.get("status_code"),
                        order.payment_status,
                    )
            except Exception as exc:  # noqa: BLE001
                current_app.logger.error(
                    "IPN: error processing ref=%s: %s", merchant_reference, exc
                )

        return jsonify(
            {
                "orderNotificationType": notification_type,
                "orderTrackingId": tracking_id,
                "orderMerchantReference": merchant_reference,
                "status": "200",
            }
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
