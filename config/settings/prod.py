"""
Production overrides applied on top of ``config.settings.base``.

Set ``DJANGO_SETTINGS_MODE=prod`` (and appropriate environment variables
such as ``DJANGO_SECRET_KEY``, ``DJANGO_ALLOWED_HOSTS``, ``DB_*``) before
deploying.
"""

from .base import env, env_bool, env_int, env_list  # noqa: F401
from .base import SECRET_KEY  # noqa: F401

OVERRIDES = {
    "DEBUG": False,
    "SECRET_KEY": env("DJANGO_SECRET_KEY", SECRET_KEY),
    "ALLOWED_HOSTS": env_list(
        "DJANGO_ALLOWED_HOSTS", ["imam-rashid.example.com"]
    ),
    "SECURE_SSL_REDIRECT": env_bool("DJANGO_SECURE_SSL_REDIRECT", True),
    "SESSION_COOKIE_SECURE": env_bool("DJANGO_SESSION_COOKIE_SECURE", True),
    "CSRF_COOKIE_SECURE": env_bool("DJANGO_CSRF_COOKIE_SECURE", True),
    "SECURE_HSTS_SECONDS": env_int("DJANGO_HSTS_SECONDS", 31536000),
    "SECURE_HSTS_INCLUDE_SUBDOMAINS": True,
    "SECURE_HSTS_PRELOAD": True,
    "X_FRAME_OPTIONS": "DENY",
    # Paystack callbacks are built from the request scheme; trust the proxy
    # header when the site is served behind a reverse proxy / load balancer.
    "SECURE_PROXY_SSL_HEADER": ("HTTP_X_FORWARDED_PROTO", "https"),
    # Demo payments must never be available in production.
    "STOREFRONT_DEMO_PAYMENTS": False,
}