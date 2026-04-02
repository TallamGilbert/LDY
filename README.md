# LaundryHub Flask Website

A responsive Flask website for a laundry business that sells laundry equipment and offers laundry services with direct Paystack checkout.

## Stack

- Flask, Jinja2, Bootstrap 5
- SQLAlchemy + SQLite (MySQL-ready via `DATABASE_URL`)
- Flask-WTF CSRF forms
- Paystack server-side integration (`requests`)

## Project Structure

```text
/var/www/LDY
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── seed.py
├── app/
│   ├── __init__.py
│   ├── models.py
│   ├── routes.py
│   ├── payments.py
│   ├── forms.py
│   ├── templates/
│   └── static/
└── instance/
    └── laundry.db
```

## Setup Commands

1. Create virtual environment and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Configure environment:

```bash
cp .env.example .env
```

3. Initialize migration repo and database:

```bash
flask --app app.py db init
flask --app app.py db migrate -m "Initial schema"
flask --app app.py db upgrade
```

4. Seed sample data:

```bash
python seed.py
```

5. Run locally:

```bash
flask --app app.py run --debug
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

## Paystack Configuration

Set in `.env`:

- `PAYSTACK_SECRET_KEY=sk_test_...`
- `PAYSTACK_PUBLIC_KEY=pk_test_...`

Security notes:

- Secret key is only used server-side in `app/payments.py`
- Frontend does not initialize payments directly
- Orders are marked as paid only after Paystack verification succeeds

## Payment Flow (Product/Service)

1. Customer clicks `Buy Now` / `Pay Now`
2. Customer fills checkout form
3. Backend creates order record (`pending`)
4. Backend initializes Paystack transaction
5. Customer is redirected to Paystack checkout URL
6. Paystack callback hits `/paystack/callback?reference=...`
7. Backend verifies reference with Paystack verify API
8. On success -> order `payment_status=paid`
9. Show receipt-like success page

## Admin Access

- Login: `/admin/login`
- Credentials from `.env` (`ADMIN_USERNAME`, `ADMIN_PASSWORD`)
- Manage products/services/orders in admin pages

## Routes Included

Public:

- `/`
- `/shop`
- `/services`
- `/product/<slug>`
- `/service/<slug>`
- `/buy/product/<int:product_id>`
- `/buy/service/<int:service_id>`
- `/paystack/callback`
- `/payment/success`
- `/payment/failed`
- `/about`
- `/contact`

Admin:

- `/admin/login`
- `/admin/dashboard`
- `/admin/products`
- `/admin/services`
- `/admin/orders`

## Testing Successful and Failed Payments

Use Paystack test keys and test cards.

1. Start app locally.
2. Buy a product/service and continue to Paystack test checkout.
3. Complete payment with a Paystack test card to confirm success page and `paid` status.
4. Cancel payment or use a failing test card to confirm failed page and `failed` status.
5. Confirm status changes in `/admin/orders`.

## MySQL Migration Later

When moving to MySQL, only change `DATABASE_URL` in `.env`:

```env
DATABASE_URL=mysql+pymysql://user:password@host:3306/laundry_db
```

Then run:

```bash
flask --app app.py db upgrade
```
# LDY
