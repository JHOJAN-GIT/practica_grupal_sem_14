"""Utilidades locales del servicio. No importan código del otro microservicio."""
import hashlib
import json
import time
from django.db import connection, transaction, IntegrityError
from django.db.models import F
from django.http import JsonResponse, HttpResponse
from django.core.exceptions import ValidationError
from catalogo.models import VentanaSolicitud, MetricaSolicitud

def respuesta_error(mensaje, estado=400, codigo='solicitud_invalida', campos=None):
    contenido = {'error': mensaje, 'mensaje': mensaje, 'codigo': codigo}
    if campos:
        contenido['campos'] = campos
    return JsonResponse(contenido, status=estado, json_dumps_params={'ensure_ascii': False})

def leer_json(request):
    if request.content_type != 'application/json':
        raise ValueError('Envía los datos con Content-Type: application/json.')
    try:
        datos = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        raise ValueError('El cuerpo debe contener un objeto JSON válido.')
    if not isinstance(datos, dict):
        raise ValueError('Se esperaba un objeto JSON.')
    return datos

def limitar(clave, maximo, segundos=60):
    # Cada ventana es una fila. El bloqueo funciona entre workers y réplicas en PostgreSQL.
    ahora = int(time.time())
    inicio = ahora // segundos * segundos
    digest = hashlib.sha256(clave.encode()).hexdigest()
    with transaction.atomic():
        fila, _ = VentanaSolicitud.objects.get_or_create(clave=digest, inicio=inicio)
        fila = VentanaSolicitud.objects.select_for_update().get(pk=fila.pk)
        fila.intentos += 1
        fila.save(update_fields=['intentos'])
        bloqueado = fila.intentos > maximo
    # Limita el crecimiento sin depender de un proceso periódico externo.
    VentanaSolicitud.objects.filter(inicio__lt=inicio - 3600).delete()
    if bloqueado:
        resp = respuesta_error('Has realizado demasiadas solicitudes. Espera antes de intentarlo nuevamente.', 429, 'limite_alcanzado')
        resp['Retry-After'] = str(segundos - ahora % segundos)
        return resp
    return None

def comprobar_bd():
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        # Comprueba además que las migraciones de este servicio ya están aplicadas.
        VentanaSolicitud.objects.values('id').first()
        return True
    except Exception:
        return False

def registrar_metrica(request, respuesta, duracion):
    if not request.path.startswith('/api/'):
        return
    ruta = getattr(getattr(request, 'resolver_match', None), 'route', 'ruta_desconocida')
    try:
        fila, _ = MetricaSolicitud.objects.get_or_create(metodo=request.method[:8], ruta=ruta[:160], estado=respuesta.status_code)
        MetricaSolicitud.objects.filter(pk=fila.pk).update(cantidad=F('cantidad') + 1, segundos=F('segundos') + duracion)
    except Exception:
        # La telemetría no convierte una respuesta válida en un error.
        pass

def metricas(request):
    if request.method != 'GET':
        return respuesta_error('Método no permitido.', 405, 'metodo_no_permitido')
    if not comprobar_bd():
        return respuesta_error('Las métricas no están disponibles.', 503, 'servicio_no_disponible')
    lineas = ['# HELP estante_http_solicitudes_total Solicitudes de la API acumuladas en la base de datos.', '# TYPE estante_http_solicitudes_total counter', '# HELP estante_http_duracion_segundos_total Duración acumulada de solicitudes de la API.', '# TYPE estante_http_duracion_segundos_total counter']
    for fila in MetricaSolicitud.objects.order_by('ruta', 'metodo', 'estado'):
        etiquetas = f'servicio="catalog_service",metodo="{fila.metodo}",ruta={json.dumps(fila.ruta)},estado="{fila.estado}"'
        lineas.append(f'estante_http_solicitudes_total{{{etiquetas}}} {fila.cantidad}')
        lineas.append(f'estante_http_duracion_segundos_total{{{etiquetas}}} {fila.segundos:.6f}')
    lineas.append('')
    return HttpResponse('\n'.join(lineas), content_type='text/plain; version=0.0.4; charset=utf-8')

