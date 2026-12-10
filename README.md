# YADA TECH X SMT   Printing Business ERP & Public Storefront

A production-grade, modular Django platform for a creative technology business. Phase 1 delivers the
ERP foundation (authentication, organisations, branches, users, roles and permissions); the
public e-commerce storefront lives at the site root and turns paid orders into ERP records.

The business is no longer print-only: it also builds software systems and sells laptops and
computer accessories. The platform therefore treats the public catalogue as one combined store  
printing, branding, packaging, custom software and tech hardware   while every line of it still
posts into the same ERP sales ledger.

## Stack

- Django 5.2 (Python 3.10+)
- SQLite for local development; PostgreSQL via `DB_ENGINE=postgres` + `DB_*`
- Custom user model (`accounts.User`) with role-based access control
- Decimal for all money, timezone-aware timestamps (`Africa/Accra`)
- Server-side permission enforcement (`RoleBackend`)

## Public storefront

The public storefront is served from `/`. The ERP dashboard is served from `/dashboard/`.

### Customer-facing areas

- **Home**   hero, announcement bar, marquee, categories, featured products, studio story,
  stats, final call to action.
- **Shop**   searchable, filterable, sortable catalogue. Supports category queries such as
  `/products/?category=1`. Covers printing, branding, packaging, custom software and laptops &
  computer accessories.
- **Product detail**   gallery/placeholders, price, description, quantity, add/buy now, accordions.
- **About**   studio story.
- **Contact**   contact form with quick subject suggestions (custom print, custom software,
  software / system build, laptop & computer enquiry, general question), contact cards, quick
  answers, newsletter aside.
- **Cart**   session-backed cart with quantity updates, totals and free-delivery progress.
- **Checkout**   contact + delivery details, summary, Paystack integration. Guest checkout
  stays available; signed-in customers can reuse saved details.
- **Payment**   Paystack redirect checkout or clearly labelled local demo payment.
- **Order tracking/receipt**   lookup by order reference and paid-order receipt with timeline,
  invoice details and ERP links.
- **Customer accounts**   customer registration and sign in; order history and receipts;
  payment and delivery status; saved name, phone and delivery details; profile and password
  management; optional marketing preference; and safe linking of past guest orders by
  matching account email plus order reference.

### Storefront data

- Products are managed through the existing `catalog.Product` record.
- The storefront uses product fields such as `slug`, `description`, `image`, `compare_at_price`,
  `badge`, `is_featured`, and `show_in_store`.
- A related `catalog.ProductImage` gallery is supported on product pages.
- Public content and commerce settings live in `storefront.StoreProfile`.
- Products can be `ITEM` (inventory), `FINISHED` (retail hardware such as laptops) or `SERVICE`
  (software development / custom builds).
- Quote-only services (`selling_price = 0`) render a friendly "Request a quote" flow instead of
  the shopping cart.
- Software/hardware categories and sample products are seeded by
  `storefront/migrations/0003_seed_software_hardware_products.py`; staff can add real products
  (with photos) anytime through the ERP catalog admin (`catalog.Product.image` plus the
  `catalog.ProductImage` gallery).

## Checkout and payments

Checkout creates a `storefront.OnlineOrder`   guest or linked to a customer account when
signed in   and clears the session cart. On successful payment, the order is marked paid and
posted into the ERP:

- partner/customer
- sales order
- invoice
- payment

Customer registration and account pages live under `/account/` (`/account/signup/`,
`/account/login/`, `/account/`, `/account/orders/`, `/account/profile/`,
`/account/password/`). Registered customers only see orders linked to their own account;
guest orders remain trackable by reference and can be linked only when both the account
email and order reference match. Existing staff authentication remains separate at
`/accounts/login/`.

If automatic stock allocation is unavailable (for example, before a warehouse exists), the paid
invoice is still issued and the online order keeps an `erp_note` explaining that stock needs manual
allocation.

Paystack redirect checkout:

1. Checkout submits the order.
2. The customer is redirected to Paystack.
3. Paystack returns the customer to `/payments/paystack/callback/`.
4. The server verifies the transaction and posts the paid order to the ERP.
5. A signed webhook at `/payments/paystack/webhook/` provides the same confirmation path.

### Demo mode

Local demo payments are enabled only when:

- `DJANGO_DEBUG=True`
- `STOREFRONT_DEMO_PAYMENTS=True`
- `PAYSTACK_SECRET_KEY` is empty

Demo mode is forced off in production.

## Customer notifications through SailUp

The storefront sends transactional and promotional messages through the
[SailUp](https://www.sailup.io/) REST API. The integration uses only the Python
standard library, so no extra messaging dependency is required.

Configured through:

```text
SAILUP_API_KEY=...
SAILUP_BASE_URL=https://api.sailup.io/v1
SAILUP_EMAIL_FROM=YADA TECH X SMT <hello@yadatechxmt.com>
SAILUP_SMS_FROM=YADA
```

Currently wired notifications:

- Contact form enquiry → transactional email to the studio and optional SMS reply.
- Newsletter subscription → promotional email to the new subscriber.
- Paid online order → transactional email and SMS receipt/confirmation.
- Failed or uncompleted payment → transactional email and SMS update.

Failures are logged and do not block the primary storefront action; the customer
can still complete checkout and the notification can be retried from the logs or
next event.

## ERP

Phase 1 features:

- accounts, organisation, branches, users, roles and permissions
- audit trail
- organisation/branch access control

See the sections below for setup and permissions.

## Setup

```powershell
cd E:\Project\imam_rashid_erp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python manage.py makemigrations
python manage.py migrate

python manage.py init_erp --owner-username admin --owner-password changeme --owner-email admin@example.com

python manage.py createsuperuser

python manage.py runserver
```

Open:

- Storefront: <http://127.0.0.1:8000/>
- ERP dashboard: <http://127.0.0.1:8000/dashboard/>

## PostgreSQL

```powershell
$env:DB_ENGINE="postgres"
$env:DB_NAME="imam_rashid_erp"
$env:DB_USER="postgres"
$env:DB_PASSWORD="secret"
$env:DB_HOST="127.0.0.1"
python manage.py migrate
```

## Paystack configuration

Copy `.env.example` to `.env` and set:

```text
PAYSTACK_SECRET_KEY=sk_test_...
PAYSTACK_PUBLIC_KEY=pk_test_...
PAYSTACK_BASE_URL=https://api.paystack.co
PAYSTACK_CALLBACK_URL=https://your-domain.com/payments/paystack/callback/
PAYSTACK_WEBHOOK_URL=https://your-domain.com/payments/paystack/webhook/
```

Recommended setup:

- Use a test secret key during development.
- Set the Paystack callback URL to the storefront callback.
- Register the webhook URL with `charge.success` events.
- Keep the secret key server-side only.

## Roles and permissions

Run `python manage.py init_erp` to seed the 15 system roles. Permissions are enforced server-side
through `RoleBackend`; a missing permission is denied regardless of the visible UI.

Branch access is explicit. Users see only branches assigned to them. Mark a branch as a user's
default branch for dashboard use.

## Tests

```powershell
python manage.py test
python manage.py test storefront
python manage.py check
python manage.py makemigrations --check
```

The storefront suite covers the catalogue, session cart, checkout, demo payment, Paystack callback,
webhook signature and handling, contact/newsletter, order tracking, receipts, and store profile rules.

## Deployment notes

- Set `DJANGO_DEBUG=False`.
- Set a strong `DJANGO_SECRET_KEY`.
- Set `DJANGO_ALLOWED_HOSTS` to your real host.
- Configure PostgreSQL for production.
- Set `PAYSTACK_SECRET_KEY`.
- Keep `STOREFRONT_DEMO_PAYMENTS=False` in production.
- Run `python manage.py collectstatic`.
- Use HTTPS behind a proxy/load balancer with `SECURE_PROXY_SSL_HEADER` configured.

## Phase roadmap

- Phase 1 (current): accounts, organisations, branches, users, roles and permissions; public
  storefront; online checkout and Paystack integration.
- Phase 2+: customers, suppliers, products, inventory and stock ledger, procurement, sales,
  production, machines and maintenance, employees and finance, delivery, reports and dashboards,
  API/AI layer.
