import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get

def saved_key(name, size):
    if env(name):
        return env(name)
    f = BASE_DIR / f'{name.lower()}.txt'
    if not f.exists():
        f.write_text(secrets.token_urlsafe(size))
    return f.read_text().strip()

SECRET_KEY = saved_key('DJANGO_SECRET_KEY', 50)
CALL_API_KEY = saved_key('API_KEY', 16)
DEBUG = env('DJANGO_DEBUG') == '1'
ALLOWED_HOSTS = ["caller-crm.onrender.com", "localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [x for x in env('CSRF_TRUSTED_ORIGINS', '').split(',') if x]
INSTALLED_APPS = [f'django.contrib.{a}' for a in ('admin', 'auth', 'contenttypes', 'sessions', 'messages', 'staticfiles')]
INSTALLED_APPS.insert(0, 'customers')  # our templates come before admin's
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'caller_crm.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates', 'APP_DIRS': True, 'DIRS': [],
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
        'customers.views.roles']},
}]
WSGI_APPLICATION = 'caller_crm.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': env('SQLITE_PATH', BASE_DIR / 'db.sqlite3')}}
AUTH_PASSWORD_VALIDATORS = [{'NAME': f'django.contrib.auth.password_validation.{v}'} for v in ('MinimumLengthValidator', 'CommonPasswordValidator')]
TIME_ZONE = 'Asia/Kolkata'
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/'
EMAIL_HOST = env('EMAIL_HOST', '')
EMAIL_PORT = int(env('EMAIL_PORT', '587'))
EMAIL_HOST_USER = env('EMAIL_USER', '')
EMAIL_HOST_PASSWORD = env('EMAIL_PASSWORD', '')
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER or 'crm@localhost'
if not EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
LOGGING = {'version': 1, 'disable_existing_loggers': False,
    'handlers': {'file': {'class': 'logging.FileHandler', 'filename': BASE_DIR / 'errors.log', 'delay': True}},
    'root': {'handlers': ['file'], 'level': 'ERROR'}}

WHITENOISE_USE_FINDERS = True
LOGOUT_REDIRECT_URL = '/accounts/login/'
