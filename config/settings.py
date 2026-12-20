import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# فالحاسوب: القيم الافتراضية (XAMPP). فالسيرفر (PythonAnywhere): كيتعطاو بالمتغيرات BIOSCHOOL_* فملف WSGI
SECRET_KEY = os.environ.get("BIOSCHOOL_SECRET_KEY",
                            "change-me-dev-only")
DEBUG = os.environ.get("BIOSCHOOL_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]          # جهاز البصمة كيعيط للحاسوب بالـ IP ديالو
# الدومين ديال السيرفر (https://xxx.pythonanywhere.com) باش يخدم تسجيل الدخول (CSRF)
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("BIOSCHOOL_ORIGINES", "").split(",") if o]
if not DEBUG:                  # فالسيرفر: الكوكيز غير على https
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ecole",                                     # التطبيق ديالنا
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "ecole.langue.LangueMiddleware",             # العربية ولا Français
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# فالسيرفر (Railway): WhiteNoise كيعرض الملفات static (إلا كانت المكتبة مثبتة)
try:
    import whitenoise  # noqa: F401
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
except ImportError:
    pass

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],          # الدوسي ديال الصفحات
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "ecole.contexte.compteurs",          # الأرقام ديال القائمة (المبررات، الإشعارات)
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# قاعدة البيانات ديال XAMPP (MySQL / MariaDB)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ.get("BIOSCHOOL_DB_NAME", "bioschool"),
        "USER": os.environ.get("BIOSCHOOL_DB_USER", "root"),
        "PASSWORD": os.environ.get("BIOSCHOOL_DB_PASSWORD", ""),     # XAMPP: root بلا كلمة مرور
        "HOST": os.environ.get("BIOSCHOOL_DB_HOST", "127.0.0.1"),
        "PORT": "3306",
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# اللغة: العربية هي الأولى، و Français ممكنة
LANGUAGE_CODE = "ar"
LANGUAGES = [("ar", "العربية"), ("fr", "Français")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Africa/Casablanca"
USE_I18N = True
USE_TZ = False

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"        # فالسيرفر: python manage.py collectstatic

# الملفات اللي كيصيفطو أولياء الأمور (المبررات). ما كيتعرضوش للعموم: كيتقراو غير من /justificatifs/<id>/fichier/
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "media/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "tableau_de_bord"
LOGOUT_REDIRECT_URL = "login"

# قواعد الباب
MARGE_ENTREE = 5          # دقائق من بعد بداية الحصة: من بعدها التلميذ متأخر
MARGE_PROF = 15           # دقائق من بعد بداية الحصة: إلا ما جاش الأستاذ، إشعار للإدارة ولأولياء الأمور
DELAI_JUSTIF_PROF = 24           # ساعات: الأستاذ اللي غاب بلا ما يحل الباب خاصو يبرر فـ 24 ساعة
DELAI_JUSTIFICATION = 3          # الغياب كيتبرر فـ 3 أيام الأولى (دليل الحياة المدرسية، ص 98)
ABSENCES_MAX = 3          # من بعد 3 ساعات غياب (حصص فايتين)، الباب ما كيتحلش حتى تسمح الإدارة

# الساروت ديال جهاز البصمة (نفس CLE_APPAREIL اللي فـ secrets.h ديال ESP32):
# المتغير BIOSCHOOL_CLE_APPAREIL، ولا الملف cle_appareil.txt حدا manage.py
_FICHIER_APPAREIL = BASE_DIR / "cle_appareil.txt"
CLE_APPAREIL = os.environ.get("BIOSCHOOL_CLE_APPAREIL") or (
    _FICHIER_APPAREIL.read_text(encoding="utf-8").strip() if _FICHIER_APPAREIL.exists() else "change-me")

# المساعد ديال أولياء الأمور (Claude). الساروت: المتغير ANTHROPIC_API_KEY، ولا الملف cle_claude.txt حدا manage.py
_FICHIER_CLE = BASE_DIR / "cle_claude.txt"
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY") or (
    _FICHIER_CLE.read_text(encoding="utf-8").strip() if _FICHIER_CLE.exists() else "")
ASSISTANT_QUESTIONS_PAR_JOUR = 50     # الحد ديال الأسئلة لكل ولي أمر فالنهار
