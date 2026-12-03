import json
import time
from io import StringIO
from unittest.mock import patch, Mock
import jwt
import requests
from django.conf import settings
from django.core.management import call_command
from django.db import OperationalError
from django.test import TestCase, SimpleTestCase, override_settings
from .models import Producto, CargaInicial
from catalog_service.utils.client import session, call_auth_service, ServicioAutenticacionNoDisponible

class CatalogoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.producto = Producto.objects.create(nombre='Cuaderno de prueba', codigo='PRU-001', categoria='Papelería', precio='25.50', existencias=4, stock_minimo=5)
    def token(self, rol='administrador', **cambios):
        ahora = int(time.time())
        datos = {'sub': '1', 'user_id': 1, 'rol': rol, 'scope': 'catalogo:leer catalogo:escribir' if rol == 'administrador' else 'catalogo:leer', 'version': 1, 'iat': ahora, 'exp': ahora + 3600, 'iss': settings.JWT_ISSUER, 'aud': settings.JWT_AUDIENCE}
        datos.update(cambios)
        return jwt.encode(datos, settings.JWT_SECRET, algorithm='HS256')
    def headers(self, rol='administrador'):
        return {'HTTP_AUTHORIZATION': 'Bearer ' + self.token(rol), 'HTTP_X_REQUEST_ID': 'integracion-123'}
    def respuesta_perfil(self, rol='administrador', estado=200):
        return Mock(status_code=estado, headers={}, json=lambda: {'usuario': {'id': 1, 'rol': rol, 'nombre': 'Ana', 'correo': 'ana@ejemplo.test'}})
    def datos(self, **cambios):
        datos = {'nombre': 'Producto nuevo', 'codigo': 'PRU-002', 'categoria': 'Organización', 'precio': '19.90', 'existencias': 12, 'stock_minimo': 3, 'estado': 'activo', 'color': 'salvia', 'icono': 'organizador', 'descripcion': 'Descripción de prueba.'}
        datos.update(cambios)
        return datos
    def post(self, datos, rol='administrador'):
        return self.client.post('/api/catalogo/productos/', json.dumps(datos), content_type='application/json', **self.headers(rol))
    def test_token_obligatorio_valido_y_con_audiencia(self):
        self.assertEqual(self.client.get('/api/catalogo/productos/').status_code, 401)
        for token in [self.token(exp=int(time.time()) - 1), self.token(aud='otro'), self.token() + 'x']:
            with self.subTest(token=token[:8]):
                self.assertEqual(self.client.get('/api/catalogo/productos/', HTTP_AUTHORIZATION='Bearer ' + token).status_code, 401)
        self.assertEqual(self.client.get('/api/catalogo/productos/', **self.headers('lector')).status_code, 200)
    def test_lector_consulta_pero_no_escribe(self):
        with patch('catalog_service.views.call_auth_service') as llamada:
            self.assertEqual(self.post(self.datos(), 'lector').status_code, 403)
            llamada.assert_not_called()
    def test_crear_editar_y_eliminar(self):
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil()) as llamada:
            r = self.post(self.datos())
            self.assertEqual(r.status_code, 201)
            producto_id = r.json()['id']
            self.assertEqual(r.json()['precio'], '19.90')
            self.assertEqual(llamada.call_args.args[1]['X-Request-ID'], 'integracion-123')
            self.assertTrue(llamada.call_args.args[1]['Authorization'].startswith('Bearer '))
            r = self.client.patch(f'/api/catalogo/productos/{producto_id}/', json.dumps({'existencias': 7, 'precio': '21.00'}), content_type='application/json', **self.headers())
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()['existencias'], 7)
            self.assertEqual(r.json()['nombre'], 'Producto nuevo')
            self.assertEqual(self.client.delete(f'/api/catalogo/productos/{producto_id}/', **self.headers()).status_code, 200)
            self.assertEqual(self.client.get(f'/api/catalogo/productos/{producto_id}/', **self.headers()).status_code, 404)
    def test_codigo_duplicado_normalizado(self):
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil()):
            self.assertEqual(self.post(self.datos(codigo='pru-001')).status_code, 409)
    def test_validacion_rechaza_precio_negativo_nan_y_exceso_decimales(self):
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil()):
            for precio in ['-1.00', 'NaN', '12.345', True, '100000000.00']:
                with self.subTest(precio=precio):
                    r = self.post(self.datos(precio=precio))
                    self.assertEqual(r.status_code, 400)
                    self.assertIn('precio', r.json()['campos'])
    def test_validacion_rechaza_stock_no_entero_y_categoria_invalida(self):
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil()):
            r = self.post(self.datos(existencias=1.5, categoria='otra', nombre=''))
            self.assertEqual(r.status_code, 400)
            self.assertTrue({'existencias', 'categoria', 'nombre'} <= set(r.json()['campos']))
    def test_revalida_rol_actual_antes_de_modificar(self):
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil('lector')):
            self.assertEqual(self.post(self.datos()).status_code, 403)
        self.assertEqual(Producto.objects.count(), 1)
    def test_sesion_revocada_en_auth_devuelve_401(self):
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil(estado=401)):
            self.assertEqual(self.post(self.datos()).status_code, 401)
    def test_falla_auth_bloquea_escritura_y_permite_lectura_local(self):
        with patch('catalog_service.views.call_auth_service', side_effect=ServicioAutenticacionNoDisponible()):
            self.assertEqual(self.post(self.datos()).status_code, 503)
            self.assertEqual(self.client.get('/api/catalogo/productos/', **self.headers()).status_code, 200)
        self.assertEqual(Producto.objects.count(), 1)
    def test_filtros_paginacion_y_orden(self):
        Producto.objects.create(nombre='Botella', codigo='ACC-001', categoria='Accesorios', precio='59.90', existencias=0, stock_minimo=2)
        r = self.client.get('/api/catalogo/productos/?buscar=Cuaderno&categoria=Papelería', **self.headers())
        self.assertEqual(r.json()['total'], 1)
        r = self.client.get('/api/catalogo/productos/?estado=stock_bajo&por_pagina=1&pagina=2&orden=precio_desc', **self.headers())
        self.assertEqual(r.json()['total'], 2)
        self.assertEqual(r.json()['paginas'], 2)
        self.assertEqual(r.json()['resultados'][0]['nombre'], 'Cuaderno de prueba')
        self.assertEqual(self.client.get('/api/catalogo/productos/?pagina=0', **self.headers()).status_code, 400)
        self.assertEqual(self.client.get('/api/catalogo/productos/?por_pagina=101', **self.headers()).status_code, 400)
        self.assertEqual(self.client.get('/api/catalogo/productos/?orden=desconocido', **self.headers()).status_code, 400)
    def test_resumen_calcula_valor_real(self):
        r = self.client.get('/api/catalogo/resumen/', **self.headers())
        self.assertEqual(r.json()['total_productos'], 1)
        self.assertEqual(r.json()['stock_bajo'], 1)
        self.assertEqual(r.json()['valor_inventario'], '102.00')
        self.assertEqual(len(r.json()['categorias']), 4)
    @override_settings(CATALOG_RATE=1)
    def test_catalogo_limita_solicitudes_con_429(self):
        self.assertEqual(self.client.get('/api/catalogo/productos/', **self.headers()).status_code, 200)
        r = self.client.get('/api/catalogo/productos/', **self.headers())
        self.assertEqual(r.status_code, 429)
        self.assertTrue(1 <= int(r['Retry-After']) <= 60)
    def test_health_depende_auth_y_readiness_solo_bd(self):
        with patch('catalog_service.views.call_auth_service', side_effect=ServicioAutenticacionNoDisponible()):
            self.assertEqual(self.client.get('/health/').status_code, 503)
            self.assertEqual(self.client.get('/ready/').status_code, 200)
        with patch('catalog_service.views.comprobar_bd', return_value=False):
            self.assertEqual(self.client.get('/ready/').status_code, 503)
    def test_live_no_consulta_base_de_datos(self):
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get('/live/').status_code, 200)
    def test_middleware_traduce_error_bd_a_503(self):
        with patch('catalog_service.middleware.limitar', side_effect=OperationalError('dato sensible')):
            r = self.client.get('/api/catalogo/productos/', **self.headers())
        self.assertEqual(r.status_code, 503)
        self.assertNotIn('dato sensible', r.content.decode())
    def test_trazabilidad_y_metricas_no_exponen_jwt(self):
        token = self.token()
        with self.assertLogs('estante', level='INFO') as logs:
            r = self.client.get('/api/catalogo/productos/', HTTP_AUTHORIZATION='Bearer ' + token, HTTP_X_REQUEST_ID='solicitud-777')
        self.assertEqual(r['X-Request-ID'], 'solicitud-777')
        self.assertNotIn(token, '\n'.join(logs.output))
        r = self.client.get('/metrics/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('estante_http_solicitudes_total', r.content.decode())
    def test_semilla_idempotente(self):
        call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Producto.objects.count(), 13)
        call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Producto.objects.count(), 13)

    def test_editar_producto_eliminado_concurrentemente_devuelve_404(self):
        bloqueo = Mock()
        bloqueo.get.side_effect = Producto.DoesNotExist()
        with patch('catalog_service.views.call_auth_service', return_value=self.respuesta_perfil()), patch('catalog_service.views.Producto.objects.select_for_update', return_value=bloqueo):
            r = self.client.patch(f'/api/catalogo/productos/{self.producto.pk}/', json.dumps({'existencias': 2}), content_type='application/json', **self.headers())
        self.assertEqual(r.status_code, 404)

    def test_semilla_no_revive_borrados_ni_sobrescribe_ediciones(self):
        call_command('seed_demo', stdout=StringIO())
        Producto.objects.filter(codigo='PAP-001').delete()
        Producto.objects.filter(codigo='PAP-002').update(nombre='Nombre editado', precio='99.00')
        call_command('seed_demo', stdout=StringIO())
        self.assertFalse(Producto.objects.filter(codigo='PAP-001').exists())
        editado = Producto.objects.get(codigo='PAP-002')
        self.assertEqual(editado.nombre, 'Nombre editado')
        self.assertEqual(str(editado.precio), '99.00')
        self.assertEqual(CargaInicial.objects.filter(clave='productos_demo_v1').count(), 1)

    def test_fallo_semilla_revierte_marcador_y_productos(self):
        with patch('catalogo.management.commands.seed_demo.Producto.objects.get_or_create', side_effect=RuntimeError('fallo controlado')):
            with self.assertRaises(RuntimeError):
                call_command('seed_demo', stdout=StringIO())
        self.assertFalse(CargaInicial.objects.filter(clave='productos_demo_v1').exists())
        self.assertEqual(Producto.objects.count(), 1)
        call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Producto.objects.count(), 13)

class ClienteInternoTests(SimpleTestCase):
    def test_reintentos_solo_get_sin_429(self):
        politica = session.get_adapter('http://').max_retries
        self.assertEqual(politica.total, settings.AUTH_RETRIES)
        self.assertEqual(politica.allowed_methods, frozenset(['GET']))
        self.assertEqual(set(politica.status_forcelist), {500, 502, 503, 504})
        self.assertFalse(politica.respect_retry_after_header)
    def test_timeout_y_headers_explicitos(self):
        with patch.object(session, 'get', return_value=Mock(status_code=200)) as llamada:
            call_auth_service('/ready/', {'X-Request-ID': 'abc'})
            self.assertEqual(llamada.call_args.kwargs['timeout'], (settings.AUTH_CONNECT_TIMEOUT, settings.AUTH_READ_TIMEOUT))
            self.assertEqual(llamada.call_args.kwargs['headers']['X-Request-ID'], 'abc')
            self.assertFalse(llamada.call_args.kwargs['allow_redirects'])
    def test_timeout_conecta_a_falla_controlada(self):
        with patch.object(session, 'get', side_effect=requests.Timeout()):
            with self.assertRaises(ServicioAutenticacionNoDisponible):
                call_auth_service('/ready/')
    def test_no_permite_endpoint_arbitrario(self):
        with self.assertRaises(ValueError):
            call_auth_service('https://otro-servidor/secretos')
