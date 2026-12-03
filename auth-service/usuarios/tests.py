import json
import os
import time
from io import StringIO
from unittest.mock import patch
import jwt
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError
from django.test import TestCase, override_settings
from .models import Usuario, MetricaSolicitud

CLAVE = 'Bosque!Azul2026'

class AutenticacionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = Usuario.objects.create_user('ana@ejemplo.test', CLAVE, nombre='Ana Torres', rol='administrador')
    def post(self, ruta, datos, **headers):
        return self.client.post(ruta, json.dumps(datos), content_type='application/json', **headers)
    def obtener_token(self):
        return self.post('/api/auth/login/', {'correo': 'ana@ejemplo.test', 'contrasena': CLAVE}).json()['token']
    def crear_token(self, **cambios):
        ahora = int(time.time())
        datos = {'sub': str(self.usuario.pk), 'rol': 'administrador', 'scope': 'catalogo:leer catalogo:escribir', 'version': 1, 'iat': ahora, 'exp': ahora + 3600, 'iss': settings.JWT_ISSUER, 'aud': settings.JWT_AUDIENCE}
        datos.update(cambios)
        return jwt.encode(datos, settings.JWT_SECRET, algorithm='HS256')
    def test_registro_hash_clave_y_no_admite_elevar_rol(self):
        r = self.post('/api/auth/registro/', {'nombre': 'Luis Rojas', 'correo': 'LUIS@EJEMPLO.TEST', 'contrasena': CLAVE, 'rol': 'administrador'})
        self.assertEqual(r.status_code, 201)
        usuario = Usuario.objects.get(correo='luis@ejemplo.test')
        self.assertEqual(usuario.rol, 'lector')
        self.assertTrue(usuario.check_password(CLAVE))
        self.assertNotEqual(usuario.password, CLAVE)
        self.assertNotIn('password', r.json()['usuario'])
    def test_registro_rechaza_clave_debil_y_correo_invalido(self):
        r = self.post('/api/auth/registro/', {'nombre': 'X', 'correo': 'sin-correo', 'contrasena': '123'})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json()['campos']), {'nombre', 'correo', 'contrasena'})
    def test_correo_duplicado_sin_diferenciar_mayusculas(self):
        r = self.post('/api/auth/registro/', {'nombre': 'Ana Segunda', 'correo': 'ANA@EJEMPLO.TEST', 'contrasena': CLAVE})
        self.assertEqual(r.status_code, 409)
    def test_login_emite_claims_y_perfil_real(self):
        token = self.obtener_token()
        contenido = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'], audience=settings.JWT_AUDIENCE, issuer=settings.JWT_ISSUER)
        self.assertEqual(contenido['sub'], str(self.usuario.pk))
        self.assertEqual(contenido['exp'] - contenido['iat'], settings.JWT_EXPIRATION_SECONDS)
        self.assertIn('catalogo:escribir', contenido['scope'])
        r = self.client.get('/api/auth/perfil/', HTTP_AUTHORIZATION='Bearer ' + token)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['usuario']['nombre'], 'Ana Torres')
    def test_login_incorrecto_no_emite_token(self):
        r = self.post('/api/auth/login/', {'correo': self.usuario.correo, 'contrasena': 'incorrecta'})
        self.assertEqual(r.status_code, 401)
        self.assertNotIn('token', r.json())
    def test_perfil_rechaza_token_ausente_alterado_vencido_o_audiencia_distinta(self):
        tokens = ['', self.crear_token(exp=int(time.time()) - 1), self.crear_token(aud='otro-servicio'), self.crear_token() + 'x']
        for token in tokens:
            with self.subTest(token=token[:10]):
                r = self.client.get('/api/auth/perfil/', HTTP_AUTHORIZATION='Bearer ' + token)
                self.assertEqual(r.status_code, 401)
    def test_cuenta_desactivada_no_puede_usar_perfil(self):
        token = self.obtener_token()
        self.usuario.is_active = False
        self.usuario.save(update_fields=['is_active'])
        self.assertEqual(self.client.get('/api/auth/perfil/', HTTP_AUTHORIZATION='Bearer ' + token).status_code, 401)
    @override_settings(AUTH_LOGIN_RATE=2)
    def test_limite_login_devuelve_429_y_retry_after(self):
        datos = {'correo': 'desconocida@ejemplo.test', 'contrasena': 'incorrecta'}
        self.assertEqual(self.post('/api/auth/login/', datos).status_code, 401)
        self.assertEqual(self.post('/api/auth/login/', datos).status_code, 401)
        r = self.post('/api/auth/login/', datos)
        self.assertEqual(r.status_code, 429)
        self.assertTrue(1 <= int(r['Retry-After']) <= 60)
    def test_cambio_clave_invalida_perfil_anterior(self):
        token = self.obtener_token()
        nueva = 'Sendero!Verde2027'
        r = self.post('/api/auth/cambiar-contrasena/', {'contrasena_actual': CLAVE, 'nueva_contrasena': nueva}, HTTP_AUTHORIZATION='Bearer ' + token)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get('/api/auth/perfil/', HTTP_AUTHORIZATION='Bearer ' + token).status_code, 401)
        self.assertEqual(self.post('/api/auth/login/', {'correo': self.usuario.correo, 'contrasena': nueva}).status_code, 200)
    def test_cambio_clave_exige_contrasena_actual(self):
        r = self.post('/api/auth/cambiar-contrasena/', {'contrasena_actual': 'incorrecta', 'nueva_contrasena': 'Sendero!Verde2027'}, HTTP_AUTHORIZATION='Bearer ' + self.obtener_token())
        self.assertEqual(r.status_code, 400)
    def test_json_invalido_no_produce_500(self):
        self.assertEqual(self.client.post('/api/auth/login/', '[1,2]', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post('/api/auth/login/', '}{', content_type='application/json').status_code, 400)
    def test_request_id_propagado_y_saneado(self):
        self.assertEqual(self.client.get('/live/', HTTP_X_REQUEST_ID='prueba-123')['X-Request-ID'], 'prueba-123')
        self.assertNotEqual(self.client.get('/live/', HTTP_X_REQUEST_ID='espacio no válido')['X-Request-ID'], 'espacio no válido')
    def test_liveness_no_consulta_bd(self):
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get('/live/').status_code, 200)
    def test_health_refleja_falla_bd(self):
        with patch('auth_service.views.comprobar_bd', return_value=False):
            self.assertEqual(self.client.get('/health/').status_code, 503)
            self.assertEqual(self.client.get('/ready/').status_code, 503)
    def test_falla_bd_es_503_sin_filtrar_detalles(self):
        with patch('auth_service.views.authenticate', side_effect=OperationalError('detalle privado')):
            r = self.post('/api/auth/login/', {'correo': self.usuario.correo, 'contrasena': CLAVE})
        self.assertEqual(r.status_code, 503)
        self.assertNotIn('detalle privado', r.content.decode())
    def test_metricas_persisten_solicitudes_api(self):
        self.obtener_token()
        self.assertTrue(MetricaSolicitud.objects.filter(estado=200, cantidad=1).exists())
        r = self.client.get('/metrics/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('estante_http_solicitudes_total', r.content.decode())
        self.assertNotIn(CLAVE, r.content.decode())
    def test_semilla_idempotente_no_cambia_clave(self):
        with patch.dict(os.environ, {'DEMO_ADMIN_PASSWORD': CLAVE, 'DEMO_ADMIN_EMAIL': 'demo@ejemplo.test', 'DEMO_ADMIN_NAME': 'Cuenta de prueba', 'DEMO_READER_PASSWORD': ''}):
            call_command('seed_demo', stdout=StringIO())
            primero = Usuario.objects.get(correo='demo@ejemplo.test').password
            call_command('seed_demo', stdout=StringIO())
            self.assertEqual(Usuario.objects.get(correo='demo@ejemplo.test').password, primero)
            self.assertEqual(Usuario.objects.filter(correo='demo@ejemplo.test').count(), 1)

    @override_settings(AUTH_REGISTER_RATE=1, TRUSTED_PROXY_HEADER='X-Real-IP')
    def test_limite_registro_respeta_ip_del_gateway_configurado(self):
        # Datos inválidos bastan para consumir una solicitud sin crear cuentas.
        datos = {'nombre': '', 'correo': 'invalido', 'contrasena': ''}
        self.assertEqual(self.post('/api/auth/registro/', datos, HTTP_X_REAL_IP='192.0.2.10').status_code, 400)
        self.assertEqual(self.post('/api/auth/registro/', datos, HTTP_X_REAL_IP='192.0.2.10').status_code, 429)
        self.assertEqual(self.post('/api/auth/registro/', datos, HTTP_X_REAL_IP='192.0.2.11').status_code, 400)

    def test_cambio_clave_revalida_bajo_bloqueo(self):
        token = self.obtener_token()
        with patch('usuarios.models.Usuario.check_password', side_effect=[True, False]):
            r = self.post('/api/auth/cambiar-contrasena/', {'contrasena_actual': CLAVE, 'nueva_contrasena': 'Sendero!Verde2027'}, HTTP_AUTHORIZATION='Bearer ' + token)
        self.assertEqual(r.status_code, 400)
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password(CLAVE))
        self.assertEqual(self.usuario.version_token, 1)

    def test_semilla_clave_invalida_no_deja_cuenta_incompleta(self):
        with patch.dict(os.environ, {'DEMO_ADMIN_PASSWORD': '123', 'DEMO_ADMIN_EMAIL': 'incompleta@ejemplo.test', 'DEMO_ADMIN_NAME': 'Cuenta de prueba', 'DEMO_READER_PASSWORD': ''}):
            with self.assertRaises(CommandError):
                call_command('seed_demo', stdout=StringIO())
        self.assertFalse(Usuario.objects.filter(correo='incompleta@ejemplo.test').exists())

    def test_semilla_lector_invalido_revierte_toda_la_carga(self):
        with patch.dict(os.environ, {'DEMO_ADMIN_PASSWORD': CLAVE, 'DEMO_ADMIN_EMAIL': 'nueva-admin@ejemplo.test', 'DEMO_ADMIN_NAME': 'Cuenta de prueba', 'DEMO_READER_PASSWORD': '123'}):
            with self.assertRaises(CommandError):
                call_command('seed_demo', stdout=StringIO())
        self.assertFalse(Usuario.objects.filter(correo='nueva-admin@ejemplo.test').exists())
        self.assertFalse(Usuario.objects.filter(correo='lector@estante.local').exists())
