# local test settings only (sqlite), not delivered
from .settings import *  # noqa
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "test_local.sqlite3"}}
