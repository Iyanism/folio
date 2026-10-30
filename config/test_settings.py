from .settings import *

DATABASES = {
    "default": {
        **DATABASES["default"],
        "TEST": {"NAME": BASE_DIR / "test_db.sqlite3"},
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
