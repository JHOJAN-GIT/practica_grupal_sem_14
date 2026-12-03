"""Evolución del cliente requests + Retry incluido en la guía, página 5."""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from django.conf import settings

class ServicioAutenticacionNoDisponible(Exception):
    """Falla temporal, timeout o respuesta no válida del servicio de autenticación."""

session = requests.Session()
retry = Retry(total=settings.AUTH_RETRIES, connect=settings.AUTH_RETRIES, read=settings.AUTH_RETRIES, status=settings.AUTH_RETRIES, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504], allowed_methods=frozenset(['GET']), raise_on_status=False, respect_retry_after_header=False)
session.mount('http://', HTTPAdapter(max_retries=retry))
session.mount('https://', HTTPAdapter(max_retries=retry))

def call_auth_service(endpoint, headers=None):
    if endpoint not in ('/api/auth/perfil/', '/ready/'):
        raise ValueError('Ruta interna no permitida.')
    url = settings.AUTH_SERVICE_URL + endpoint
    try:
        response = session.get(url, headers=headers or {}, timeout=(settings.AUTH_CONNECT_TIMEOUT, settings.AUTH_READ_TIMEOUT), allow_redirects=False)
    except requests.RequestException as exc:
        raise ServicioAutenticacionNoDisponible('No se pudo contactar al servicio de autenticación.') from exc
    if response.status_code >= 500 or 300 <= response.status_code < 400:
        raise ServicioAutenticacionNoDisponible('El servicio de autenticación no está disponible.')
    return response
