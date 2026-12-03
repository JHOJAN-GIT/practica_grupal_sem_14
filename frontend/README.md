# Interfaz de Estante

Interfaz en español realizada con HTML semántico, CSS y módulos de JavaScript nativos. No necesita Node.js para ejecutarse, no usa CDN ni descarga tipografías. El contenedor Nginx sirve los archivos y conecta las rutas de las dos API bajo el mismo origen.

## Pantallas y acciones

- **Acceso:** inicio de sesión, registro de una cuenta de consulta y mensajes de validación. Las credenciales se verifican contra Autenticación.
- **Catálogo:** resumen del inventario, categorías, búsqueda, ordenación, estado de existencias, vista de tarjetas o tabla y paginación desde la API.
- **Detalle:** descripción, precio en soles, existencias, mínimo, fecha de creación y actualización.
- **Administración:** alta, edición y eliminación confirmada de productos, disponibles únicamente para administradores. Las API también verifican el permiso.
- **Exportación:** archivo CSV UTF-8 con los productos de todas las páginas que coinciden con los filtros. Los filtros se conservan durante la exportación y se neutralizan los prefijos de fórmulas de hoja de cálculo. Para exportaciones mayores a 10 000 registros se solicita acotar los filtros.
- **Mi cuenta:** datos del perfil, explicación de permisos y cambio de contraseña con confirmación. Cambiar la contraseña cierra la sesión de esta pestaña.
- **Estado de servicios:** consulta real de los endpoints de salud de Autenticación y Catálogo. Muestra comprobaciones, tiempo de respuesta y código HTTP. No representa un monitor continuo.

## Imágenes e ilustraciones

Los archivos no dependen de imágenes remotas. `assets/iconos.js` contiene ilustraciones vectoriales originales y sencillas de un cuaderno, lápices, una mochila, una lámpara, audífonos, una botella, un teclado y un organizador. El color y la ilustración se eligen al crear o editar un producto. Son referencias visuales, no fotografías del producto. La pantalla de acceso incluye una composición de libros, planta y organizador realizada con CSS.

Para el informe, captura las pantallas del sistema ejecutándose. Los espacios y las descripciones de cada captura están en el Word de la entrega.

## Sesión y errores

El JWT se almacena en `sessionStorage`, solo para esta pestaña. No se incluye en URL ni en registros de consola. Se elimina al cerrar sesión, al detectar la caducidad de la sesión local, al recibir un 401 en una operación autenticada o al cambiar la contraseña. Este almacenamiento es una decisión de laboratorio; una vulnerabilidad XSS podría leerlo. El código escapa los datos antes de insertarlos en HTML y Nginx aplica una política de contenido sin scripts de terceros ni código inline.

Se muestran mensajes en español para errores de validación, 401, 403, 429 y 503. La limitación 429 muestra `Retry-After`; no se reintentan automáticamente escrituras. Cada consulta envía `X-Request-ID`. Las consultas tienen un límite de espera de veinte segundos y las búsquedas descartan respuestas antiguas que llegan después de una búsqueda más reciente.

No hay datos simulados ni un modo de demostración desconectado. Los productos iniciales provienen del comando de semilla del servicio Catálogo. Sigue el `README.md` principal para arrancar todos los servicios.
