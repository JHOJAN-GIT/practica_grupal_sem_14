# Capturas para el informe

Las veinte evidencias corresponden a los veinte recuadros del informe Word. Guarda aquí tus capturas reales. Los recuadros se amplían al insertar imágenes; no sustituyas evidencias por salidas inventadas. En Windows utiliza `curl.exe` cuando PowerShell interprete `curl` como un alias.

## 01. Estructura del proyecto

Muestre el repositorio abierto en el editor: auth-service, catalog-service, frontend, k8s, scripts y docs. Deben verse manage.py y las migraciones independientes.

Nombre sugerido: `01-evidencia.png`

```text
Abrir la carpeta del repositorio en el editor.
```

## 02. Preparación del entorno

Muestre las versiones de las herramientas y el mensaje de preparación correcta. Si aparece una contraseña generada, oculte su valor antes de insertar la captura.

Nombre sugerido: `02-evidencia.png`

```text
docker --version
python --version
python scripts/preparar_entorno.py
```

## 03. Construcción y usuario del contenedor

Muestre la construcción de las imágenes y la identidad sin privilegios de una API. El resultado de id debe corresponder al usuario 10001, no a root.

Nombre sugerido: `03-evidencia.png`

```text
docker compose up --build -d
docker compose exec auth-service id
```

## 04. Contenedores y migraciones

Muestre los cinco servicios iniciados y sus estados de salud. Añada el fragmento de logs donde se observe la aplicación de migraciones o que ya están aplicadas.

Nombre sugerido: `04-evidencia.png`

```text
docker compose ps
docker compose logs --tail=35 auth-service catalog-service
```

## 05. Bases de datos separadas

Muestre las tablas propias de autenticación y del catálogo en sus dos PostgreSQL. Los usuarios de aplicación no deben aparecer como tablas de negocio del catálogo.

Nombre sugerido: `05-evidencia.png`

```text
docker compose exec auth-db psql -U authuser -d authdb -c "\dt"
docker compose exec catalog-db psql -U cataloguser -d catalogdb -c "\dt"
```

## 06. Pantalla de inicio de sesión

Muestre la pantalla completa de acceso, con la marca Estante y los campos Correo electrónico y Contraseña en español. No muestre una contraseña legible.

Nombre sugerido: `06-evidencia.png`

```text
Abrir http://localhost:8080 en el navegador.
```

## 07. Autenticación y JWT válido

Muestre el inicio de sesión correcto, la conservación de X-Request-ID y la consulta del catálogo con el token emitido. Puede ocultar la parte central del JWT.

Nombre sugerido: `07-evidencia.png`

```text
python scripts/cliente_prueba.py --mostrar-token --sin-429
```

## 08. Catálogo y filtros

Muestre productos, precios en soles, indicadores y filtros. Realice una búsqueda o seleccione una categoría para demostrar que los resultados corresponden a la selección.

Nombre sugerido: `08-evidencia.png`

```text
Entrar como administrador y abrir Catálogo.
```

## 09. Registro y edición de un producto

Muestre el formulario con nombre, código, categoría, precio y existencias. Incluya el producto localizado después de guardar, para evidenciar que la acción persiste.

Nombre sugerido: `09-evidencia.png`

```text
Crear un producto de prueba, editarlo y buscarlo por su código.
```

## 10. Cuenta lectora y permisos

Muestre el catálogo con una cuenta lectora y la ausencia de acciones de administración. En Mi cuenta debe verse el rol correspondiente.

Nombre sugerido: `10-evidencia.png`

```text
Registrar una cuenta lectora o usar lector@estante.local con la clave local generada.
```

## 11. Respuestas 401 y 429

Muestre la salida del cliente: consulta sin token, JWT alterado y límite de solicitudes. La respuesta 429 debe incluir el tiempo de espera Retry-After.

Nombre sugerido: `11-evidencia.png`

```text
python scripts/cliente_prueba.py
```

## 12. Fallo de dependencia y recuperación

Muestre el diagnóstico 503 cuando autenticación está detenida y el estado disponible tras iniciarla nuevamente. Esta interrupción se realiza solo en el laboratorio.

Nombre sugerido: `12-evidencia.png`

```text
docker compose stop auth-service
python scripts/cliente_prueba.py --esperar-503 /estado/catalogo/
docker compose start auth-service
```

## 13. Salud, disponibilidad y preparación

Muestre la pantalla Estado de servicios y, si es necesario, respuestas de health, ready y live. Debe distinguirse la base de datos de la dependencia de autenticación.

Nombre sugerido: `13-evidencia.png`

```text
Abrir Estado de servicios. Consultar también http://localhost:8002/health/ y /ready/.
```

## 14. Métricas y trazabilidad

Muestre los contadores tras consumir la API y los logs de una creación o edición. El mismo X-Request-ID debe aparecer en catálogo y autenticación. Puede insertar dos recortes en este espacio.

Nombre sugerido: `14-evidencia.png`

```text
curl http://localhost:8002/metrics/
docker compose logs --tail=45 auth-service catalog-service
```

## 15. Despliegue y Jobs de Kubernetes

Muestre el final del despliegue, los Jobs de migración completados y los dos volúmenes persistentes. No incluya el contenido de los Secret.

Nombre sugerido: `15-evidencia.png`

```text
python scripts/desplegar_minikube.py
kubectl --context estante -n estante get jobs,pvc
```

## 16. Pods, Services e Ingress

Muestre los recursos del namespace estante. Los Pods de las aplicaciones deben estar listos; los Services deben corresponder a cada componente y el Ingress a estante.local.

Nombre sugerido: `16-evidencia.png`

```text
kubectl --context estante -n estante get pods,svc,ingress
```

## 17. Acceso a través de Ingress

Muestre la respuesta obtenida a través del controlador Ingress con Host: estante.local. La captura debe distinguir esta ruta de un port-forward directo al frontend.

Nombre sugerido: `17-evidencia.png`

```text
Seguir el port-forward del controlador Ingress descrito en README.
curl -H "Host: estante.local" http://127.0.0.1:8088/live/
```

## 18. Escalado a tres réplicas

Muestre el comando de escalado y tres Pods del catálogo listos. Añada el estado del Deployment para verificar réplicas deseadas y disponibles.

Nombre sugerido: `18-evidencia.png`

```text
kubectl --context estante -n estante scale deployment/catalog-deploy --replicas=3
kubectl --context estante -n estante get deployment catalog-deploy
kubectl --context estante -n estante get pods -l app=catalog,componente=api
```

## 19. Carga ligera y actualización gradual

Muestre solicitudes durante el reemplazo de Pods y el resumen de estados HTTP. Registre los errores si los hubiera; la evidencia debe reflejar la ejecución real.

Nombre sugerido: `19-evidencia.png`

```text
python scripts/carga_ligera.py --peticiones 90 --intervalo 1
En otra terminal: kubectl --context estante -n estante rollout restart deployment/catalog-deploy
```

## 20. Repositorio y entrega final

Muestre el proyecto dentro del repositorio ya clonado, con README, informe y capturas. Compruebe que .env y secret.generated.yaml no aparecen entre los archivos que se subirán.

Nombre sugerido: `20-evidencia.png`

```text
git status --short
Abrir README.md y docs en el editor.
```

Los logs de una escritura son adecuados para seguir la comunicación entre servicios. Un GET del catálogo valida el JWT localmente y no necesita consultar autenticación.

No incluyas `.env`, `secret.generated.yaml`, contraseñas ni tokens completos en las capturas publicadas. El diagrama `docs/arquitectura.png` describe el diseño y no sustituye una evidencia de ejecución.
