"""Ma'no bo'yicha qidiruv loyihasining sozlamalari (bitta fayl)."""
from pathlib import Path

from decouple import Csv, config

BASE_DIR = Path(__file__).resolve().parent.parent

# SECRET_KEY'ning standart qiymati yo'q: u faqat .env dan olinadi.
SECRET_KEY = config("SECRET_KEY", default="")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is not set. Create a .env file (see .env.example and README)."
    )

DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="*", cast=Csv())
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="", cast=Csv())

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "documents",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {
            "timeout": 20,  # web va worker bitta faylga yozadi
            # WAL emas: WAL baza yonida -wal/-shm yordamchi fayllarini ochadi; oddiy rejim bitta fayl bilan
            # ishlaydi va bu yuklama uchun yetarli (oldin Docker'da -wal fayli konteynerda qolib, ma'lumot yo'qolgan)
            "init_command": "PRAGMA journal_mode=DELETE;",
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# 100 MB gacha yuklash (PDF kitoblar).
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# ---- Qidiruv sozlamalari (env orqali o'zgartirish mumkin) ----
SEARCH_MODEL_DIR = Path(config("SEARCH_MODEL_DIR", default=str(BASE_DIR / "models")))
SEARCH_MODEL_REPO = config("SEARCH_MODEL_REPO", default="Xenova/multilingual-e5-small")
SEARCH_CHUNK_WORDS = config("SEARCH_CHUNK_WORDS", default=120, cast=int)
SEARCH_TOP_K = config("SEARCH_TOP_K", default=10, cast=int)
SEARCH_CANDIDATES = config("SEARCH_CANDIDATES", default=200, cast=int)  # so'z mosligi shu nomzodlar uchun hisoblanadi
SEARCH_SNIPPET_CHARS = config("SEARCH_SNIPPET_CHARS", default=350, cast=int)
# Og'irliklar va kalibrlash scripts/eval_queries.py natijalari bo'yicha tanlangan (README'ga qarang)
SEARCH_W_DENSE = config("SEARCH_W_DENSE", default=0.7, cast=float)
SEARCH_W_LEX = config("SEARCH_W_LEX", default=0.3, cast=float)
SEARCH_CALIB_LO = config("SEARCH_CALIB_LO", default=0.80, cast=float)
SEARCH_CALIB_HI = config("SEARCH_CALIB_HI", default=0.88, cast=float)
