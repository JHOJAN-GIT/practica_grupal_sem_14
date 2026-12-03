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
        logger.info(json.dumps({'servicio': 'auth_service', 'solicitud_id': request.solicitud_id, 'metodo': request.method, 'ruta': request.path, 'estado': respuesta.status_code, 'duracion_ms': round(duracion * 1000, 2)}, ensure_ascii=False))
        return respuesta

