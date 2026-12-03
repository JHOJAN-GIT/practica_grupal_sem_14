import re
from decimal import Decimal, InvalidOperation
from functools import wraps
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Q, F, Count, Sum, DecimalField, ExpressionWrapper
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from catalogo.models import Producto
from .infra import respuesta_error, leer_json, comprobar_bd
from .utils.client import call_auth_service, ServicioAutenticacionNoDisponible

def vista_api(metodos):
    def decorar(funcion):
        @csrf_exempt
        @wraps(funcion)
        def envuelta(request, *args, **kwargs):
            if request.method not in metodos:
                r = respuesta_error('Método no permitido.', 405, 'metodo_no_permitido')
                r['Allow'] = ', '.join(metodos)
                return r
            try:
                return funcion(request, *args, **kwargs)
            except ValueError as exc:
                return respuesta_error(str(exc))
            except DatabaseError:
                return respuesta_error('El catálogo no está disponible. Inténtalo nuevamente.', 503, 'servicio_no_disponible')
        return envuelta
    return decorar

def serializar(producto):
    return {'id': producto.pk, 'nombre': producto.nombre, 'codigo': producto.codigo, 'descripcion': producto.descripcion, 'categoria': producto.categoria, 'precio': f'{producto.precio:.2f}', 'existencias': producto.existencias, 'stock_minimo': producto.stock_minimo, 'estado': producto.estado, 'color': producto.color, 'icono': producto.icono, 'imagen_url': producto.imagen_url, 'creado_en': producto.creado_en.isoformat(), 'actualizado_en': producto.actualizado_en.isoformat()}

def autorizar_escritura(request):
    identidad = request.identidad
    if identidad.get('rol') != 'administrador' or 'catalogo:escribir' not in identidad.get('scope', '').split():
        return respuesta_error('Solo una cuenta administradora puede modificar el catálogo.', 403, 'sin_permiso')
    try:
        r = call_auth_service('/api/auth/perfil/', {'Authorization': request.headers['Authorization'], 'X-Request-ID': request.solicitud_id})
        if r.status_code == 401:
            return respuesta_error('Tu sesión ya no está vigente. Inicia sesión nuevamente.', 401, 'no_autorizado')
        if r.status_code == 429:
            respuesta = respuesta_error('La autenticación está recibiendo demasiadas solicitudes.', 429, 'limite_alcanzado')
            respuesta['Retry-After'] = r.headers.get('Retry-After', '60')
            return respuesta
        if r.status_code != 200:
            raise ServicioAutenticacionNoDisponible()
        usuario = r.json().get('usuario', {})
        if str(usuario.get('id')) != identidad['sub']:
            return respuesta_error('No se pudo validar la identidad de la sesión.', 401, 'no_autorizado')
        if usuario.get('rol') != 'administrador':
            return respuesta_error('Tu cuenta ya no tiene permisos de administración.', 403, 'sin_permiso')
    except (ServicioAutenticacionNoDisponible, ValueError, AttributeError):
        return respuesta_error('No se puede verificar tu cuenta en este momento. El catálogo sigue disponible para consulta.', 503, 'autenticacion_no_disponible')
    return None

def validar_producto(datos, parcial=False):
    campos = {}
    limpio = {}
    permitidos = {'nombre', 'codigo', 'descripcion', 'categoria', 'precio', 'existencias', 'stock_minimo', 'estado', 'color', 'icono', 'imagen_url'}
    extras = set(datos) - permitidos
    if extras:
        campos['formulario'] = 'Campos no admitidos: ' + ', '.join(sorted(extras))
    requeridos = {'nombre', 'codigo', 'categoria', 'precio', 'existencias'}
    if not parcial:
        for campo in requeridos - set(datos):
            campos[campo] = 'Este campo es obligatorio.'
    for campo, maximo in [('nombre', 120), ('codigo', 32), ('descripcion', 1200)]:
        if campo not in datos:
            continue
        valor = datos[campo]
        if not isinstance(valor, str) or len(valor.strip()) > maximo or (campo != 'descripcion' and not valor.strip()):
            campos[campo] = f'Escribe un texto válido de hasta {maximo} caracteres.'
        else:
            limpio[campo] = valor.strip()
            if campo == 'codigo':
                limpio[campo] = valor.strip().upper()
                if not re.fullmatch(r'[A-Z0-9_-]{2,32}', limpio[campo]):
                    campos[campo] = 'Usa de 2 a 32 letras, números, guiones o guiones bajos.'
    for campo, opciones in [('categoria', Producto.CATEGORIAS), ('estado', ['activo', 'inactivo']), ('color', Producto.COLORES), ('icono', Producto.ICONOS)]:
        if campo in datos:
            if not isinstance(datos[campo], str) or datos[campo] not in opciones:
                campos[campo] = 'Selecciona una opción válida.'
            else:
                limpio[campo] = datos[campo]
    if 'precio' in datos:
        try:
            if isinstance(datos['precio'], bool):
                raise InvalidOperation()
            precio = Decimal(str(datos['precio']))
            if not precio.is_finite() or precio < 0 or precio > Decimal('99999999.99') or precio.as_tuple().exponent < -2:
                raise InvalidOperation()
            limpio['precio'] = precio.quantize(Decimal('0.01'))
        except (InvalidOperation, ValueError, TypeError):
            campos['precio'] = 'Ingresa un precio entre 0 y 99999999.99 con hasta dos decimales.'
    if 'imagen_url' in datos:
        valor = datos['imagen_url']
        if valor is None or valor == '':
            limpio['imagen_url'] = ''
        elif not isinstance(valor, str) or len(valor) > 500 or not valor.startswith(('http://', 'https://')):
            campos['imagen_url'] = 'Ingresa una URL válida (http o https) de hasta 500 caracteres.'
        else:
            limpio['imagen_url'] = valor.strip()
    for campo in ('existencias', 'stock_minimo'):
        if campo in datos:
            valor = datos[campo]
            if isinstance(valor, bool) or not isinstance(valor, int) or not 0 <= valor <= 1000000:
                campos[campo] = 'Ingresa un número entero entre 0 y 1000000.'
            else:
                limpio[campo] = valor
    if parcial and not datos:
        campos['formulario'] = 'Envía al menos un campo para actualizar.'
    return limpio, campos

@vista_api(['GET', 'POST'])
def productos(request):
    if request.method == 'POST':
        error = autorizar_escritura(request)
        if error is not None:
            return error
        datos, campos = validar_producto(leer_json(request))
        if campos:
            return respuesta_error('Revisa los datos del producto.', campos=campos)
        try:
            with transaction.atomic():
                producto = Producto.objects.create(**datos)
        except IntegrityError:
            return respuesta_error('Ya existe un producto con este código.', 409, 'codigo_duplicado', {'codigo': 'Utiliza un código diferente.'})
        return JsonResponse(serializar(producto), status=201)
    consulta = Producto.objects.all()
    buscar = request.GET.get('buscar', '').strip()[:120]
    if buscar:
        consulta = consulta.filter(Q(nombre__icontains=buscar) | Q(codigo__icontains=buscar) | Q(descripcion__icontains=buscar))
    categoria = request.GET.get('categoria', '')
    if categoria:
        if categoria not in Producto.CATEGORIAS:
            return respuesta_error('La categoría no es válida.')
        consulta = consulta.filter(categoria=categoria)
    estado = request.GET.get('estado', '')
    if estado in ('activo', 'inactivo'):
        consulta = consulta.filter(estado=estado)
    elif estado == 'stock_bajo':
        consulta = consulta.filter(existencias__lte=F('stock_minimo'))
    elif estado:
        return respuesta_error('El estado seleccionado no es válido.')
    ordenes = {'nombre': ('nombre', 'id'), 'precio_asc': ('precio', 'id'), 'precio_desc': ('-precio', 'id'), 'recientes': ('-creado_en', '-id')}
    orden = request.GET.get('orden', 'nombre')
    if orden not in ordenes:
        return respuesta_error('El orden seleccionado no es válido.')
    consulta = consulta.order_by(*ordenes[orden])
    try:
        pagina = int(request.GET.get('pagina', '1'))
        por_pagina = int(request.GET.get('por_pagina', '12'))
        if pagina < 1 or not 1 <= por_pagina <= 100:
            raise ValueError()
    except ValueError:
        return respuesta_error('La página debe ser positiva y el tamaño de página debe estar entre 1 y 100.')
    total = consulta.count()
    paginas = max(1, (total + por_pagina - 1) // por_pagina)
    resultados = consulta[(pagina - 1) * por_pagina:pagina * por_pagina]
    return JsonResponse({'resultados': [serializar(p) for p in resultados], 'total': total, 'pagina': pagina, 'por_pagina': por_pagina, 'paginas': paginas})

@vista_api(['GET', 'PATCH', 'PUT', 'DELETE'])
def detalle(request, producto_id):
    if request.method != 'GET':
        error = autorizar_escritura(request)
        if error is not None:
            return error
    producto = Producto.objects.filter(pk=producto_id).first()
    if not producto:
        return respuesta_error('No encontramos este producto.', 404, 'producto_no_encontrado')
    if request.method == 'GET':
        return JsonResponse(serializar(producto))
    if request.method == 'DELETE':
        producto.delete()
        return JsonResponse({'mensaje': 'Producto eliminado.'})
    datos, campos = validar_producto(leer_json(request), parcial=request.method == 'PATCH')
    if campos:
        return respuesta_error('Revisa los datos del producto.', campos=campos)
    try:
        with transaction.atomic():
            producto = Producto.objects.select_for_update().get(pk=producto_id)
            for campo, valor in datos.items():
                setattr(producto, campo, valor)
            producto.save()
    except Producto.DoesNotExist:
        return respuesta_error('El producto fue eliminado por otra solicitud. Actualiza el catálogo.', 404, 'producto_no_encontrado')
    except IntegrityError:
        return respuesta_error('Ya existe un producto con este código.', 409, 'codigo_duplicado', {'codigo': 'Utiliza un código diferente.'})
    return JsonResponse(serializar(producto))

@vista_api(['GET'])
def resumen(request):
    consulta = Producto.objects.all()
    valor = consulta.aggregate(total=Sum(ExpressionWrapper(F('precio') * F('existencias'), output_field=DecimalField(max_digits=20, decimal_places=2))))['total'] or Decimal('0')
    agrupados = {p['categoria']: p['cantidad'] for p in consulta.values('categoria').annotate(cantidad=Count('id'))}
    return JsonResponse({'total_productos': consulta.count(), 'productos_activos': consulta.filter(estado='activo').count(), 'stock_bajo': consulta.filter(existencias__lte=F('stock_minimo')).count(), 'valor_inventario': f'{valor:.2f}', 'categorias': [{'nombre': nombre, 'cantidad': agrupados.get(nombre, 0)} for nombre in Producto.CATEGORIAS]})

@vista_api(['GET'])
def categorias(request):
    return JsonResponse({'categorias': Producto.CATEGORIAS})

@vista_api(['GET'])
def health(request):
    db_ok = comprobar_bd()
    auth_ok = False
    try:
        respuesta = call_auth_service('/ready/', {'X-Request-ID': request.solicitud_id})
        auth_ok = respuesta.status_code == 200 and respuesta.json().get('estado') == 'disponible'
    except (ServicioAutenticacionNoDisponible, ValueError, AttributeError):
        pass
    ok = db_ok and auth_ok
    return JsonResponse({'servicio': 'catalogo', 'estado': 'disponible' if ok else 'no_disponible', 'comprobaciones': {'base_de_datos': 'disponible' if db_ok else 'no_disponible', 'autenticacion': 'disponible' if auth_ok else 'no_disponible'}, 'solicitud_id': request.solicitud_id}, status=200 if ok else 503)

@vista_api(['GET'])
def ready(request):
    ok = comprobar_bd()
    return JsonResponse({'servicio': 'catalogo', 'estado': 'disponible' if ok else 'no_disponible', 'comprobaciones': {'base_de_datos': 'disponible' if ok else 'no_disponible'}, 'solicitud_id': request.solicitud_id}, status=200 if ok else 503)

@vista_api(['GET'])
def live(request):
    return JsonResponse({'servicio': 'catalogo', 'estado': 'disponible'})
