# Validación del proyecto

## Backend: resultados ejecutados

Fecha: 3 de diciembre de 2026.

Se ejecutaron **45 pruebas automatizadas con resultado satisfactorio** mediante el ejecutor de Django: 21 en autenticación y 24 en catálogo. Los modelos, las migraciones, el almacenamiento de contraseñas mediante hash, los JWT y las consultas se ejecutaron con el código entregado. La revisión de migraciones con `makemigrations --check --dry-run` terminó con `No changes detected` en ambos servicios. El chequeo del sistema de Django no informó incidencias.

| Servicio | Pruebas | Resultado |
| --- | ---: | --- |
| `auth-service` | 21 | OK |
| `catalog-service` | 24 | OK |
| Total | 45 | OK |

### Cobertura de las comprobaciones

- Registro con validación de campos, correo único sin distinguir mayúsculas y contraseña almacenada mediante hash; impedir que un registro público obtenga rol de administrador.
- Login correcto e incorrecto, perfil real, cuentas desactivadas y JWT ausente, alterado, vencido o emitido para otra audiencia.
- Cambio de contraseña que exige la clave actual, invalida la versión anterior en autenticación y vuelve a verificar la contraseña dentro del bloqueo de la fila.
- Límites de solicitudes con respuesta 429 y `Retry-After`; separación de IP mediante una cabecera del gateway configurada expresamente.
- Consulta, alta, modificación y eliminación de productos; permisos de lector y administrador; código único, precio, existencias y categorías.
- Filtros, orden, paginación, cálculo de valor de inventario y semillas idempotentes. La carga inicial del catálogo se registra una vez por base de datos y conserva las ediciones y eliminaciones posteriores.
- Carga atómica de cuentas: un fallo al validar la contraseña administradora o lectora revierte las creaciones de esa ejecución; una carga fallida de productos revierte también su marcador y puede repetirse.
- Revalidación del rol actual en autenticación antes de modificar el catálogo; sesión revocada y fallo de la dependencia con respuesta 503.
- Una edición concurrente de un producto eliminado responde 404; una contraseña reemplazada concurrentemente no permite completar el cambio con la clave anterior.
- Liveness independiente de la base de datos; readiness según la propia base; health del catálogo según base y dependencia de autenticación.
- Propagación y saneamiento de `X-Request-ID`, ausencia de JWT en los logs y métricas acumuladas en la base de datos.
- Configuración del cliente HTTP con timeout explícito, reintentos únicamente para GET y 500/502/503/504, sin reintentar 429 ni seguir redirecciones.

### Alcance real de esta ejecución

Las pruebas se ejecutaron en Python 3.12 con **SQLite habilitado explícitamente para la validación local**. Las configuraciones de Docker y Kubernetes utilizan PostgreSQL separado para cada servicio. En estas pruebas se simularon respuestas o caídas de la dependencia HTTP con dobles de prueba; no se simuló la lógica de JWT, permisos, contraseñas ni CRUD.

Esta evidencia no afirma que se hayan ejecutado Docker, PostgreSQL, Minikube, NetworkPolicy, despliegues ni escalado a tres réplicas en el equipo del estudiante. Esas comprobaciones se realizan con el procedimiento del README y se documentan con capturas reales. Los tests de concurrencia reproducen las condiciones de carrera de forma determinista; no sustituyen una prueba de carga ni prueban bloqueos reales de PostgreSQL.

### Repetir las pruebas con PostgreSQL en Docker

Después de iniciar el proyecto según el README:

```bash
docker compose exec auth-service python manage.py test
docker compose exec catalog-service python manage.py test
```

El usuario de la base del laboratorio debe poder crear las bases temporales de test. Django las elimina al finalizar. No se ejecutan pruebas contra datos de producción.

### Interpretación de seguridad y observabilidad

`/metrics/` presenta agregados **por servicio**, persistidos en su propia base de datos. Se debe recolectar una vez a través del Service o de una URL del servicio; sumar las mismas métricas consultadas en todas las réplicas duplicaría el valor. La escritura de métricas añade carga a PostgreSQL y se ha elegido por claridad y consistencia para este laboratorio, no como sustitución de una infraestructura de observabilidad de producción.

Las lecturas del catálogo validan el JWT localmente y pueden continuar hasta su vencimiento aunque autenticación esté caída. La revocación por cambio de contraseña o desactivación se aplica inmediatamente al perfil y a las escrituras que consultan autenticación; para las lecturas locales, el límite es la fecha de vencimiento del token. La clave simétrica HS256 es compartida por los dos servicios, según la base de la guía; ambos deben tratarse como servicios de confianza. Una evolución para producción puede emplear firma asimétrica y claves públicas de verificación.

## Integración HTTP ejecutada

Antes del cierre de la entrega finalizaron **39 comprobaciones HTTP satisfactorias** con procesos Gunicorn reales, dos bases SQLite separadas y un proxy local de QA: 30 del flujo normal, 7 durante una interrupción controlada de autenticación y 2 tras recuperarla. Se comprobó el login de administrador y lector, el CRUD persistente, permisos 403, JWT 401, límite 429, cabeceras y la propagación real de X-Request-ID entre ambos servicios. Durante el fallo, las lecturas con JWT vigente continuaron, las escrituras devolvieron 503 sin persistir cambios y el diagnóstico se recuperó al reiniciar autenticación.

Las 45 pruebas Django y estas 39 comprobaciones terminaron correctamente. Esta integración utiliza el código de ambos servicios; no acredita Docker, Nginx, PostgreSQL ni Kubernetes. Se revisó además el diseño de acceso y registro y se inspeccionaron vistas estáticas del catálogo a tamaño de escritorio y 390 píxeles; estas vistas eran fixtures de revisión visual, no evidencias de una sesión del usuario.

## Revisión de infraestructura

Se validaron 35 objetos de los manifiestos y 4 Secret generados en una carpeta temporal contra el esquema de Kubernetes 1.34.0 en modo estricto. Se revisaron la correspondencia de selectores, la exclusión de Jobs de los Services de API y la generación idempotente de claves. Nginx se revisó estáticamente; no se ejecutó nginx -t ni se construyeron imágenes en este entorno.
