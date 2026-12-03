import json
import logging
import os
import re
import socket
import time
import uuid
from .infra import registrar_metrica
logger = logging.getLogger('estante')
class TrazabilidadMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    def __call__(self, request):
        recibido = request.headers.get('X-Request-ID', '')
        request.solicitud_id = recibido if re.fullmatch(r'[A-Za-z0-9._:-]{1,80}', recibido) else uuid.uuid4().hex
        inicio = time.monotonic()
        respuesta = self.get_response(request)
        duracion = time.monotonic() - inicio
        respuesta['X-Request-ID'] = request.solicitud_id
        respuesta['X-Instance-ID'] = os.getenv('HOSTNAME') or socket.gethostname()
        respuesta['Cache-Control'] = 'no-store'
        registrar_metrica(request, respuesta, duracion)
        logger.info(json.dumps({'servicio': 'catalog_service', 'solicitud_id': request.solicitud_id, 'metodo': request.method, 'ruta': request.path, 'estado': respuesta.status_code, 'duracion_ms': round(duracion * 1000, 2)}, ensure_ascii=False))
        return respuesta



import jwt
from django.conf import settings
from django.db import DatabaseError
from .infra import respuesta_error, limitar

class JWTAuthMiddleware:
    """Valida el Bearer localmente; las escrituras verifican también el perfil actual."""
    def __init__(self, get_response):
        self.get_response = get_response
    def __call__(self, request):
        if not request.path.startswith('/api/catalogo/'):
            return self.get_response(request)
        cabecera = request.headers.get('Authorization', '')
        if not cabecera.startswith('Bearer ') or len(cabecera) > 8192:
            return self.no_autorizado('Inicia sesión para acceder al catálogo.')
        try:
            contenido = jwt.decode(cabecera[7:].strip(), settings.JWT_SECRET, algorithms=['HS256'], issuer=settings.JWT_ISSUER, audience=settings.JWT_AUDIENCE, options={'require': ['exp', 'iat', 'sub', 'rol', 'scope']})
            if contenido['rol'] not in ('administrador', 'lector') or not isinstance(contenido['scope'], str) or 'catalogo:leer' not in contenido['scope'].split():
                return respuesta_error('Tu cuenta no tiene permiso para consultar el catálogo.', 403, 'sin_permiso')
            request.identidad = contenido
            request.user_id = contenido['sub']
        except jwt.ExpiredSignatureError:
            return self.no_autorizado('Tu sesión venció. Inicia sesión nuevamente.')
        except (jwt.InvalidTokenError, TypeError, ValueError):
            return self.no_autorizado('La sesión no es válida. Inicia sesión nuevamente.')
        try:
            bloqueado = limitar('catalogo:' + contenido['sub'], settings.CATALOG_RATE)
        except DatabaseError:
            return respuesta_error('El catálogo no está disponible. Inténtalo nuevamente.', 503, 'servicio_no_disponible')
        if bloqueado is not None:
            return bloqueado
        return self.get_response(request)
    @staticmethod
    def no_autorizado(mensaje):
        respuesta = respuesta_error(mensaje, 401, 'no_autorizado')
        respuesta['WWW-Authenticate'] = 'Bearer realm="estante"'
        return respuesta
