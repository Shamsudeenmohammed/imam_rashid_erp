"""
Base settings for the YADA TECH X SMT ERP.

All environments inherit from this module. DJANGO_SETTINGS_MODULE points at
``config.settings`` whose ``__init__`` layers environment-specific overrides
on top of these values.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv():
    """Load simple KEY=VALUE pairs from ``.env`` without an extra dependency.

    Real environment variables always win, so deployments can override the
    file. Lines starting with ``#`` and blank lines are ignored.
    """
    path = BASE_DIR / ".env"
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key, value)


_load_dotenv()


def env(key, default=None):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    value = env(key)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def env_int(key, default=0):
    try:
        return int(env(key, default))
    except (TypeError, ValueError):
        return default


def env_list(key, default=None):
    value = env(key)
    if not value:
        return default or []
    return [item.strip() for item in value.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core Django
# ---------------------------------------------------------------------------

SECRET_KEY = env("DJANGO_SECRET_KEY", "django-insecure-dev-only-change-me-in-production")

DEBUG = env_bool("DJANGO_DEBUG", True)

if env("DJANGO_ALLOWED_HOSTS"):
    ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
else:
    ALLOWED_HOSTS = ["*"] if DEBUG else []

INSTALLED_APPS = [
    "jazzmin",  # professional Django admin theme (must precede django.contrib.admin)
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Local apps
    "core.apps.CoreConfig",
    "accounts.apps.AccountsConfig",
    "organizations.apps.OrganizationsConfig",
    "audit.apps.AuditConfig",
    "partners.apps.PartnersConfig",
    "catalog.apps.CatalogConfig",
    "inventory.apps.InventoryConfig",
    "sales.apps.SalesConfig",
    "storefront.apps.StorefrontConfig",
    "purchasing.apps.PurchasingConfig",
    "production.apps.ProductionConfig",
    "machines.apps.MachinesConfig",
    "finance.apps.FinanceConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serve static files as early as possible; must follow SecurityMiddleware.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Local middleware (must run after AuthenticationMiddleware)
    "audit.middleware.AuditContextMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "config.context_processors.erp_context",
                "storefront.context_processors.storefront_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
# SQLite for local development. Set DB_ENGINE=postgres to use PostgreSQL.

if env("DB_ENGINE", "sqlite").lower() == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", "imam_rashid_erp"),
            "USER": env("DB_USER", "postgres"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "accounts.backends.EmailBackend",
    "accounts.backends.RoleBackend",
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "login"

# ---------------------------------------------------------------------------
# Internationalization / time zones
# ---------------------------------------------------------------------------

LANGUAGE_CODE = "en-gb"

TIME_ZONE = env("DJANGO_TIME_ZONE", "Africa/Accra")

USE_I18N = True

USE_TZ = True

# ---------------------------------------------------------------------------
# Static files / media
# ---------------------------------------------------------------------------


STATIC_URL = '/static/'

STATIC_ROOT = BASE_DIR / 'staticfiles'

STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# Jazzmin 3.x renders {% static "vendor/bootswatch" %} for a *directory*.
# Directories never appear in the manifest, so let WhiteNoise fall back to the
# plain path for them instead of raising. Genuinely missing files still fail.
WHITENOISE_MANIFEST_STRICT = False


MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# ---------------------------------------------------------------------------
# Money / decimal conventions
# ---------------------------------------------------------------------------
# Never use floats for money. All monetary fields use DecimalField.

MAX_DIGITS = 14
DECIMAL_PLACES = 2

# ---------------------------------------------------------------------------
# Online storefront / Paystack
# ---------------------------------------------------------------------------
# Create a Paystack account, then copy the API keys from
# Dashboard -> Settings -> API Keys & Webhooks into .env (or the environment).
# The secret key is server-side only; never expose it in templates.

PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", "")
PAYSTACK_PUBLIC_KEY = env("PAYSTACK_PUBLIC_KEY", "")
PAYSTACK_BASE_URL = env("PAYSTACK_BASE_URL", "https://api.paystack.co")

# When no Paystack key is configured and DEBUG is on, checkout offers a clearly
# labelled demo payment so the whole flow can be tested locally. It is always
# disabled in production (prod.py sets DEBUG=False and forces this off).
STOREFRONT_DEMO_PAYMENTS = env_bool("STOREFRONT_DEMO_PAYMENTS", True)

# ---------------------------------------------------------------------------
# Customer notifications / SailUp
# ---------------------------------------------------------------------------
# SailUp provides both transactional and promotional email plus SMS from one
# REST API.  The API key starts with ``sailup_`` and is server-side only.
SAILUP_API_KEY = env("SAILUP_API_KEY", "")
SAILUP_BASE_URL = env("SAILUP_BASE_URL", "https://api.sailup.io/v1")
SAILUP_EMAIL_FROM = env("SAILUP_EMAIL_FROM", "YADA TECH X SMT <hello@yadatechxmt.com>")
SAILUP_SMS_FROM = env("SAILUP_SMS_FROM", "YADA")

# ---------------------------------------------------------------------------
# Django admin theming / django-jazzmin
# ---------------------------------------------------------------------------
# Professional backend dashboard. `jazzmin` must precede `django.contrib.admin`
# in INSTALLED_APPS. See https://jazzmin.readthedocs.io/
JAZZMIN_SETTINGS = {
    # --- Branding ---
    'site_title': 'YADA TECH X SMT Admin',
    'site_header': 'YADA TECH X SMT Backend',
    'site_brand': 'YADA TECH X SMT',
    'site_logo': 'storefront/img/favicon.svg',
    'site_logo_classes': '',
    'site_icon': 'storefront/img/favicon.svg',
    'welcome_sign': 'Welcome to the YADA TECH X SMT backend',
    'copyright': 'YADA TECH X SMT - Business Management ERP',
    # --- Global search bar (multi-model) ---
    'search_model': [
        'accounts.User',
        'catalog.Product',
        'partners.Partner',
        'sales.Invoice',
        'sales.SalesOrder',
    ],
    'user_avatar': None,
    # --- Top menu ---
    'topmenu_links': [
        {'name': 'Backend home', 'url': 'admin:index', 'icon': 'fas fa-home'},
        {'name': 'ERP dashboard', 'url': 'accounts:dashboard', 'icon': 'fas fa-tachometer-alt'},
        {'name': 'Online store', 'url': '/', 'icon': 'fas fa-store', 'new_window': True},
        {'name': 'Catalog', 'url': 'admin:catalog_product_changelist', 'icon': 'fas fa-boxes'},
        {'name': 'Storefront profile', 'url': 'admin:storefront_storeprofile_changelist', 'icon': 'fas fa-palette'},
    ],
    # --- User menu (app type not allowed) ---
    'usermenu_links': [
        {'name': 'ERP dashboard', 'url': 'accounts:dashboard', 'icon': 'fas fa-tachometer-alt'},
        {'name': 'Online store', 'url': '/', 'icon': 'fas fa-store', 'new_window': True},
        {'name': 'Change password', 'url': 'admin:password_change', 'icon': 'fas fa-key'},
    ],
    # --- Side menu ---
    'show_sidebar': True,
    'navigation_expanded': False,  # collapsible category treeview
    'hide_apps': [],
    'hide_models': [],
    'order_with_respect_to': [
        'accounts', 'organizations', 'auth', 'admin', 'catalog', 'inventory',
        'sales', 'purchasing', 'production', 'machines', 'finance', 'partners',
        'storefront', 'audit',
    ],
    'custom_links': {
        'accounts': [
            {'name': 'ERP dashboard', 'url': 'accounts:dashboard', 'icon': 'fas fa-tachometer-alt'},
        ],
        'catalog': [
            {'name': 'Online storefront', 'url': '/', 'icon': 'fas fa-store', 'new_window': True},
        ],
    },
    'icons': {
        'accounts.user': 'fas fa-user-shield',
        'accounts.role': 'fas fa-id-badge',
        'accounts.branchaccess': 'fas fa-user-lock',
        'organizations.organization': 'fas fa-building',
        'organizations.branch': 'fas fa-code-branch',
        'auth.group': 'fas fa-users',
        'catalog.category': 'fas fa-tags',
        'catalog.product': 'fas fa-box',
        'catalog.productimage': 'fas fa-image',
        'inventory.warehouse': 'fas fa-warehouse',
        'inventory.stockmovement': 'fas fa-exchange-alt',
        'partners.partner': 'fas fa-users',
        'sales.quotation': 'fas fa-file-signature',
        'sales.salesorder': 'fas fa-file-alt',
        'sales.invoice': 'fas fa-file-invoice-dollar',
        'sales.payment': 'fas fa-hand-holding-usd',
        'purchasing.purchaseorder': 'fas fa-cart-plus',
        'purchasing.goodsreceipt': 'fas fa-truck-loading',
        'production.printjob': 'fas fa-print',
        'machines.machine': 'fas fa-cogs',
        'machines.maintenancerecord': 'fas fa-tools',
        'finance.expense': 'fas fa-wallet',
        'storefront.storeprofile': 'fas fa-store',
        'storefront.onlineorder': 'fas fa-shopping-cart',
        'storefront.contactmessage': 'fas fa-envelope',
        'storefront.newslettersubscriber': 'fas fa-paper-plane',
        'audit.auditlog': 'fas fa-clipboard-list',
    },
    'default_icon_parents': 'fas fa-chevron-circle-right',
    'default_icon_children': 'fas fa-circle',
    # --- Related-object modals ---
    'related_modal_active': True,
    # --- Custom CSS / JS ---
    'custom_css': 'css/admin-jazzmin.css',
    'custom_js': None,
    'use_google_fonts_cdn': True,
    'show_ui_builder': False,
    'show_theme_chooser': True,
    # --- Change view ---
    'changeform_format': 'horizontal_tabs',
    'changeform_format_overrides': {
        'accounts.user': 'vertical_tabs',
        'organizations.organization': 'vertical_tabs',
        'catalog.product': 'horizontal_tabs',
        'storefront.storeprofile': 'horizontal_tabs',
    },
    'language_chooser': False,
}

JAZZMIN_UI_TWEAKS = {
    'navbar_small_text': False,
    'footer_small_text': True,
    'body_small_text': False,
    'brand_small_text': False,
    'brand_colour': False,
    'accent': 'accent-primary',
    'navbar': 'navbar-white navbar-light',
    'no_navbar_border': False,
    'navbar_fixed': True,
    'layout_boxed': False,
    'footer_fixed': False,
    'sidebar_fixed': True,
    'sidebar': 'sidebar-dark-primary',
    'sidebar_nav_small_text': False,
    'sidebar_disable_expand': False,
    'sidebar_nav_child_indent': True,
    'sidebar_nav_compact_style': False,
    'sidebar_nav_legacy_style': False,
    'sidebar_nav_flat_style': False,
    'theme': 'flatly',
    'default_theme_mode': 'light',
    'button_classes': {
        'primary': 'btn-primary',
        'secondary': 'btn-secondary',
        'info': 'btn-info',
        'warning': 'btn-warning',
        'danger': 'btn-danger',
        'success': 'btn-success',
    },
}

