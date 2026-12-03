import { icono, ilustracion } from './iconos.js';

const $ = (selector, raiz = document) => raiz.querySelector(selector);
const aplicacion = $('#aplicacion');
const dialogo = $('#dialogo');
const claveSesion = 'estante.sesion';
const categoriasIniciales = ['Papelería', 'Tecnología', 'Organización', 'Accesorios'];
const colores = { terracota: 'Terracota', salvia: 'Salvia', azul: 'Azul', arena: 'Arena', ciruela: 'Ciruela' };
const ilustraciones = { cuaderno: 'Cuaderno', mochila: 'Mochila', lampara: 'Lámpara', audifonos: 'Audífonos', botella: 'Botella', teclado: 'Teclado', organizador: 'Organizador', lapiz: 'Lápices' };
const estado = { sesion: null, vista: 'catalogo', modoAcceso: 'login', productos: [], seleccionado: null, resumen: null, categorias: categoriasIniciales, filtros: { buscar: '', categoria: '', estado: '', orden: 'recientes' }, pagina: 1, paginas: 1, total: 0, porPagina: 12, presentacion: 'rejilla', carga: 0 };
let temporizadorBusqueda;
let solicitudResumen = 0;
let focoAnterior;
const moneda = new Intl.NumberFormat('es-PE', { style: 'currency', currency: 'PEN' });
const entero = new Intl.NumberFormat('es-PE');
const escapar = valor => String(valor ?? '').replace(/[&<>"']/g, caracter => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[caracter]));
const precio = valor => moneda.format(Number(valor) || 0);
const nombreRol = rol => rol === 'administrador' ? 'Administración' : 'Consulta';
const esAdministrador = () => estado.sesion?.usuario?.rol === 'administrador';
const iniciales = nombre => String(nombre || 'Usuario').trim().split(/\s+/).slice(0, 2).map(parte => parte[0] || '').join('').toUpperCase();
const marca = () => `<span class="marca-icono">${icono('estante')}</span><span class="marca-nombre">estante</span>`;
const idSolicitud = () => globalThis.crypto?.randomUUID?.() || `web-${Date.now()}-${Math.random().toString(16).slice(2)}`;

class ErrorAPI extends Error {
  constructor(mensaje, status = 0, datos = {}, requestId = '', retryAfter = '') {
    super(mensaje); this.status = status; this.datos = datos; this.requestId = requestId; this.retryAfter = retryAfter;
  }
}
async function api(ruta, opciones = {}) {
  const { metodo = 'GET', datos, autenticar = true, permitirError = false } = opciones;
  if (autenticar && estado.sesion && estado.sesion.expira <= Date.now()) {
    cerrarSesion('Tu sesión terminó. Ingresa nuevamente para continuar.');
    throw new ErrorAPI('Tu sesión terminó. Ingresa nuevamente para continuar.', 401);
  }
  const headers = { 'Accept': 'application/json', 'X-Request-ID': idSolicitud() };
  if (datos !== undefined) headers['Content-Type'] = 'application/json';
  if (autenticar && estado.sesion?.token) headers.Authorization = `Bearer ${estado.sesion.token}`;
  const controlador = new AbortController();
  const tiempo = setTimeout(() => controlador.abort(), 20000);
  try {
    const respuesta = await fetch(ruta, { method: metodo, headers, body: datos === undefined ? undefined : JSON.stringify(datos), signal: controlador.signal, credentials: 'omit', cache: 'no-store' });
    const contenido = respuesta.headers.get('Content-Type')?.includes('application/json') ? await respuesta.json() : {};
    const solicitud = respuesta.headers.get('X-Request-ID') || contenido.solicitud_id || contenido.request_id || headers['X-Request-ID'];
    if (permitirError) return { ok: respuesta.ok, status: respuesta.status, datos: contenido, solicitud };
    if (!respuesta.ok) {
      let mensaje = contenido.mensaje || contenido.error || contenido.detalle || 'No pudimos completar la solicitud.';
      if (typeof mensaje !== 'string') mensaje = 'Revisa los datos e inténtalo nuevamente.';
      if (respuesta.status === 429) mensaje = `Has realizado varias solicitudes seguidas. Vuelve a intentarlo ${respuesta.headers.get('Retry-After') ? `en ${respuesta.headers.get('Retry-After')} segundos` : 'dentro de un momento'}.`;
      if (respuesta.status >= 500) mensaje = 'El servicio no está disponible en este momento. Espera unos segundos y vuelve a intentarlo.';
      if (respuesta.status === 401 && autenticar && estado.sesion) cerrarSesion('Tu sesión terminó. Ingresa nuevamente para continuar.');
      throw new ErrorAPI(mensaje, respuesta.status, contenido, solicitud, respuesta.headers.get('Retry-After'));
    }
    return contenido;
  } catch (error) {
    if (error instanceof ErrorAPI) throw error;
    throw new ErrorAPI(error.name === 'AbortError' ? 'La respuesta está tardando más de lo esperado. Vuelve a intentarlo.' : 'No pudimos conectar con Estante. Revisa la conexión y vuelve a intentarlo.');
  } finally { clearTimeout(tiempo); }
}
function notificar(mensaje, esError = false) {
  const aviso = document.createElement('div');
  aviso.className = `aviso${esError ? ' aviso-error' : ''}`;
  aviso.innerHTML = `${icono(esError ? 'alerta' : 'revisar')}<span>${escapar(mensaje)}</span><button type="button" aria-label="Cerrar aviso">${icono('cerrar')}</button>`;
  aviso.querySelector('button').addEventListener('click', () => aviso.remove());
  $('#avisos').append(aviso);
  setTimeout(() => aviso.remove(), esError ? 11000 : 6500);
}
function mostrarError(elemento, error) {
  if (!elemento) return;
  const campos = error.datos?.campos;
  const detalles = campos ? Object.values(campos).flat().map(detalle => `<li>${escapar(detalle)}</li>`).join('') : '';
  elemento.innerHTML = `${escapar(error.message)}${detalles ? `<ul>${detalles}</ul>` : ''}${error.requestId && error.status >= 500 ? `<br><small>Solicitud: ${escapar(error.requestId)}</small>` : ''}`;
  elemento.hidden = false;
  elemento.focus();
}
function guardarSesion(datos) {
  estado.sesion = { token: datos.token, usuario: datos.usuario, expira: Date.now() + Number(datos.expira_en || 3600) * 1000 };
  sessionStorage.setItem(claveSesion, JSON.stringify(estado.sesion));
}
function cerrarSesion(mensaje = '') {
  sessionStorage.removeItem(claveSesion); estado.sesion = null; estado.productos = []; estado.resumen = null; estado.carga++;
  if (dialogo.open) dialogo.close();
  mostrarAcceso('login', mensaje);
}
function mostrarAcceso(modo = 'login', mensaje = '', correo = '') {
  estado.modoAcceso = modo;
  const registrar = modo === 'registro';
  document.title = `${registrar ? 'Crear cuenta' : 'Iniciar sesión'} · Estante`;
  aplicacion.innerHTML = `<main class="acceso" id="contenido"><section class="acceso-historia" aria-label="Bienvenida a Estante"><div class="marca">${marca()}</div><div class="acceso-intro"><p class="eyebrow">Menos buscar. Más encontrar.</p><h1>Un lugar para<br>cada producto.</h1><p>Consulta lo que tienes, encuentra lo que necesitas y mantén tu catálogo en orden.</p></div><div class="estanteria" role="img" aria-label="Ilustración de un estante con libros, una planta y un organizador"><span class="libro"></span><span class="libro libro-2"></span><span class="libro libro-3"></span><span class="objeto-espiral"></span><span class="maceta"><span class="tallo"></span></span></div><div class="acceso-pie"><span>Tu espacio de trabajo, organizado.</span><span>Estante / 2026</span></div></section><section class="acceso-formulario"><div class="acceso-panel"><div class="marca">${marca()}</div><div class="eyebrow">${registrar ? 'Un nuevo espacio para ti' : 'Tu catálogo te espera'}</div><h2>${registrar ? 'Crea tu cuenta' : 'Qué bueno verte de nuevo'}</h2><p>${registrar ? 'Completa tus datos para empezar a consultar los productos de tu equipo.' : 'Ingresa tus datos para acceder a tu espacio de trabajo.'}</p>${mensaje ? `<div class="nota-acceso" role="status">${escapar(mensaje)}</div>` : ''}<form id="form-acceso"><div id="error-acceso" class="form-error" role="alert" tabindex="-1"></div>${registrar ? '<label class="campo"><span>Nombre completo</span><input name="nombre" autocomplete="name" required minlength="2" maxlength="100" placeholder="¿Cómo te llamas?"></label>' : ''}<label class="campo"><span>Correo electrónico</span><input name="correo" type="email" autocomplete="username" required maxlength="254" value="${escapar(correo)}" placeholder="tu.nombre@correo.com"></label><label class="campo"><span>Contraseña</span><span class="campo-con-icono"><input name="contrasena" type="password" autocomplete="${registrar ? 'new-password' : 'current-password'}" required ${registrar ? 'minlength="10"' : ''} maxlength="128" placeholder="${registrar ? 'Crea una contraseña segura' : 'Ingresa tu contraseña'}"><button type="button" class="btn-icono" data-action="ver-contrasena" aria-label="Mostrar contraseña" aria-pressed="false">${icono('ojo')}</button></span>${registrar ? '<small>Usa al menos 10 caracteres. Evita contraseñas comunes o compuestas solo por números.</small>' : ''}</label>${registrar ? '<label class="campo"><span>Confirmar contraseña</span><input name="confirmacion" type="password" autocomplete="new-password" required minlength="10" maxlength="128" placeholder="Vuelve a escribir tu contraseña"></label>' : ''}<button class="btn btn-primario" type="submit">${registrar ? 'Crear cuenta' : 'Iniciar sesión'}</button>${registrar ? '<p class="form-ayuda">Tu cuenta tendrá acceso de consulta. Una cuenta de administración se encarga de editar el catálogo.</p>' : ''}</form><div class="acceso-alternativa">${registrar ? '¿Ya tienes una cuenta?' : '¿Primera vez en Estante?'} <button class="enlace-boton" type="button" data-action="${registrar ? 'ir-login' : 'ir-registro'}">${registrar ? 'Inicia sesión' : 'Crea tu cuenta'}</button></div><p class="acceso-nota">${icono('candado')}<span>Tu sesión se mantiene en esta pestaña. Al cerrar sesión, se elimina el acceso guardado.</span></p></div></section></main>`;
}
function renderEscritorio() {
  const usuario = estado.sesion.usuario;
  const fecha = new Intl.DateTimeFormat('es-PE', { day: 'numeric', month: 'long' }).format(new Date());
  aplicacion.innerHTML = `<div class="escritorio"><button class="fondo-menu" data-action="cerrar-menu" aria-label="Cerrar menú"></button><aside class="barra-lateral" aria-label="Navegación principal"><a class="marca" href="#catalogo" aria-label="Estante, ir al catálogo">${marca()}</a><p class="etiqueta-menu">ESPACIO DE TRABAJO</p><nav class="navegacion"><a class="nav-item" href="#catalogo" data-vista="catalogo">${icono('catalogo')}Catálogo</a><a class="nav-item" href="#estado" data-vista="estado">${icono('actividad')}Estado de servicios</a><a class="nav-item" href="#cuenta" data-vista="cuenta">${icono('usuario')}Mi cuenta</a></nav><div class="barra-pie"><div class="barra-ayuda"><p>Todo en su lugar.</p><span>Una guía breve para aprovechar tu catálogo.</span><button data-action="ayuda">${icono('ayuda')}Cómo usar Estante</button></div><div class="usuario-barra"><span class="avatar">${escapar(iniciales(usuario.nombre))}</span><div class="usuario-datos"><strong>${escapar(usuario.nombre)}</strong><small>${nombreRol(usuario.rol)}</small></div><button class="btn-icono" data-action="salir" aria-label="Cerrar sesión" title="Cerrar sesión">${icono('salir')}</button></div></div></aside><div class="zona-trabajo"><header class="cabecera"><div class="cabecera-izquierda"><button class="btn-icono menu-movil" data-action="abrir-menu" aria-label="Abrir menú" aria-expanded="false">${icono('menu')}</button><div class="miga"><span>Espacio de trabajo</span>${icono('derecha')}<strong id="miga-actual">Catálogo</strong></div></div><div class="cabecera-derecha"><span class="fecha-cabecera">${escapar(fecha)}</span><span class="avatar" aria-label="${escapar(usuario.nombre)}">${escapar(iniciales(usuario.nombre))}</span></div></header><main class="cuerpo" id="contenido" tabindex="-1"></main></div></div>`;
  navegar(location.hash.slice(1));
}
function navegar(vista) {
  if (!estado.sesion) return;
  estado.vista = ['catalogo', 'estado', 'cuenta'].includes(vista) ? vista : 'catalogo';
  cerrarMenu();
  document.querySelectorAll('.nav-item').forEach(enlace => { const activo = enlace.dataset.vista === estado.vista; enlace.classList.toggle('activo', activo); activo ? enlace.setAttribute('aria-current', 'page') : enlace.removeAttribute('aria-current'); });
  const nombres = {catalogo:'Catálogo', estado:'Estado de servicios', cuenta:'Mi cuenta'};
  $('#miga-actual').textContent = nombres[estado.vista];
  document.title = `${nombres[estado.vista]} · Estante`;
  if (estado.vista === 'catalogo') { renderCatalogo(); cargarCatalogo(true); }
  else if (estado.vista === 'estado') { renderEstado(); cargarEstado(); }
  else renderCuenta();
}
function piePagina() { return '<footer class="pie-pagina"><span>Estante. Un catálogo en orden.</span><span>Precios expresados en soles peruanos.</span></footer>'; }
function renderCatalogo() {
  $('#contenido').innerHTML = `<div class="encabezado-pagina"><div><div class="eyebrow">Una vista de todo lo que tienes</div><h1>Catálogo de productos</h1><p>Encuentra, consulta y organiza cada detalle.</p></div><div class="acciones-cabecera"><button class="btn btn-exportar" data-action="exportar">${icono('descargar')}<span>Exportar</span></button>${esAdministrador() ? `<button class="btn btn-primario" data-action="nuevo">${icono('mas')}Nuevo producto</button>` : ''}</div></div><section class="estadisticas" id="estadisticas" aria-label="Resumen del catálogo">${renderEstadisticas()}</section><div class="categoria-tabs" id="categorias" aria-label="Filtrar por categoría">${renderCategorias()}</div><div class="filtros"><label class="buscador"><span class="sr-only">Buscar por nombre, código o descripción</span>${icono('buscar')}<input id="buscar" type="search" maxlength="120" value="${escapar(estado.filtros.buscar)}" placeholder="Buscar por nombre o código…" autocomplete="off"></label><select id="filtro-estado" class="filtro-select" aria-label="Filtrar por estado">${opciones({ '':'Todos los estados', activo:'Activos', inactivo:'Inactivos', stock_bajo:'Existencias bajas' }, estado.filtros.estado)}</select><select id="orden" class="filtro-select" aria-label="Ordenar productos">${opciones({ recientes:'Más recientes', nombre:'Nombre: A a Z', precio_asc:'Menor precio', precio_desc:'Mayor precio' }, estado.filtros.orden)}</select><div class="controles-vista" aria-label="Presentación del catálogo"><button class="btn-icono" data-action="vista-rejilla" aria-label="Vista de tarjetas" title="Vista de tarjetas" aria-pressed="${estado.presentacion === 'rejilla'}">${icono('catalogo')}</button><button class="btn-icono" data-action="vista-lista" aria-label="Vista de lista" title="Vista de lista" aria-pressed="${estado.presentacion === 'lista'}">${icono('lista')}</button></div></div><div id="resultados-meta" class="resultados-meta"></div><section id="resultados" aria-label="Productos" aria-busy="true"></section><div id="paginacion"></div>${piePagina()}`;
}
function opciones(items, seleccionado) { return Object.entries(items).map(([valor, nombre]) => `<option value="${escapar(valor)}" ${valor === seleccionado ? 'selected' : ''}>${escapar(nombre)}</option>`).join(''); }
function renderEstadisticas() {
  const r = estado.resumen;
  return [['Productos',r ? entero.format(r.total_productos) : '—','caja',''],['Activos',r ? entero.format(r.productos_activos) : '—','revisar',''],['Existencias bajas',r ? entero.format(r.stock_bajo) : '—','alerta',' estadistica-alerta'],['Valor del inventario',r ? precio(r.valor_inventario) : '—','moneda','']].map(([nombre, valor, ico, clase]) => `<div class="estadistica${clase}"><div><small>${nombre}</small><strong>${valor}</strong></div><span>${icono(ico)}</span></div>`).join('');
}
function renderCategorias() {
  const counts = new Map((estado.resumen?.categorias || []).map(c => [c.nombre,c.cantidad]));
  return ['',...estado.categorias].map(categoria => `<button type="button" class="tab-categoria" data-action="categoria" data-categoria="${escapar(categoria)}" aria-pressed="${estado.filtros.categoria === categoria}">${escapar(categoria || 'Todos los productos')}${(categoria ? counts.has(categoria) : !!estado.resumen) ? `<span>${entero.format(categoria ? counts.get(categoria) : estado.resumen.total_productos)}</span>` : ''}</button>`).join('');
}
function parametros(pagina = estado.pagina, porPagina = estado.porPagina, filtros = estado.filtros) {
  const params = new URLSearchParams({ pagina: String(pagina), por_pagina: String(porPagina), orden: filtros.orden });
  for (const campo of ['buscar','categoria','estado']) if (filtros[campo]) params.set(campo, filtros[campo]);
  return params;
}
async function cargarCatalogo(actualizarResumen = false) {
  const solicitud = ++estado.carga;
  if (!$('#resultados')) return;
  $('#resultados').setAttribute('aria-busy', 'true');
  $('#resultados').innerHTML = `<div class="rejilla-productos" aria-label="Cargando productos">${'<div class="skeleton" aria-hidden="true"></div>'.repeat(6)}</div>`;
  $('#paginacion').innerHTML = '';
  $('#resultados-meta').textContent = 'Cargando catálogo…';
  if (actualizarResumen) cargarResumen();
  try {
    const data = await api(`/api/catalogo/productos/?${parametros()}`);
    if (solicitud !== estado.carga || estado.vista !== 'catalogo' || !estado.sesion) return;
    estado.productos = data.resultados || []; estado.total = Number(data.total) || 0; estado.paginas = Math.max(1, Number(data.paginas) || 1); estado.pagina = Number(data.pagina) || 1;
    actualizarResultados();
  } catch (error) {
    if (solicitud !== estado.carga || estado.vista !== 'catalogo' || !estado.sesion) return;
    $('#resultados-meta').textContent = 'No se pudo cargar el catálogo';
    $('#resultados').innerHTML = `<div class="estado-vacio">${icono('alerta')}<h2>Intentémoslo otra vez</h2><p>${escapar(error.message)}</p><button class="btn" data-action="recargar-catalogo">${icono('recargar')}Volver a cargar</button>${error.requestId ? `<p class="solicitud">Solicitud: ${escapar(error.requestId)}</p>` : ''}</div>`;
  } finally {
    if (solicitud === estado.carga && $('#resultados')) $('#resultados').setAttribute('aria-busy', 'false');
  }
}
async function cargarResumen() {
  const version = ++solicitudResumen;
  const token = estado.sesion?.token;
  const [r, c] = await Promise.allSettled([api('/api/catalogo/resumen/'), api('/api/catalogo/categorias/')]);
  if (!estado.sesion || estado.sesion.token !== token || estado.vista !== 'catalogo' || version !== solicitudResumen) return;
  if (r.status === 'fulfilled') estado.resumen = r.value;
  if (c.status === 'fulfilled' && Array.isArray(c.value.categorias)) estado.categorias = c.value.categorias;
  $('#estadisticas').innerHTML = renderEstadisticas(); $('#categorias').innerHTML = renderCategorias();
  if (r.status === 'rejected') notificar('No se pudo actualizar el resumen. Puedes seguir consultando los productos.', true);
}

function estadoProducto(p) {
  if (p.estado === 'inactivo') return ['Inactivo','estado-inactivo'];
  if (Number(p.existencias) === 0) return ['Agotado','estado-agotado'];
  if (Number(p.existencias) <= Number(p.stock_minimo)) return ['Existencias bajas','estado-bajo'];
  return ['Disponible',''];
}
function etiquetaEstado(p) { const [texto, clase] = estadoProducto(p); return `<span class="estado ${clase}">${texto}</span>`; }
function arte(p, clase = '') { const color = Object.hasOwn(colores,p.color) ? p.color : 'salvia'; return p.imagen_url ? `<div class="arte-producto color-${color} ${clase}"><img src="${escapar(p.imagen_url)}" alt="${escapar(p.nombre)}" class="arte-imagen" loading="lazy" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'"><div class="arte-fallback" style="display:none">${ilustracion(p.icono)}</div></div>` : `<div class="arte-producto color-${color} ${clase}">${ilustracion(p.icono)}</div>`; }
function tarjeta(p) {
  const color = Object.hasOwn(colores,p.color) ? p.color : 'salvia';
  const contenidoArte = p.imagen_url ? `<img src="${escapar(p.imagen_url)}" alt="${escapar(p.nombre)}" class="arte-imagen" loading="lazy" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'"><div class="arte-fallback" style="display:none">${ilustracion(p.icono)}</div>` : ilustracion(p.icono);
  return `<article class="producto"><button class="arte-producto color-${color}" data-action="detalle" data-id="${p.id}" aria-label="Ver ${escapar(p.nombre)}">${contenidoArte}${p.estado === 'inactivo' ? '<span class="insignia-producto">Inactivo</span>' : ''}</button><div class="producto-info"><div class="producto-etiqueta"><span>${escapar(p.categoria)}</span><span>ESTANTE</span></div><button class="producto-nombre" data-action="detalle" data-id="${p.id}">${escapar(p.nombre)}</button><div class="producto-pie"><div><div class="precio">${precio(p.precio)}</div><div class="existencias">${entero.format(p.existencias)} ${Number(p.existencias) === 1 ? 'unidad' : 'unidades'}</div></div>${etiquetaEstado(p)}</div><div class="producto-cierre"><span class="codigo">${escapar(p.codigo)}</span><div class="producto-acciones"><button class="btn-icono" data-action="detalle" data-id="${p.id}" aria-label="Ver detalles de ${escapar(p.nombre)}" title="Ver detalles">${icono('ojo')}</button>${esAdministrador() ? `<button class="btn-icono" data-action="editar" data-id="${p.id}" aria-label="Editar ${escapar(p.nombre)}" title="Editar producto">${icono('editar')}</button>` : ''}</div></div></div></article>`;
}
function tablaProductos() {
  return `<div class="tabla-contenedor"><table class="tabla"><thead><tr><th scope="col">Producto</th><th scope="col">Categoría</th><th scope="col" class="alinear-derecha">Precio</th><th scope="col" class="alinear-derecha">Existencias</th><th scope="col">Estado</th><th scope="col"><span class="sr-only">Acciones</span></th></tr></thead><tbody>${estado.productos.map(p => `<tr><td><div class="mini-producto">${arte(p)}<div><button class="producto-nombre" data-action="detalle" data-id="${p.id}">${escapar(p.nombre)}</button><span class="codigo">${escapar(p.codigo)}</span></div></div></td><td>${escapar(p.categoria)}</td><td class="alinear-derecha">${precio(p.precio)}</td><td class="alinear-derecha">${entero.format(p.existencias)}</td><td>${etiquetaEstado(p)}</td><td><div class="tabla-acciones"><button class="btn-icono" data-action="detalle" data-id="${p.id}" aria-label="Ver ${escapar(p.nombre)}">${icono('ojo')}</button>${esAdministrador() ? `<button class="btn-icono" data-action="editar" data-id="${p.id}" aria-label="Editar ${escapar(p.nombre)}">${icono('editar')}</button>` : ''}</div></td></tr>`).join('')}</tbody></table></div>`;
}
function actualizarResultados() {
  if (!$('#resultados')) return;
  const tieneFiltros = !!(estado.filtros.buscar || estado.filtros.categoria || estado.filtros.estado);
  $('#resultados-meta').innerHTML = `<span>${entero.format(estado.total)} ${estado.total === 1 ? 'producto encontrado' : 'productos encontrados'}</span>${tieneFiltros ? '<button type="button" class="enlace-boton" data-action="limpiar-filtros">Limpiar filtros</button>' : '<span>Información actualizada del catálogo</span>'}`;
  if (!estado.productos.length) {
    $('#resultados').innerHTML = `<div class="estado-vacio">${icono('buscar')}<h2>${tieneFiltros ? 'No encontramos coincidencias' : 'El catálogo está listo para empezar'}</h2><p>${tieneFiltros ? 'Prueba con otro nombre o código, o elimina algunos filtros para ver más productos.' : 'Cuando se registre el primer producto, aparecerá aquí junto con sus datos y existencias.'}</p>${tieneFiltros ? '<button class="btn" data-action="limpiar-filtros">Ver todos los productos</button>' : esAdministrador() ? `<button class="btn btn-primario" data-action="nuevo">${icono('mas')}Crear primer producto</button>` : ''}</div>`;
  } else $('#resultados').innerHTML = estado.presentacion === 'rejilla' ? `<div class="rejilla-productos">${estado.productos.map(tarjeta).join('')}</div>` : tablaProductos();
  $('#paginacion').innerHTML = estado.total ? `<div class="paginacion"><span>Mostrando ${(estado.pagina-1)*estado.porPagina+1}–${Math.min(estado.pagina*estado.porPagina,estado.total)} de ${entero.format(estado.total)} productos</span><div class="paginacion-botones"><button class="btn-icono" data-action="anterior" aria-label="Página anterior" ${estado.pagina<=1?'disabled':''}>${icono('izquierda')}</button><span class="numero-pagina" aria-label="Página actual">${estado.pagina}</span><span>de ${estado.paginas}</span><button class="btn-icono" data-action="siguiente" aria-label="Página siguiente" ${estado.pagina>=estado.paginas?'disabled':''}>${icono('derecha')}</button></div></div>` : '';
}
function cabeceraDialogo(titulo, subtitulo) { return `<div class="dialogo-cabecera"><div>${subtitulo ? `<p class="eyebrow">${escapar(subtitulo)}</p>` : ''}<h2 id="titulo-dialogo">${escapar(titulo)}</h2></div><button type="button" class="btn-icono" data-action="cerrar-dialogo" aria-label="Cerrar ventana">${icono('cerrar')}</button></div>`; }
function abrirDialogo(html, clase = '') {
  focoAnterior = dialogo.open ? focoAnterior : document.activeElement;
  dialogo.className = clase; dialogo.innerHTML = html;
  if (!dialogo.open) dialogo.showModal();
  dialogo.scrollTop = 0;
  requestAnimationFrame(() => { const campo = dialogo.querySelector('[autofocus]'); if(campo) campo.focus(); });
}
async function verDetalle(id) {
  abrirDialogo(`${cabeceraDialogo('Detalle del producto','Catálogo')}<div class="dialogo-cuerpo"><p class="muted">Cargando información…</p></div>`);
  dialogo.dataset.tipo = 'detalle';
  try {
    const p = await api(`/api/catalogo/productos/${id}/`);
    if (!dialogo.open || dialogo.dataset.tipo !== 'detalle') return;
    estado.seleccionado = p;
    const fecha = valor => valor ? new Intl.DateTimeFormat('es-PE', {day:'numeric',month:'short',year:'numeric'}).format(new Date(valor)) : 'Sin registro';
    abrirDialogo(`${cabeceraDialogo('Detalle del producto',p.codigo)}<div class="dialogo-cuerpo"><div class="detalle-layout">${arte(p)}<div class="detalle-info"><p class="eyebrow">${escapar(p.categoria)}</p><h3>${escapar(p.nombre)}</h3>${etiquetaEstado(p)}<div class="precio">${precio(p.precio)}</div><p class="descripcion">${escapar(p.descripcion || 'Este producto aún no tiene una descripción.')}</p></div></div><dl class="detalle-datos"><div class="dato"><dt>Existencias disponibles</dt><dd>${entero.format(p.existencias)} unidades</dd></div><div class="dato"><dt>Existencias mínimas</dt><dd>${entero.format(p.stock_minimo)} unidades</dd></div><div class="dato"><dt>Fecha de registro</dt><dd>${escapar(fecha(p.creado_en))}</dd></div><div class="dato"><dt>Última actualización</dt><dd>${escapar(fecha(p.actualizado_en))}</dd></div></dl></div><div class="dialogo-pie">${esAdministrador() ? `<button class="btn btn-peligro" data-action="eliminar" data-id="${p.id}">${icono('eliminar')}Eliminar</button><button class="btn btn-primario" data-action="editar" data-id="${p.id}">${icono('editar')}Editar producto</button>` : '<button class="btn" data-action="cerrar-dialogo">Cerrar detalle</button>'}</div>`);
  } catch(error) { if(dialogo.open) abrirDialogo(`${cabeceraDialogo('No se pudo abrir el producto','Catálogo')}<div class="dialogo-cuerpo"><div class="form-error">${escapar(error.message)}</div></div>`); }
}
async function editarProducto(id) {
  if (!esAdministrador()) return;
  let p = null;
  if (id) {
    try { p = await api(`/api/catalogo/productos/${id}/`); }
    catch(error) { notificar(error.message,true); return; }
  }
  estado.seleccionado = p; dialogo.dataset.tipo = 'editor';
  const valores = p || { nombre:'', codigo:'', descripcion:'', categoria:estado.categorias[0], precio:'', existencias:0, stock_minimo:5, estado:'activo', color:'salvia', icono:'cuaderno' };
  abrirDialogo(`${cabeceraDialogo(p ? 'Editar producto' : 'Nuevo producto',p ? p.codigo : 'Un nuevo lugar en tu catálogo')}<form id="form-producto" data-id="${p ? p.id : ''}"><div class="dialogo-cuerpo"><div id="error-producto" class="form-error" role="alert" tabindex="-1"></div><div class="form-rejilla"><label class="campo campo-completo"><span>Nombre del producto</span><input name="nombre" required maxlength="120" minlength="2" value="${escapar(valores.nombre)}" placeholder="Ej. Cuaderno de tapa dura" autofocus></label><label class="campo"><span>Código</span><input name="codigo" required minlength="2" maxlength="32" pattern="[A-Za-z0-9_-]{2,32}" title="Usa entre 2 y 32 letras, números, guiones o guiones bajos." value="${escapar(valores.codigo)}" placeholder="Ej. PAP-013"><small>Usa un código único para identificarlo.</small></label><label class="campo"><span>Categoría</span><select name="categoria" required>${opciones(Object.fromEntries(estado.categorias.map(c=>[c,c])),valores.categoria)}</select></label><label class="campo"><span>Precio en soles</span><input name="precio" type="number" min="0" max="99999999.99" step="0.01" inputmode="decimal" required value="${escapar(valores.precio)}" placeholder="0.00"></label><label class="campo"><span>Estado del producto</span><select name="estado">${opciones({activo:'Activo',inactivo:'Inactivo'},valores.estado)}</select></label><label class="campo"><span>Existencias</span><input name="existencias" type="number" min="0" max="1000000" step="1" inputmode="numeric" required value="${escapar(valores.existencias)}"></label><label class="campo"><span>Existencias mínimas</span><input name="stock_minimo" type="number" min="0" max="1000000" step="1" inputmode="numeric" required value="${escapar(valores.stock_minimo)}"><small>Se avisa al llegar a esta cantidad o menos.</small></label><label class="campo campo-completo"><span>Descripción</span><textarea name="descripcion" maxlength="1200" placeholder="Materiales, características o detalles útiles…">${escapar(valores.descripcion)}</textarea></label><label class="campo"><span>Ilustración</span><select name="icono">${opciones(ilustraciones,valores.icono)}</select></label><label class="campo"><span>Color de la ilustración</span><select name="color">${opciones(colores,valores.color)}</select></label></div></div><div class="dialogo-pie"><button class="btn" type="button" data-action="cerrar-dialogo">Cancelar</button><button class="btn btn-primario" type="submit">${p ? 'Guardar cambios' : 'Crear producto'}</button></div></form>`);
}
function confirmarEliminar(id) {
  const p = estado.seleccionado?.id === Number(id) ? estado.seleccionado : estado.productos.find(item => item.id === Number(id));
  if (!p || !esAdministrador()) return;
  dialogo.dataset.tipo = 'eliminar';
  abrirDialogo(`${cabeceraDialogo('¿Eliminar este producto?','Administrar catálogo')}<div class="dialogo-cuerpo"><p class="pregunta-eliminar">El producto <span class="eliminar-nombre">${escapar(p.nombre)}</span> se quitará del catálogo. Esta acción no se puede deshacer.</p><p class="form-ayuda">Si solo quieres ocultarlo temporalmente, puedes cambiar su estado a inactivo.</p><div id="error-eliminar" class="form-error" role="alert" tabindex="-1"></div></div><div class="dialogo-pie"><button class="btn" data-action="cerrar-dialogo">Conservar producto</button><button class="btn btn-peligro" data-action="confirmar-eliminar" data-id="${p.id}">Sí, eliminar</button></div>`,'dialogo-pequeno');
}
function renderCuenta() {
  const u = estado.sesion.usuario;
  $('#contenido').innerHTML = `<div class="encabezado-pagina"><div><div class="eyebrow">Tu espacio personal</div><h1>Mi cuenta</h1><p>Consulta tus datos y administra tu contraseña.</p></div></div><div class="cuenta-layout"><section class="panel cuenta-tarjeta" aria-label="Datos de tu cuenta"><span class="avatar">${escapar(iniciales(u.nombre))}</span><h2>${escapar(u.nombre)}</h2><p>${escapar(u.correo)}</p><span class="rol-cuenta">Acceso de ${nombreRol(u.rol).toLowerCase()}</span><p class="permisos-cuenta">${esAdministrador() ? 'Puedes crear, editar y eliminar productos, consultar el catálogo y exportar sus datos.' : 'Puedes consultar los productos, filtrar el catálogo y exportar sus datos. Los cambios de productos están a cargo de administración.'}</p></section><section class="panel"><div class="panel-cabecera"><h2>Cambiar contraseña</h2><p>Al actualizarla, tendrás que iniciar sesión nuevamente.</p></div><div class="panel-cuerpo"><form id="form-contrasena"><div id="error-contrasena" class="form-error" role="alert" tabindex="-1"></div><label class="campo"><span>Contraseña actual</span><input name="contrasena_actual" type="password" autocomplete="current-password" required maxlength="128"></label><label class="campo"><span>Nueva contraseña</span><input name="nueva_contrasena" type="password" autocomplete="new-password" required minlength="10" maxlength="128"><small>Usa al menos 10 caracteres. Evita contraseñas comunes o compuestas solo por números.</small></label><label class="campo"><span>Confirmar nueva contraseña</span><input name="confirmacion" type="password" autocomplete="new-password" required minlength="10" maxlength="128"></label><button class="btn btn-primario" type="submit">${icono('candado')}Actualizar contraseña</button></form></div></section></div>${piePagina()}`;
}
function renderEstado() {
  $('#contenido').innerHTML = `<div class="encabezado-pagina"><div><div class="eyebrow">Una mirada al funcionamiento</div><h1>Estado de servicios</h1><p>Comprueba la disponibilidad de los servicios de Estante.</p></div><button class="btn" data-action="recargar-estado">${icono('recargar')}Actualizar estado</button></div><div id="estado-resumen" class="estado-encabezado"><span class="spinner"></span><span>Consultando los servicios…</span></div><div class="estado-rejilla" id="estado-servicios"></div><section class="panel estado-notas"><h2>Qué muestra esta pantalla</h2><p>Autenticación comprueba su conexión a la base de datos. Catálogo comprueba su base de datos y la comunicación con Autenticación. Cada resultado corresponde a una consulta real; usa «Actualizar estado» para repetirla.</p><p class="nota-consulta">Si Autenticación no está disponible, una sesión vigente puede seguir consultando productos. El acceso de nuevos usuarios y los cambios del catálogo necesitan que ambos servicios estén disponibles.</p></section>${piePagina()}`;
}
async function cargarEstado() {
  const boton = $('[data-action="recargar-estado"]');
  if (boton) boton.disabled = true;
  const resultados = await Promise.all([{nombre:'Autenticación',descripcion:'Acceso y cuentas de usuarios',ruta:'/estado/auth/',icono:'candado'},{nombre:'Catálogo',descripcion:'Productos y existencias',ruta:'/estado/catalogo/',icono:'caja'}].map(async servicio => {
    const inicio = performance.now();
    try { const respuesta = await api(servicio.ruta,{autenticar:false,permitirError:true}); return {...servicio,...respuesta,duracion:Math.round(performance.now()-inicio)}; }
    catch(error) { return {...servicio,ok:false,status:0,datos:{},error:error.message,duracion:Math.round(performance.now()-inicio)}; }
  }));
  if (estado.vista !== 'estado' || !$('#estado-servicios')) return;
  const bien = resultados.every(r=>r.ok);
  const hora = new Intl.DateTimeFormat('es-PE',{hour:'2-digit',minute:'2-digit',second:'2-digit'}).format(new Date());
  $('#estado-resumen').innerHTML = `${icono(bien?'revisar':'alerta')}<div><strong>${bien?'Todos los servicios están disponibles':'Hay un servicio que necesita atención'}</strong><br><span>Última consulta: ${escapar(hora)}</span></div>`;
  const nombresChecks = {base_de_datos:'Base de datos',autenticacion:'Comunicación con Autenticación'};
  $('#estado-servicios').innerHTML = resultados.map(r=>`<section class="panel servicio"><div class="servicio-titulo">${icono(r.icono)}<div><h2>${r.nombre}</h2><p>${r.descripcion}</p></div><span class="estado ${r.ok?'':'estado-agotado'}">${r.ok?'Disponible':'No disponible'}</span></div><dl class="comprobaciones">${Object.entries(r.datos.comprobaciones || {}).map(([clave,valor])=>`<div class="comprobacion"><dt>${escapar(nombresChecks[clave] || clave)}</dt><dd class="${valor==='disponible'?'':'fallo'}">${valor==='disponible'?icono('revisar'):''}${valor==='disponible'?'Conectada':'Sin conexión'}</dd></div>`).join('')}<div class="comprobacion"><dt>Tiempo de respuesta</dt><dd>${entero.format(r.duracion)} ms</dd></div><div class="comprobacion"><dt>Respuesta del servicio</dt><dd>${r.status ? `HTTP ${r.status}` : 'Sin respuesta'}</dd></div></dl>${r.error?`<p class="form-ayuda">${escapar(r.error)}</p>`:''}${r.solicitud?`<p class="servicio-solicitud">Solicitud: ${escapar(r.solicitud)}</p>`:''}</section>`).join('');
  if(boton) boton.disabled = false;
}
function mostrarAyuda() {
  abrirDialogo(`${cabeceraDialogo('Cómo usar Estante','Tu catálogo, paso a paso')}<div class="dialogo-cuerpo"><ol class="ayuda-pasos"><li><strong>Encuentra un producto</strong>Busca por nombre, código o descripción. Combina la búsqueda con una categoría o con el estado de las existencias.</li><li><strong>Consulta sus detalles</strong>Selecciona un producto para ver su descripción, precio y existencias. Puedes alternar entre tarjetas y lista.</li><li><strong>Mantén el catálogo al día</strong>Con una cuenta de administración, usa «Nuevo producto» o «Editar producto». La alerta de existencias aparece al llegar al mínimo indicado.</li><li><strong>Lleva los datos contigo</strong>«Exportar» descarga un archivo CSV con todos los productos que coinciden con tus filtros, aunque ocupen varias páginas.</li><li><strong>Revisa tu acceso</strong>En «Mi cuenta» puedes cambiar tu contraseña. Cierra sesión cuando termines de trabajar en un equipo compartido.</li></ol></div><div class="dialogo-pie"><button class="btn btn-primario" data-action="cerrar-dialogo">Entendido</button></div>`);
}
async function exportarCatalogo(boton) {
  const original = boton.innerHTML; boton.disabled = true; boton.innerHTML = '<span class="spinner"></span><span>Exportando…</span>';
  try {
    const filtrosExportados = { ...estado.filtros };
    const productos = []; let pagina = 1; let paginas = 1;
    do { const data = await api(`/api/catalogo/productos/?${parametros(pagina,100,filtrosExportados)}`); productos.push(...data.resultados); paginas = Number(data.paginas) || 1; pagina++; if (paginas>100) throw new Error('La exportación supera 10 000 productos. Reduce el catálogo con un filtro.'); } while (pagina<=paginas);
    const celda = valor => { let texto=String(valor??''); if(/^[\s]*[=+\-@]|^[\t\r\n]/u.test(texto)) texto=`'${texto}`; return `"${texto.replace(/"/g,'""')}"`; };
    const filas=[['Código','Nombre','Categoría','Descripción','Precio (S/)','Existencias','Existencias mínimas','Estado'],...productos.map(p=>[p.codigo,p.nombre,p.categoria,p.descripcion,p.precio,p.existencias,p.stock_minimo,p.estado==='activo'?'Activo':'Inactivo'])];
    const blob=new Blob(['\uFEFF'+filas.map(f=>f.map(celda).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8;'});
    const url=URL.createObjectURL(blob); const enlace=document.createElement('a'); enlace.href=url; enlace.download=`catalogo-estante-${new Date().toISOString().slice(0,10)}.csv`; document.body.append(enlace); enlace.click(); enlace.remove(); setTimeout(()=>URL.revokeObjectURL(url),1000);
    notificar(`Se exportaron ${productos.length} productos con los filtros actuales.`);
  } catch(error) { notificar(error.message,true); }
  finally { boton.innerHTML=original; boton.disabled=false; }
}
function cerrarMenu() { $('.escritorio')?.classList.remove('menu-abierto'); $('[data-action="abrir-menu"]')?.setAttribute('aria-expanded','false'); }
function resetearFiltros() { estado.filtros={buscar:'',categoria:'',estado:'',orden:'recientes'}; estado.pagina=1; renderCatalogo(); cargarCatalogo(); }

// Delegación de eventos: los datos del servidor siempre se insertan escapados.
document.addEventListener('click',async evento=>{
  const boton=evento.target.closest('[data-action]'); if(!boton || boton.disabled)return;
  const accion=boton.dataset.action; const id=boton.dataset.id;
  if(accion==='ir-registro')mostrarAcceso('registro');
  else if(accion==='ir-login')mostrarAcceso('login');
  else if(accion==='ver-contrasena'){ const input=boton.parentElement.querySelector('input'); const visible=input.type==='password'; input.type=visible?'text':'password'; boton.setAttribute('aria-pressed',String(visible)); boton.setAttribute('aria-label',visible?'Ocultar contraseña':'Mostrar contraseña'); }
  else if(accion==='salir')cerrarSesion();
  else if(accion==='abrir-menu'){ $('.escritorio').classList.add('menu-abierto'); boton.setAttribute('aria-expanded','true'); }
  else if(accion==='cerrar-menu')cerrarMenu();
  else if(accion==='ayuda')mostrarAyuda();
  else if(accion==='categoria'){ estado.filtros.categoria=boton.dataset.categoria; estado.pagina=1; $('#categorias').innerHTML=renderCategorias(); cargarCatalogo(); }
  else if(accion==='vista-rejilla'||accion==='vista-lista'){ estado.presentacion=accion==='vista-rejilla'?'rejilla':'lista'; document.querySelectorAll('.controles-vista button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.action===accion))); actualizarResultados(); }
  else if(accion==='limpiar-filtros')resetearFiltros();
  else if(accion==='recargar-catalogo')cargarCatalogo(true);
  else if(accion==='anterior'||accion==='siguiente'){ estado.pagina+=accion==='anterior'?-1:1; cargarCatalogo(); $('#categorias')?.scrollIntoView({behavior:'smooth',block:'start'}); }
  else if(accion==='detalle')verDetalle(id);
  else if(accion==='nuevo')editarProducto();
  else if(accion==='editar')editarProducto(id);
  else if(accion==='eliminar')confirmarEliminar(id);
  else if(accion==='cerrar-dialogo')dialogo.close();
  else if(accion==='recargar-estado')cargarEstado();
  else if(accion==='exportar')exportarCatalogo(boton);
  else if(accion==='confirmar-eliminar'){
    boton.disabled=true;
    try{ await api(`/api/catalogo/productos/${id}/`,{metodo:'DELETE'}); dialogo.close(); notificar('Producto eliminado del catálogo.'); if(estado.productos.length===1 && estado.pagina>1)estado.pagina--; cargarCatalogo(true); }
    catch(error){ mostrarError($('#error-eliminar'),error); boton.disabled=false; }
  }
});
document.addEventListener('input',evento=>{
  if(evento.target.id==='buscar'){ clearTimeout(temporizadorBusqueda); estado.filtros.buscar=evento.target.value; estado.pagina=1; temporizadorBusqueda=setTimeout(()=>cargarCatalogo(),330); }
});
document.addEventListener('change',evento=>{
  if(evento.target.id==='filtro-estado'){ estado.filtros.estado=evento.target.value; estado.pagina=1; cargarCatalogo(); }
  if(evento.target.id==='orden'){ estado.filtros.orden=evento.target.value; estado.pagina=1; cargarCatalogo(); }
});
document.addEventListener('submit',async evento=>{
  const formulario=evento.target;
  if(!['form-acceso','form-producto','form-contrasena'].includes(formulario.id))return;
  evento.preventDefault();
  const datos=Object.fromEntries(new FormData(formulario));
  const boton=formulario.querySelector('[type="submit"]'); const original=boton.innerHTML;
  const errorElemento=formulario.querySelector('.form-error'); errorElemento.innerHTML='';
  if(datos.confirmacion!==undefined && datos.confirmacion!==(datos.nueva_contrasena || datos.contrasena)){ mostrarError(errorElemento,new Error('Las contraseñas no coinciden. Revísalas e inténtalo nuevamente.')); return; }
  boton.disabled=true; boton.innerHTML='<span class="spinner"></span>Guardando…';
  try{
    if(formulario.id==='form-acceso'){
      if(estado.modoAcceso==='registro'){
        await api('/api/auth/registro/',{metodo:'POST',datos:{nombre:datos.nombre.trim(),correo:datos.correo.trim(),contrasena:datos.contrasena},autenticar:false});
        mostrarAcceso('login','Tu cuenta está creada. Inicia sesión para consultar el catálogo.',datos.correo.trim());
      }else{
        boton.innerHTML='<span class="spinner"></span>Ingresando…';
        const respuesta=await api('/api/auth/login/',{metodo:'POST',datos:{correo:datos.correo.trim(),contrasena:datos.contrasena},autenticar:false}); guardarSesion(respuesta); renderEscritorio();
      }
    }else if(formulario.id==='form-producto'){
      const id=formulario.dataset.id;
      const producto={...datos,nombre:datos.nombre.trim(),codigo:datos.codigo.trim(),descripcion:datos.descripcion.trim(),precio:Number(datos.precio).toFixed(2),existencias:Number(datos.existencias),stock_minimo:Number(datos.stock_minimo)};
      await api(`/api/catalogo/productos/${id?`${id}/`:''}`,{metodo:id?'PATCH':'POST',datos:producto});
      dialogo.close(); notificar(id?'Los cambios del producto se guardaron.':'Producto creado correctamente.'); if(!id)estado.pagina=1; cargarCatalogo(true);
    }else{
      await api('/api/auth/cambiar-contrasena/',{metodo:'POST',datos:{contrasena_actual:datos.contrasena_actual,nueva_contrasena:datos.nueva_contrasena}});
      cerrarSesion('Tu contraseña fue actualizada. Inicia sesión con la nueva contraseña.');
    }
  }catch(error){ mostrarError(errorElemento,error); }
  finally{ boton.disabled=false; boton.innerHTML=original; }
});
dialogo.addEventListener('click',evento=>{if(evento.target===dialogo){ const rect=dialogo.getBoundingClientRect(); if(evento.clientX<rect.left||evento.clientX>rect.right||evento.clientY<rect.top||evento.clientY>rect.bottom)dialogo.close(); }});
dialogo.addEventListener('close',()=>{dialogo.dataset.tipo=''; if(focoAnterior?.isConnected)focoAnterior.focus();});
document.addEventListener('keydown',evento=>{if(evento.key==='Escape')cerrarMenu();});
window.addEventListener('hashchange',()=>{if(estado.sesion)navegar(location.hash.slice(1));});

async function iniciar(){
  try{const guardada=JSON.parse(sessionStorage.getItem(claveSesion)||'null'); if(guardada?.token && guardada.usuario?.correo && guardada.expira>Date.now())estado.sesion=guardada; else sessionStorage.removeItem(claveSesion);}catch{sessionStorage.removeItem(claveSesion);}
  if(!estado.sesion){mostrarAcceso();return;}
  renderEscritorio();
  try{const data=await api('/api/auth/perfil/'); if(estado.sesion){const anterior=estado.sesion.usuario.rol;estado.sesion.usuario=data.usuario;sessionStorage.setItem(claveSesion,JSON.stringify(estado.sesion));if(anterior!==data.usuario.rol)renderEscritorio();}}
  catch(error){if(estado.sesion)notificar('No se pudo verificar tu perfil. Puedes consultar el catálogo mientras tu sesión siga vigente.',true);}
}
iniciar();
