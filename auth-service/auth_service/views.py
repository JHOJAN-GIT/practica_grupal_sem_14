"""Refactor del login JWT y /health/ proporcionados en la guía, páginas 5 y 6."""
import time
import ipaddress
from functools import wraps
import jwt
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import DatabaseError, IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from usuarios.models import Usuario
from .infra import respuesta_error, leer_json, limitar, comprobar_bd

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
                return respuesta_error('El servicio de autenticación no está disponible. Inténtalo nuevamente.', 503, 'servicio_no_disponible')
        return envuelta
    return decorar

def ip_cliente(request):
    recibido = request.headers.get(settings.TRUSTED_PROXY_HEADER, '') if settings.TRUSTED_PROXY_HEADER else ''
    try:
        return str(ipaddress.ip_address(recibido))
    except ValueError:
        return request.META.get('REMOTE_ADDR', 'local')

def serializar_usuario(usuario):
    return {'id': usuario.pk, 'nombre': usuario.nombre, 'correo': usuario.correo, 'rol': usuario.rol}

def no_autorizado(mensaje='Inicia sesión con credenciales válidas.'):
    r = respuesta_error(mensaje, 401, 'no_autorizado')
    r['WWW-Authenticate'] = 'Bearer realm="estante"'
    return r

def usuario_actual(request):
    cabecera = request.headers.get('Authorization', '')
    if not cabecera.startswith('Bearer ') or len(cabecera) > 8192:
        return None
    token = cabecera[7:].strip()
    try:
        contenido = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'], issuer=settings.JWT_ISSUER, audience=settings.JWT_AUDIENCE, options={'require': ['exp', 'iat', 'sub', 'rol', 'scope', 'version']})
        usuario = Usuario.objects.filter(pk=contenido['sub'], is_active=True).first()
        if not usuario or usuario.version_token != contenido['version']:
            return None
        return usuario
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None

@vista_api(['POST'])
def registro(request):
    bloqueado = limitar('registro:' + ip_cliente(request), settings.AUTH_REGISTER_RATE)
    if bloqueado is not None:
        return bloqueado
    datos = leer_json(request)
    campos = {}
    nombre = datos.get('nombre', '')
    correo = datos.get('correo', '')
    contrasena = datos.get('contrasena', '')
    if not isinstance(nombre, str) or not 2 <= len(nombre.strip()) <= 100:
        campos['nombre'] = 'Escribe un nombre de 2 a 100 caracteres.'
    if not isinstance(correo, str):
        campos['correo'] = 'Escribe un correo válido.'
        correo = ''
    correo = correo.strip().lower()
    try:
        validate_email(correo)
        if len(correo) > 254:
            raise ValidationError('Correo demasiado largo.')
    except ValidationError:
        campos['correo'] = 'Escribe un correo válido.'
    usuario = Usuario(nombre=nombre.strip() if isinstance(nombre, str) else '', correo=correo)
    if not isinstance(contrasena, str) or len(contrasena) > 128:
        campos['contrasena'] = 'La contraseña debe contener entre 10 y 128 caracteres.'
    else:
        try:
            validate_password(contrasena, usuario)
        except ValidationError as exc:
            campos['contrasena'] = ' '.join(exc.messages)
    if campos:
        return respuesta_error('Revisa los campos del formulario.', campos=campos)
    try:
        with transaction.atomic():
            usuario.set_password(contrasena)
            usuario.save()
    except IntegrityError:
        return respuesta_error('Ya existe una cuenta con este correo.', 409, 'correo_duplicado', {'correo': 'Este correo ya está registrado.'})
    return JsonResponse({'usuario': serializar_usuario(usuario), 'mensaje': 'Cuenta creada. Ya puedes iniciar sesión.'}, status=201)

@vista_api(['POST'])
def login(request):
    datos = leer_json(request)
    correo = datos.get('correo', '')
    contrasena = datos.get('contrasena', '')
    if not isinstance(correo, str) or not isinstance(contrasena, str) or len(correo) > 254 or len(contrasena) > 128:
        return no_autorizado('El correo o la contraseña no son correctos.')
    correo = correo.strip().lower()
    bloqueado = limitar('login:' + correo, settings.AUTH_LOGIN_RATE)
    if bloqueado is not None:
        return bloqueado
    # Limita también intentos distribuidos sobre diferentes cuentas desde una IP.
    bloqueado = limitar('login-ip:' + ip_cliente(request), settings.AUTH_LOGIN_RATE * 10)
    if bloqueado is not None:
        return bloqueado
    usuario = authenticate(request, correo=correo, password=contrasena)
    if usuario is None:
        return no_autorizado('El correo o la contraseña no son correctos.')
    ahora = int(time.time())
    permisos = 'catalogo:leer catalogo:escribir' if usuario.rol == 'administrador' else 'catalogo:leer'
    contenido = {'sub': str(usuario.pk), 'user_id': usuario.pk, 'rol': usuario.rol, 'scope': permisos, 'version': usuario.version_token, 'iat': ahora, 'exp': ahora + settings.JWT_EXPIRATION_SECONDS, 'iss': settings.JWT_ISSUER, 'aud': settings.JWT_AUDIENCE}
    token = jwt.encode(contenido, settings.JWT_SECRET, algorithm='HS256')
    return JsonResponse({'token': token, 'tipo': 'Bearer', 'expira_en': settings.JWT_EXPIRATION_SECONDS, 'usuario': serializar_usuario(usuario)})

@vista_api(['GET'])
def perfil(request):
    usuario = usuario_actual(request)
    if not usuario:
        return no_autorizado('La sesión venció o ya no es válida. Inicia sesión nuevamente.')
    return JsonResponse({'usuario': serializar_usuario(usuario)})

@vista_api(['POST'])
def cambiar_contrasena(request):
    usuario = usuario_actual(request)
    if not usuario:
        return no_autorizado()
    bloqueado = limitar('contrasena:' + str(usuario.pk), 5)
    if bloqueado is not None:
        return bloqueado
    datos = leer_json(request)
    actual = datos.get('contrasena_actual', '')
    nueva = datos.get('nueva_contrasena', '')
    if not isinstance(actual, str) or len(actual) > 128 or not usuario.check_password(actual):
        return respuesta_error('La contraseña actual no es correcta.', 400, 'contrasena_incorrecta', {'contrasena_actual': 'Comprueba tu contraseña actual.'})
    if not isinstance(nueva, str) or len(nueva) > 128:
        return respuesta_error('La nueva contraseña debe contener entre 10 y 128 caracteres.')
    try:
        validate_password(nueva, usuario)
    except ValidationError as exc:
        return respuesta_error('Revisa la nueva contraseña.', campos={'nueva_contrasena': ' '.join(exc.messages)})
    with transaction.atomic():
        usuario = Usuario.objects.select_for_update().filter(pk=usuario.pk).first()
        if usuario is None or not usuario.is_active:
            return no_autorizado()
        # Revalidar después del bloqueo evita aceptar una clave reemplazada concurrentemente.
        if not usuario.check_password(actual):
            return respuesta_error('La contraseña cambió en otra solicitud. Inicia sesión nuevamente.', 400, 'contrasena_incorrecta')
        usuario.set_password(nueva)
        usuario.version_token += 1
        usuario.save(update_fields=['password', 'version_token'])
    return JsonResponse({'mensaje': 'Contraseña actualizada. Inicia sesión nuevamente.'})

@vista_api(['GET'])
def health(request):
    disponible = comprobar_bd()
    return JsonResponse({'servicio': 'autenticacion', 'estado': 'disponible' if disponible else 'no_disponible', 'comprobaciones': {'base_de_datos': 'disponible' if disponible else 'no_disponible'}, 'solicitud_id': request.solicitud_id}, status=200 if disponible else 503)

@vista_api(['GET'])
def live(request):
    return JsonResponse({'servicio': 'autenticacion', 'estado': 'disponible'})
