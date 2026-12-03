# Estante

Catálogo de productos con acceso de usuarios y dos microservicios Django independientes. Proyecto de la práctica grupal de la semana 14, Desarrollo de Aplicaciones Web, Universidad Nacional del Centro del Perú.

La interfaz permite consultar, buscar, filtrar y exportar productos; los administradores pueden crearlos, modificarlos y eliminarlos. Los nuevos usuarios reciben un perfil de lectura. La pantalla **Estado del sistema** consulta los servicios reales.

## 1. Empezar en tu repositorio

Copia el contenido de esta carpeta dentro del repositorio que ya clonaste, conservando `.gitignore` y `.gitattributes`. No copies otra carpeta `.git`. El ZIP no necesita incluir dependencias descargadas, bases de datos ni secretos.

Necesitas Docker Engine o Docker Desktop con Compose v2, y Python 3.11 o superior para los scripts. En Windows, ejecuta los comandos en PowerShell desde la carpeta que contiene este README. Si tu instalación reconoce `py` en lugar de `python`, usa `py -3` en esos comandos.

```bash
python scripts/preparar_entorno.py
docker compose up --build -d
docker compose ps
```

Abre **http://localhost:8080**. El primer comando muestra el correo y la contraseña de administración, y los guarda en `.env`. Las contraseñas se generan para cada copia del proyecto. Para volver a consultarlas:

```bash
python scripts/preparar_entorno.py --mostrar-credenciales
```

La primera construcción descarga imágenes y dependencias. Las bases deben aparecer como `healthy` antes de que se inicien las API; las migraciones y la carga inicial son automáticas en Compose. Si algo falla:

```bash
docker compose logs --tail=80 auth-service catalog-service frontend
```

`preparar_entorno.py` conserva un `.env` existente. No cambies las contraseñas de PostgreSQL en `.env` después de crear los volúmenes sin cambiar también las credenciales en las bases. `docker compose stop` conserva los datos; `docker compose down` retira contenedores y red, pero conserva los volúmenes. No añadas `-v` si deseas conservar los productos.

### Acceso y uso

1. Inicia sesión con las credenciales que generó el script.
2. Consulta el catálogo y usa los filtros de categoría, estado y existencias.
3. Crea un producto con **Nuevo producto**, cambia sus datos y comprueba que siguen guardados al actualizar la página.
4. Registra otra cuenta desde el acceso. Esa cuenta puede consultar y exportar; la API rechaza escrituras sin el rol de administración.
5. Abre **Estado del sistema** para revisar la autenticación, el catálogo y sus dependencias.

La sesión guarda el token en `sessionStorage` y se cierra al salir. Esto resulta sencillo para el laboratorio, pero un sitio público requiere HTTPS, una política de sesión más completa y una evaluación del almacenamiento de tokens frente a XSS. Las contraseñas no se almacenan en texto plano en las tablas de usuarios.

## 2. Qué contiene el proyecto

```text
auth-service/                Proyecto Django de identidad y autenticación
catalog-service/             Proyecto Django del catálogo
frontend/                    Interfaz HTML, CSS, JavaScript y gateway Nginx
k8s/                         Manifiestos, migraciones, persistencia y escalado
scripts/                     Preparación, despliegue, consumo y carga ligera
docs/                        Informe, arquitectura y guía de evidencias
docker-compose.yml           Entorno local con cinco contenedores
.env.example                 Variables documentadas sin secretos reales
README.md                    Instalación, validación y decisiones técnicas
```

El informe editable está en [docs/Informe_Estante.docx](docs/Informe_Estante.docx). Los espacios del informe tienen una descripción de la captura que corresponde insertar. La [guía de evidencias](docs/capturas/README.md) reúne las acciones para obtenerlas. Los [fragmentos de la guía y su refactorización](docs/codigo_base_referencia.md) muestran el punto de partida del desarrollo.

## 3. Arquitectura e independencia

![Arquitectura de Estante: cliente, entrada, autenticación, catálogo y bases separadas](docs/arquitectura.png)

```mermaid
flowchart TD
    Cliente["Navegador o cliente Python"] --> Entrada["Ingress estante.local"]
    Entrada --> Gateway["Nginx e interfaz"]
    Gateway --> Auth["auth-service"]
    Gateway --> Catalogo["catalog-service"]
    Catalogo -->|"Perfil con JWT y X-Request-ID"| Auth
    Auth --> AuthDB[("PostgreSQL authdb")]
    Catalogo --> CatalogDB[("PostgreSQL catalogdb")]
```

En Docker Compose, el navegador accede directamente a Nginx por el puerto 8080; el Ingress se usa en Kubernetes. Cada servicio tiene su propio proyecto Django, requisitos, configuración, modelos, migraciones, usuario de base de datos y volumen. No hay importaciones de código de dominio entre proyectos ni consultas entre bases.

La autenticación controla usuarios, contraseñas y emisión de tokens. El catálogo controla productos y existencias. Una escritura en el catálogo valida el JWT y consulta el perfil en autenticación para comprobar que el usuario sigue activo y conserva su rol. Las consultas del catálogo verifican el token localmente, por lo que pueden continuar durante una caída de autenticación hasta que el token expire.

Los roles y cambios de cuenta pueden tardar hasta la expiración del token en reflejarse en consultas de lectura. Las escrituras consultan el estado vigente. No se implementan transacciones distribuidas ni replicación de usuarios en el catálogo; los cambios dentro de cada base sí son transaccionales.

### Aislamiento y redes

| Entorno | Entrada | Comunicación interna | Persistencia |
|---|---|---|---|
| Compose | Nginx en `127.0.0.1:8080` | `app-net`; redes `auth-net` y `catalog-net` internas | Volúmenes `auth-data` y `catalog-data` |
| Kubernetes | Ingress `estante.local` → Service `frontend` | Services `ClusterIP`, DNS y NetworkPolicies opcionales | PVC independientes de 1 GiB |

Las bases no publican puertos en el equipo. Los puertos de diagnóstico 8001 y 8002 se enlazan solo a `127.0.0.1`. La aplicación no recibe la contraseña de la base del otro servicio. Cada API utiliza una clave Django distinta; ambas comparten exclusivamente la clave JWT necesaria para HS256.

## 4. Contrato y matriz de comunicación

Todas las peticiones API aceptan `X-Request-ID`. Si el identificador falta o no es válido, se genera uno. Los errores devuelven JSON en español y el identificador permite relacionar cliente, gateway y logs. Se envía `Authorization: Bearer <token>` cuando se requiere sesión.

| Emisor y destino | Método y endpoint | Contenido o cabeceras | Tiempo máximo por intento | Reintentos |
|---|---|---|---|---|
| Cliente → autenticación | `POST /api/auth/login/` | `correo`, `contrasena`, `X-Request-ID` | Cliente Python: 30 s | No; evita repetir credenciales automáticamente |
| Cliente → autenticación | `POST /api/auth/registro/` | `nombre`, `correo`, `contrasena` | Cliente Python: 30 s | No |
| Cliente → autenticación | `GET /api/auth/perfil/` | Bearer JWT | Cliente Python: 30 s | No |
| Cliente → catálogo | `GET /api/catalogo/productos/` y detalle | Bearer JWT, filtros opcionales | Cliente Python: 30 s | No |
| Cliente → catálogo | `POST/PATCH/DELETE /api/catalogo/productos/...` | JWT administrador y datos en español | Cliente Python: 30 s | No; evita duplicar modificaciones |
| Catálogo → autenticación | `GET /api/auth/perfil/` | JWT recibido y mismo `X-Request-ID` | Conexión 1 s; lectura 2 s | Hasta 3 reintentos en GET, backoff 0.5; errores de conexión o 500/502/503/504 |
| Catálogo → autenticación | `GET /ready/` | `X-Request-ID` | Conexión 1 s; lectura 2 s | Misma política para diagnóstico completo |
| Kubernetes → API | `GET /ready/`, `/live/` | `Host: localhost` | Sonda: 3 s | `failureThreshold: 3`, fuera de la política HTTP |
| Operador → API | `GET /metrics/` | Red interna o puerto local | Depende del cliente | Sin reintento automático del servidor |

Los 1 s y 2 s son límites por intento de conexión/lectura, no un plazo total para toda la cadena de reintentos. El gateway espera hasta 25 s de lectura. La política no reintenta POST, PATCH ni DELETE. Un error 401 no se reintenta; un 429 incluye `Retry-After`; un fallo de dependencia se convierte en 503 sin exponer claves ni trazas internas.

### Ejemplos

```json
{"correo":"admin@estante.local","contrasena":"LA_CONTRASENA_DE_TU_ENV"}
```

```json
{
  "nombre": "Cuaderno de proyectos",
  "codigo": "PAP-020",
  "descripcion": "Cuaderno de tapa rígida para organizar proyectos.",
  "categoria": "Papelería",
  "precio": "32.90",
  "existencias": 18,
  "stock_minimo": 5,
  "estado": "activo",
  "color": "terracota",
  "icono": "cuaderno"
}
```

Los precios se almacenan como decimales, no como números de coma flotante. El código de producto es único. Existencias y stock mínimo no admiten valores negativos. Búsqueda, filtros y paginación se procesan en la API.

## 5. Validación con el cliente

Con Compose iniciado:

```bash
python scripts/cliente_prueba.py --base-url http://localhost:8080
```

El cliente comprueba rechazo sin JWT, inicio de sesión, consulta del catálogo, conservación de `X-Request-ID`, rechazo de JWT alterado y respuesta 429 al superar el límite de intentos. Usa una dirección de correo inexistente diferente por ejecución para la prueba de límite. `--sin-429` omite esa ráfaga. Para una evidencia local de la respuesta JWT completa, agrega `--mostrar-token` y oculta el token antes de publicar la captura.

Los límites están respaldados por la base de cada servicio, por lo que no se reinician en cada worker ni se multiplican simplemente al aumentar réplicas. Los valores de Compose se configuran en `.env`: `AUTH_LOGIN_RATE=10`, `AUTH_REGISTER_RATE=6` y `CATALOG_RATE=120`, por ventana de 60 segundos. En Kubernetes se ajustan en `k8s/configmaps.yaml` y luego se reinicia el Deployment correspondiente.

Para el registro, autenticación usa `TRUSTED_PROXY_HEADER=X-Real-IP`: Nginx sobrescribe esa cabecera con la dirección que observa. Esta confianza presupone que la API solo se recibe desde el gateway o desde el equipo local; no publiques directamente el puerto 8001. Detrás de otro proxy externo habría que definir explícitamente qué direcciones se consideran confiables.

### Probar un fallo real de dependencia y su recuperación

Este procedimiento detiene solo autenticación. El diagnóstico completo del catálogo debe devolver 503, mientras `/ready/` puede seguir disponible porque las consultas con un token vigente se validan localmente.

```bash
docker compose stop auth-service
python scripts/cliente_prueba.py --esperar-503 /estado/catalogo/
docker compose start auth-service
```

Después comprueba nuevamente el estado desde la interfaz. Para observar el 503 del gateway al caer el propio catálogo:

```bash
docker compose stop catalog-service
python scripts/cliente_prueba.py --esperar-503 /api/catalogo/productos/
docker compose start catalog-service
```

Las fallas se provocan de forma explícita; el cliente nunca detiene contenedores por su cuenta.

### Ejecutar pruebas de cada servicio

```bash
docker compose exec auth-service python manage.py test
docker compose exec catalog-service python manage.py test
```

Las pruebas Django crean una base de pruebas independiente. Los tests no son evidencia de un despliegue Kubernetes: toma las capturas operativas en tu propio entorno. Para desarrollo sin contenedores, cada servicio puede usar SQLite únicamente al establecer explícitamente una URL SQLite; el despliegue entregado usa PostgreSQL.

## 6. Desplegar en Minikube

Además de Docker y Python, instala `kubectl` y `minikube`. El script usa un perfil local llamado **estante**, con 4 CPU y 6 GiB de memoria. Puedes ajustar esa reserva en `scripts/desplegar_minikube.py` si tu equipo lo requiere.

```bash
python scripts/desplegar_minikube.py
```

También se incluyen `scripts/desplegar_minikube.ps1` y `scripts/desplegar_minikube.sh`. Para un perfil ya iniciado:

```bash
python scripts/desplegar_minikube.py --sin-iniciar
```

El orden ejecutado es: crear/verificar el perfil, habilitar Ingress, construir y cargar tres imágenes, aplicar Namespace/Secret/ConfigMap/PVC/Services, esperar PostgreSQL, ejecutar los dos Jobs de migración y semilla, esperar su finalización, desplegar las API y la interfaz, y aplicar el Ingress. Las migraciones no se lanzan desde cada réplica. Al repetir el despliegue se conserva el contenido de los volúmenes y se recrean los Jobs.

No ejecutes `kubectl apply -R -f k8s/`: la carpeta contiene una plantilla de secretos y recursos opcionales que no deben aplicarse indiscriminadamente. Todos los comandos siguientes señalan el contexto `estante` para evitar actuar sobre otro clúster configurado en tu equipo.

### Acceso y verificación del Ingress

La opción portátil para abrir la aplicación es:

```bash
kubectl --context estante -n estante port-forward svc/frontend 8080:8080
```

Deja la terminal abierta y visita http://localhost:8080. Esto permite usar la aplicación, pero **no prueba el Ingress**. Para validarlo en Windows/macOS con el driver Docker, abre otra terminal:

```bash
kubectl --context estante -n ingress-nginx port-forward svc/ingress-nginx-controller 8088:80
```

En una tercera terminal:

```bash
curl -H "Host: estante.local" http://127.0.0.1:8088/live/
kubectl --context estante -n estante get ingress
```

En PowerShell usa `curl.exe` si `curl` corresponde a un alias de otro comando. Para navegar por este camino de Ingress, añade `127.0.0.1 estante.local` a tu archivo `hosts` y visita http://estante.local:8088 mientras el port-forward esté activo. En Linux, si la IP de Minikube es accesible, también puedes añadir `<IP_DE_MINIKUBE> estante.local` y abrir http://estante.local directamente. Obtén la IP con `minikube -p estante ip`.

### Capturas del estado y logs

```bash
kubectl --context estante -n estante get pods,svc,ingress
kubectl --context estante -n estante get pvc
kubectl --context estante -n estante logs deployment/auth-deploy --tail=30
kubectl --context estante -n estante logs deployment/catalog-deploy --tail=30
```

Si una migración falla, consulta `kubectl --context estante -n estante logs job/auth-migrate` o `job/catalog-migrate`. Si un Pod queda pendiente, revisa `kubectl --context estante -n estante describe pod <NOMBRE>`; revisa recursos disponibles y PVC antes de repetir el despliegue.

### Escalar a tres réplicas

Con el acceso a la aplicación activo, ejecuta en una terminal:

```bash
python scripts/carga_ligera.py --peticiones 90 --intervalo 1
```

En otra terminal:

```bash
kubectl --context estante -n estante scale deployment/catalog-deploy --replicas=3
kubectl --context estante -n estante rollout status deployment/catalog-deploy --timeout=180s
kubectl --context estante -n estante get pods -l app=catalog,componente=api -o wide
kubectl --context estante -n estante get deployment catalog-deploy
```

La evidencia debe mostrar tres réplicas disponibles y peticiones 200 durante la transición. Para observar un reemplazo gradual real de Pods, mantén la carga y ejecuta:

```bash
kubectl --context estante -n estante rollout restart deployment/catalog-deploy
kubectl --context estante -n estante rollout status deployment/catalog-deploy --timeout=180s
```

El script de carga toma una muestra pequeña; no sustituye una prueba de rendimiento sostenida. Muestra el `X-Instance-ID` devuelto por cada respuesta y cuenta solicitudes por instancia observada; eso permite comprobar si el tráfico de la muestra llegó a varias réplicas. La existencia de tres Pods tampoco demuestra por sí sola que todos recibieron solicitudes: contrasta las instancias observadas y los logs. Para volver a la configuración inicial, escala a dos réplicas.

### Políticas de red y autoescalado opcionales

Las NetworkPolicies requieren un CNI que las implemente. Para crear un perfil con Calico y aplicarlas:

```bash
python scripts/desplegar_minikube.py --con-politicas
```

Para un perfil ya creado sin soporte, cambiar el archivo YAML no instala un CNI. Las políticas de `k8s/politicas/network-policy.yaml` bloquean por defecto y permiten solamente DNS, Ingress → interfaz, interfaz → APIs, catálogo → autenticación y cada API → su propia base. No son necesarias para ejecutar la primera demostración local, pero están listas para un clúster compatible.

El HPA se mantiene separado de la prueba de escalado manual:

```bash
minikube -p estante addons enable metrics-server
kubectl --context estante apply -f k8s/opcional/hpa.yaml
kubectl --context estante -n estante get hpa
```

La política del HPA apunta a 70 % de CPU, con 2 a 5 réplicas del catálogo. No garantiza que una carga leve dispare el escalado. Retira ese HPA antes de repetir una prueba de réplicas manuales, porque el controlador puede sobrescribir el número indicado por `kubectl scale`.

## 7. Salud, observabilidad y decisiones de operación

| Ruta interna | Qué comprueba | Uso |
|---|---|---|
| `/live/` | El proceso responde; no consulta base ni dependencias | Liveness y startup; evita reinicios en cadena por una caída externa |
| `/ready/` | Conexión con la base propia | Readiness; deja de enviar tráfico al Pod si no puede operar |
| `/health/` | Base propia y, en catálogo, autenticación | Diagnóstico completo para el operador y la interfaz |
| `/metrics/` | Contadores y duración de solicitudes | Formato de exposición Prometheus |

Los contadores se guardan en la base del servicio y son compartidos entre sus workers y réplicas. Por ese motivo son métricas del servicio: si configuras Prometheus, consulta una sola instancia por servicio para no sumar varias copias del mismo contador. Este enfoque mantiene la práctica sencilla, pero agrega escrituras a la base y no pretende reemplazar un sistema de telemetría de producción. Las sondas y el propio endpoint de métricas se excluyen del registro de solicitudes.

Consulta las métricas en Compose:

```bash
curl http://localhost:8001/metrics/
curl http://localhost:8002/metrics/
```

En Kubernetes, usa un port-forward del Service correspondiente si necesitas mostrarlas. Los endpoints de diagnóstico no llevan JWT para permitir sondas; no exponen contraseñas, tokens ni trazas de excepciones.

Los Deployments usan dos réplicas, `maxSurge: 1`, `maxUnavailable: 0`, un plazo de terminación de 35 s y Gunicorn con apagado gradual. El contenedor empieza a recibir tráfico cuando supera readiness; al retirarlo se concede tiempo para drenar conexiones. Los PodDisruptionBudgets mantienen una réplica durante desalojos voluntarios. No garantizan disponibilidad frente a todos los tipos de fallo.

## 8. Refactorización del código de la guía

| Punto de partida | Cambios implementados |
|---|---|
| Dockerfile Python 3.11, builder y usuario `appuser` | Se conserva el diseño multi-stage/non-root; se copia el entorno virtual completo, incluidos ejecutables de Gunicorn |
| Compose con dos PostgreSQL y dos API | Se mantienen nombres y separación; se añaden healthchecks, inicio condicionado, volúmenes, redes separadas e interfaz |
| Deployment `auth-deploy` con dos réplicas | Se conservan dos réplicas; se separan sondas, se añaden startup, rollout gradual, seguridad del contenedor y Jobs |
| `login()` con JWT HS256 y TODO de credenciales | Se valida correo/contraseña con hashes de Django, expiración, emisor, audiencia, rol y límite de intentos |
| `health()` con consulta a PostgreSQL | Se usa la conexión configurada del servicio, se distingue disponibilidad y proceso, y se revisa la dependencia de autenticación |
| `requests.Session` y `HTTPAdapter(Retry)` | Se conserva este patrón; se delimitan métodos GET, timeout por conexión/lectura y propagación del identificador |
| Middleware de JWT en catálogo | Se conserva la validación Bearer/HS256 y se comprueban claims; los errores y permisos son explícitos |

Los secretos se leen desde variables de entorno de la aplicación, no desde `request.META`: un encabezado HTTP no debe poder reemplazar la clave de firma. El token inválido y el expirado responden 401; el 403 se reserva para una identidad autenticada que no tiene permiso.

## 9. Reflexión técnica

### ¿Cuándo conviene un monolito y cuándo microservicios?

Un monolito es razonable cuando el dominio es pequeño, el equipo comparte un calendario de cambios y resulta útil realizar transacciones en una sola base. Reduce despliegues, llamadas de red y tareas de operación. Los microservicios se justifican cuando existen límites claros de responsabilidad, equipos o ritmos de despliegue distintos, y una necesidad real de escalar cada parte por separado. En Estante, identidad y catálogo permiten practicar esa independencia; para una tienda pequeña, la misma funcionalidad podría implementarse con menos operación dentro de un monolito.

### ¿Qué falla primero al omitir readinessProbe?

El Service puede enviar tráfico a una instancia cuyo proceso ya arrancó, pero todavía no está lista para atender consultas. El usuario recibe errores durante el inicio o mientras la conexión a la base se recupera. Una livenessProbe no resuelve ese problema: decide si conviene reiniciar el proceso. Si se configura liveness contra toda dependencia externa, una caída de la base puede provocar reinicios repetidos que empeoran la recuperación.

### ¿Cómo escala Kubernetes sin interrumpir las solicitudes?

El Deployment crea las réplicas adicionales y el Service las incorpora cuando están listas. Durante un rollout, `maxUnavailable: 0` mantiene las instancias anteriores mientras las nuevas superan readiness; `maxSurge: 1` reserva capacidad temporal. Las sesiones mediante JWT no dependen de la memoria de un Pod y los datos están fuera de los contenedores de aplicación. Aun así, hacen falta capacidad en el nodo, consultas y migraciones compatibles, una base disponible y una terminación gradual correcta. Dos réplicas en un solo nodo y una sola instancia de PostgreSQL no proporcionan alta disponibilidad completa.

### Compromisos de seguridad de esta práctica

Se conserva HS256 de la guía: catálogo necesita la misma clave de firma, de modo que una toma de ese servicio también comprometería la emisión de tokens. En un entorno con límites de confianza más fuertes, conviene firma asimétrica y rotación de claves. Los Secret de Kubernetes separan configuración sensible del manifiesto público, pero su representación base64 no es cifrado; su protección también depende del acceso al clúster y del cifrado de datos en reposo. El acceso HTTP mostrado es exclusivamente para la práctica local; una publicación real requiere TLS y credenciales gestionadas fuera del repositorio.

## 10. Entrega y evidencias

Antes de entregar, sustituye los recuadros del Word por tus capturas. Incluye ejecución de Compose, catálogo, JWT, validaciones, recursos de Kubernetes, Ingress, logs correlacionados, métricas, fallo 503 y recuperación, y tres réplicas disponibles. La guía de [capturas](docs/capturas/README.md) detalla cada imagen.

No agregues `.env`, `k8s/secret.generated.yaml`, archivos de base de datos ni tokens completos al repositorio. Los ejemplos de respuestas y procedimientos de este README describen qué debe verificarse; no atribuyen a tu equipo una ejecución que aún no haya realizado.

## Referencias

- Guía práctica grupal semana 14, Desarrollo de Aplicaciones Web (IS093A), UNCP, 03/12/2026; documento proporcionado para esta actividad.
- [Django 5.2: autenticación](https://docs.djangoproject.com/en/5.2/topics/auth/default/).
- [Django 5.2: lista de verificación de despliegue](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).
- [Docker: construcción multi-stage](https://docs.docker.com/build/building/multi-stage/).
- [Docker Compose: orden de inicio y healthchecks](https://docs.docker.com/compose/how-tos/startup-order/).
- [Kubernetes: liveness, readiness y startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).
- [Kubernetes: Deployments y actualizaciones graduales](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).
- [Kubernetes: NetworkPolicies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
- [urllib3: Retry](https://urllib3.readthedocs.io/en/stable/reference/urllib3.util.html#urllib3.util.Retry).
