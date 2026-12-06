import os

from .base import *  # noqa: F401,F403
from .base import BASE_DIR  # noqa: F401

mode = os.environ.get("DJANGO_SETTINGS_MODE", "dev").lower()
if mode == "prod":
    from .prod import OVERRIDES  # noqa

    globals().update(OVERRIDES)