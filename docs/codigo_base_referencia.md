# Código base de la guía y refactorización

Fuente: **Universidad Nacional del Centro del Perú. Guía práctica grupal semana 14, Desarrollo de Aplicaciones Web (IS093A), 3 de diciembre de 2026, páginas 3 a 6.**

Los siguientes fragmentos se transcriben del PDF proporcionado para identificar el punto de partida. Son material de referencia: la aplicación ejecutable se encuentra en `auth-service/`, `catalog-service/`, `frontend/` y `k8s/`. Los ejemplos iniciales contienen tareas pendientes y valores de demostración; la implementación los completa y corrige.

## 1. Dockerfile de autenticación (página 3)

```dockerfile
FROM python:3.11-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY . .
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "auth_service.wsgi:application"]
```

**Aplicación:** se conserva Python 3.11, la construcción en dos etapas, Gunicorn y el usuario sin privilegios. Se copia un entorno virtual completo para incluir también el ejecutable de Gunicorn; se añaden configuración de arranque, comprobaciones y archivos de exclusión del contexto.

## 2. Docker Compose (página 3)

```yaml
version: '3.9'
services:
  auth-db:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: authdb
      POSTGRES_USER: authuser
      POSTGRES_PASSWORD: authpass
    volumes: [auth-data:/var/lib/postgresql/data]
  catalog-db:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: catalogdb
      POSTGRES_USER: cataloguser
      POSTGRES_PASSWORD: catalogpass
    volumes: [catalog-data:/var/lib/postgresql/data]
  auth-service:
    build: ./auth-service
    ports: ["8001:8000"]
    environment:
      DATABASE_URL: postgres://authuser:authpass@auth-db:5432/authdb
      JWT_SECRET: dev-secret-change-in-prod
    depends_on: [auth-db]
  catalog-service:
    build: ./catalog-service
    ports: ["8002:8000"]
    environment:
      DATABASE_URL: postgres://cataloguser:catalogpass@catalog-db:5432/catalogdb
      AUTH_SERVICE_URL: http://auth-service:8000
    depends_on: [catalog-db, auth-service]
volumes:
  auth-data:
  catalog-data:
```

**Aplicación:** se mantienen los dos PostgreSQL, sus volúmenes, los nombres de los servicios y la comunicación por DNS. Se externalizan las claves, se separan las redes de datos y se añade Nginx para servir el frontend y dirigir las API desde el mismo origen. El arranque espera que cada base de datos esté disponible.

## 3. Deployment de autenticación (página 4)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: auth-deploy
  labels: {app: auth}
spec:
  replicas: 2
  selector: {matchLabels: {app: auth}}
  template:
    metadata: {labels: {app: auth}}
    spec:
      containers:
        - name: auth
          image: auth-service:latest
          imagePullPolicy: IfNotPresent
          ports: [{containerPort: 8000}]
          env:
            - name: DATABASE_URL
              valueFrom: {secretKeyRef: {name: auth-db-secret, key: url}}
            - name: JWT_SECRET
              valueFrom: {secretKeyRef: {name: auth-db-secret, key: jwt}}
          readinessProbe:
            httpGet: {path: /health/, port: 8000}
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet: {path: /health/, port: 8000}
            initialDelaySeconds: 15
            periodSeconds: 10
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 250m, memory: 256Mi}
```

**Aplicación:** se mantienen Deployment, réplicas, variables desde Secret y límites de recursos. Se separan `/live/` y `/ready/` para distinguir un proceso bloqueado de una dependencia caída. Se agregan los manifiestos del catálogo, la interfaz, las bases de datos, Services, Ingress, ConfigMaps y Jobs de migración.

## 4. JWT y salud de autenticación (página 5)

```python
import jwt, datetime
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view
from rest_framework.response import Response

@csrf_exempt
@api_view(['POST'])
def login(request):
    # TODO: validar credenciales, generar JWT con exp y scope
    payload = {"user_id": 1, "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1)}
    token = jwt.encode(payload, request.META.get('JWT_SECRET', 'dev'), algorithm='HS256')
    return Response({'token': token})

@api_view(['GET'])
def health(request):
    # TODO: validar conexión a DB y dependencias
    import psycopg2
    try:
        conn = psycopg2.connect(request.META['DATABASE_URL'])
        conn.close()
        return Response({'status': 'healthy', 'db': 'connected'})
    except Exception as e:
        return Response({'status': 'unhealthy', 'db': str(e)}, status=503)
```

**Aplicación:** se implementan usuarios persistidos, comprobación del hash de la contraseña, roles y validación del JWT. Las claves se leen de la configuración del proceso, no de las cabeceras de la petición. Se usa `JsonResponse` de Django y el ORM para evitar una dependencia adicional en DRF y reutilizar correctamente las conexiones. Los fallos no exponen credenciales ni excepciones internas al navegador.

## 5. Cliente entre servicios (página 5)

```python
import requests, os
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

session = requests.Session()
retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
session.mount('http://', HTTPAdapter(max_retries=retry))

def call_auth_service(endpoint: str, headers: dict = None):
    url = os.getenv('AUTH_SERVICE_URL', 'http://auth-service:8000') + endpoint
    headers = headers or {}
    headers.setdefault('X-Request-ID', os.urandom(16).hex())
    try:
        resp = session.get(url, headers=headers, timeout=3)
        return resp
    except requests.RequestException as e:
        return {'error': str(e), 'status': 503}
```

**Aplicación:** se conserva `requests.Session`, `HTTPAdapter`, `Retry`, el tiempo de espera y la propagación de `X-Request-ID`. Los reintentos se restringen a lecturas `GET`. La aplicación distingue respuestas HTTP y errores de conexión; una escritura no se repite automáticamente. El catálogo consulta el perfil antes de permitir una modificación.

## 6. Validación JWT del catálogo (página 6)

```python
import jwt, os
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

class JWTAuthMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.path.startswith('/admin/') or request.path == '/health/':
            return None
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return JsonResponse({'error': 'Token missing'}, status=401)
        token = auth_header.split(' ')[1]
        try:
            payload = jwt.decode(token, os.getenv('JWT_SECRET', 'dev'), algorithms=['HS256'])
            request.user_id = payload.get('user_id')
        except jwt.ExpiredSignatureError:
            return JsonResponse({'error': 'Token expired'}, status=401)
        except jwt.InvalidTokenError:
            return JsonResponse({'error': 'Invalid token'}, status=403)
```

**Aplicación:** se conserva la validación en middleware. Se comprueban firma, expiración, emisor y audiencia. Una credencial ausente, alterada o vencida devuelve `401`; una identidad válida sin el permiso necesario devuelve `403`. La interfaz recibe mensajes en español. Las excepciones públicas se limitan a los endpoints de observabilidad; no se deja una ruta de administración abierta.
