# LaundryHub Flask Website

A responsive Flask website for a laundry business that sells laundry equipment and offers laundry services, with Pesapal payment integration.

## Stack

- Flask, Jinja2, Bootstrap 5
- SQLAlchemy + SQLite (MySQL-ready via `DATABASE_URL`)
- Flask-WTF CSRF forms
- Pesapal v3 API (`requests`)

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

## Pesapal Configuration

Set in `.env`:

- `PESAPAL_CONSUMER_KEY=your-consumer-key`
- `PESAPAL_CONSUMER_SECRET=your-consumer-secret`
- `PESAPAL_ENV=sandbox` (use `live` for production)
- `PESAPAL_CURRENCY=KES` (or `UGX`, `TZS`, etc.)

Get your credentials from the Pesapal merchant portal:
- Sandbox: https://cybqa.pesapal.com/pesapalv3
- Live: https://merchant.pesapal.com

Security notes:

- Consumer key and secret are only used server-side in `app/payments.py`
- The OAuth token is cached in memory and refreshed automatically before expiry
- The IPN URL is registered with Pesapal once per app lifetime and cached in memory
- Orders are marked as paid only after Pesapal transaction status is verified

## Payment Flow

1. Customer clicks `Buy Now` / `Pay Now` on a product or service page
2. Customer fills in checkout form (name, email, phone, address, quantity)
3. Backend creates order record (`pending`)
4. Backend gets a Pesapal OAuth token, registers IPN URL, submits order to Pesapal
5. Customer is redirected to Pesapal's hosted payment page
6. Customer pays via M-Pesa, card, or other supported method
7. Pesapal redirects customer to `/pesapal/callback?OrderTrackingId=...`
8. Backend queries Pesapal transaction status API to verify payment
9. On success → order `payment_status=paid`, stock reduced
10. Pesapal also sends a background IPN notification to `/pesapal/ipn` as a safety net
11. Customer sees success or failed page

## Admin Access

- Login: `/admin/login`
- Credentials from `.env` (`ADMIN_USERNAME`, `ADMIN_PASSWORD`)
- Manage products, services, and orders in admin pages

## Routes

Public:

- `/`
- `/shop`
- `/services`
- `/product/<slug>`
- `/service/<slug>`
- `/checkout/product/<int:product_id>`
- `/checkout/service/<int:service_id>`
- `/pesapal/callback`
- `/pesapal/ipn`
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

## Testing Payments

Use Pesapal sandbox credentials and sandbox test cards.

1. Set `PESAPAL_ENV=sandbox` in `.env`
2. Start app locally
3. Buy a product or service and complete payment on the Pesapal sandbox page
4. Confirm success page and `paid` status in `/admin/orders`
5. Use a failing card or cancel to confirm the failed page and `failed` status

## MySQL Migration

When moving to MySQL, only change `DATABASE_URL` in `.env`:

```env
DATABASE_URL=mysql+pymysql://user:password@host:3306/laundry_db
```

Then run:

```bash
flask --app app.py db upgrade
```
