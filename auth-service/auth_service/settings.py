"""Configuración aislada; cada servicio conoce únicamente su propia base de datos."""
import os
from pathlib import Path
from urllib.parse import urlparse, unquote
from django.core.exceptions import ImproperlyConfigured
BASE_DIR = Path(__file__).resolve().parent.parent
def secreto(nombre, minimo=32):
    valor = os.getenv(nombre, '')
    if len(valor) < minimo:
        raise ImproperlyConfigured(f'{nombre} debe contener al menos {minimo} caracteres. Genera la configuración antes de iniciar.')
    return valor
SECRET_KEY = secreto('DJANGO_SECRET_KEY', 50)
JWT_SECRET = secreto('JWT_SECRET')
DEBUG = os.getenv('DJANGO_DEBUG', 'false').lower() == 'true'
ALLOWED_HOSTS = [x.strip() for x in os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,auth-service,catalog-service,estante.local').split(',') if x.strip()]
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'usuarios']
MIDDLEWARE = ['auth_service.middleware.TrazabilidadMiddleware', 'django.middleware.security.SecurityMiddleware', 'django.middleware.common.CommonMiddleware']
ROOT_URLCONF = 'auth_service.urls'
WSGI_APPLICATION = 'auth_service.wsgi.application'
DATABASE_URL = os.getenv('DATABASE_URL', '')
parsed = urlparse(DATABASE_URL)
if parsed.scheme in ('postgres', 'postgresql'):
    DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': unquote(parsed.path.lstrip('/')), 'USER': unquote(parsed.username or ''), 'PASSWORD': unquote(parsed.password or ''), 'HOST': parsed.hostname, 'PORT': parsed.port or 5432, 'CONN_MAX_AGE': 60, 'CONN_HEALTH_CHECKS': True, 'OPTIONS': {'connect_timeout': 3}}}
elif parsed.scheme == 'sqlite':
    # Solo para pruebas locales sin Docker; despliegues proporcionan PostgreSQL.
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': unquote(parsed.path) if parsed.path != '/:memory:' else ':memory:', 'OPTIONS': {'timeout': 20}}}
else:
    raise ImproperlyConfigured('DATABASE_URL debe apuntar a PostgreSQL. SQLite solo se habilita explícitamente para pruebas locales.')
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LANGUAGE_CODE = 'es-pe'
TIME_ZONE = 'America/Lima'
USE_I18N = True
USE_TZ = True
APPEND_SLASH = False
DATA_UPLOAD_MAX_MEMORY_SIZE = 65536
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
JWT_ISSUER = os.getenv('JWT_ISSUER', 'estante-auth')
JWT_AUDIENCE = os.getenv('JWT_AUDIENCE', 'estante-catalogo')
JWT_EXPIRATION_SECONDS = int(os.getenv('JWT_EXPIRATION_SECONDS', '3600'))
AUTH_SERVICE_URL = os.getenv('AUTH_SERVICE_URL', 'http://auth-service:8000').rstrip('/')
AUTH_CONNECT_TIMEOUT = float(os.getenv('AUTH_CONNECT_TIMEOUT', '1'))
AUTH_READ_TIMEOUT = float(os.getenv('AUTH_READ_TIMEOUT', '2'))
AUTH_RETRIES = int(os.getenv('AUTH_RETRIES', '3'))
AUTH_LOGIN_RATE = int(os.getenv('AUTH_LOGIN_RATE', '10'))
AUTH_REGISTER_RATE = int(os.getenv('AUTH_REGISTER_RATE', '6'))
CATALOG_RATE = int(os.getenv('CATALOG_RATE', '120'))
LOGGING = {'version': 1, 'disable_existing_loggers': False, 'handlers': {'console': {'class': 'logging.StreamHandler'}}, 'loggers': {'estante': {'handlers': ['console'], 'level': 'INFO', 'propagate': False}, 'django.request': {'handlers': ['console'], 'level': 'ERROR', 'propagate': False}}}


AUTH_USER_MODEL = 'usuarios.Usuario'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator', 'OPTIONS': {'user_attributes': ('correo', 'nombre')}},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Activar solo detrás del gateway que sobrescribe esta cabecera.
TRUSTED_PROXY_HEADER = os.getenv('TRUSTED_PROXY_HEADER', '')
if TRUSTED_PROXY_HEADER not in ('', 'X-Real-IP'):
    raise ImproperlyConfigured('TRUSTED_PROXY_HEADER solo admite X-Real-IP o un valor vacío.')
