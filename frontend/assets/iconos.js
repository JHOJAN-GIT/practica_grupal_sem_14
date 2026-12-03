const trazos = {
  estante:'<path d="M5 6v14h14V6M3 13h18M8 4v6m4-7v7m4-5v5"/>',
  catalogo:'<rect x="3" y="3" width="7" height="7" rx="1.3"/><rect x="14" y="3" width="7" height="7" rx="1.3"/><rect x="3" y="14" width="7" height="7" rx="1.3"/><rect x="14" y="14" width="7" height="7" rx="1.3"/>',
  actividad:'<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  usuario:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
  salir:'<path d="M10 4H4v16h6m5-12 4 4-4 4m-6-4h10"/>',
  buscar:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  mas:'<path d="M12 5v14M5 12h14"/>',
  descargar:'<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5"/>',
  lista:'<path d="M9 5h12M9 12h12M9 19h12"/><circle cx="4" cy="5" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="19" r="1"/>',
  caja:'<path d="m3 7 9-4 9 4v10l-9 4-9-4V7Zm0 0 9 4 9-4M12 11v10M7 5l10 5"/>',
  revisar:'<path d="m9 11 2 2 4-4"/><circle cx="12" cy="12" r="9"/>',
  alerta:'<path d="m12 3 10 18H2L12 3Zm0 6v5m0 3v.01"/>',
  moneda:'<circle cx="12" cy="12" r="9"/><path d="M15 8h-4a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H9m3-10v12"/>',
  cerrar:'<path d="m6 6 12 12M6 18 18 6"/>',
  editar:'<path d="m14 5 5 5M4 20l5-1L20 8a3.5 3.5 0 0 0-5-5L4 14l-1 7Z"/>',
  eliminar:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  candado:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
  ojo:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
  ayuda:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5m0 3v.01"/>',
  recargar:'<path d="M20 7V3m0 4h-4M4 17v4m0-4h4M4 9a8 8 0 0 1 14-5l2 3M4 17l2 3a8 8 0 0 0 14-5"/>',
  servidor:'<rect x="3" y="3" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/><path d="M7 6.5h.01M7 17.5h.01M11 6.5h6M11 17.5h6"/>',
  correo:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 6 9 7 9-7"/>',
  izquierda:'<path d="m14 6-6 6 6 6"/>',
  derecha:'<path d="m10 6 6 6-6 6"/>',
  reloj:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
};
export function icono(nombre, clase='') {
  return `<svg class="icono ${clase}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${trazos[nombre] || trazos.caja}</svg>`;
}
const dibujos={
  cuaderno:'<rect x="52" y="26" width="80" height="104" rx="7" fill="var(--producto)"/><path d="M65 26v104" stroke="var(--producto-oscuro)" stroke-width="3"/><rect x="79" y="50" width="39" height="27" rx="2" fill="#fff" opacity=".76"/><path d="M87 60h23m-23 7h15" stroke="var(--producto-oscuro)" stroke-width="2"/><path d="M58 38h12m-12 16h12m-12 16h12m-12 16h12m-12 16h12m-12 16h12" stroke="#fff" stroke-width="3"/>',
  mochila:'<path d="M76 34v-5a15 15 0 0 1 30 0v5" fill="none" stroke="var(--producto-oscuro)" stroke-width="5"/><path d="M51 66c0-25 12-37 40-37s40 12 40 37v58a9 9 0 0 1-9 9H60a9 9 0 0 1-9-9Z" fill="var(--producto)"/><rect x="65" y="83" width="52" height="36" rx="9" fill="var(--producto-oscuro)"/><path d="M65 94h52m-39-39h26" stroke="#fff" opacity=".65" stroke-width="3"/><rect x="82" y="50" width="18" height="13" rx="2" fill="#fff" opacity=".8"/>',
  lampara:'<path d="M58 131h70M95 126V84l26-34-30-23" stroke="var(--producto-oscuro)" stroke-width="8" stroke-linecap="round" fill="none"/><path d="m87 21-28 23 34 25 11-34Z" fill="var(--producto)"/><path d="m59 44 34 25" stroke="#fff" opacity=".5" stroke-width="4"/><circle cx="121" cy="50" r="7" fill="var(--producto)"/><path d="M70 131h45l-7-10H77Z" fill="var(--producto)"/>',
  audifonos:'<path d="M51 85V71a40 40 0 0 1 80 0v14" stroke="var(--producto-oscuro)" stroke-width="11" fill="none"/><path d="M58 63a34 34 0 0 1 66 0" stroke="var(--producto)" stroke-width="7" fill="none"/><rect x="43" y="73" width="26" height="47" rx="12" fill="var(--producto)"/><rect x="114" y="73" width="26" height="47" rx="12" fill="var(--producto)"/><rect x="61" y="78" width="10" height="37" rx="5" fill="var(--producto-oscuro)"/><rect x="111" y="78" width="10" height="37" rx="5" fill="var(--producto-oscuro)"/>',
  botella:'<rect x="76" y="17" width="30" height="17" rx="4" fill="var(--producto-oscuro)"/><path d="M74 33h34v13l8 14v65a10 10 0 0 1-10 10H76a10 10 0 0 1-10-10V60l8-14Z" fill="var(--producto)"/><path d="M78 64v51" stroke="#fff" opacity=".35" stroke-width="5" stroke-linecap="round"/><path d="M66 83h50" stroke="var(--producto-oscuro)" opacity=".3" stroke-width="2"/>',
  teclado:'<rect x="20" y="48" width="144" height="66" rx="10" fill="var(--producto-oscuro)"/><rect x="20" y="44" width="144" height="64" rx="8" fill="var(--producto)"/><g fill="#fff" opacity=".7"><path d="M31 55h10v10H31Zm16 0h10v10H47Zm16 0h10v10H63Zm16 0h10v10H79Zm16 0h10v10H95Zm16 0h10v10h-10Zm16 0h10v10h-10Zm16 0h10v10h-10ZM31 71h15v10H31Zm21 0h10v10H52Zm16 0h10v10H68Zm16 0h10v10H84Zm16 0h10v10h-10Zm16 0h10v10h-10Zm16 0h21v10h-21ZM31 87h18v10H31Zm25 0h63v10H56Zm70 0h27v10h-27Z"/></g>',
  organizador:'<path d="M39 58h107v73H39Z" fill="var(--producto)"/><path d="M51 58V28h30v30m17 0V39h28v19" fill="var(--producto-oscuro)"/><path d="M58 28v30m11-30v30m36-19v19m11-19v19" stroke="#fff" opacity=".5" stroke-width="2"/><rect x="53" y="73" width="79" height="41" rx="3" fill="#fff" opacity=".4"/><path d="M85 87h17" stroke="var(--producto-oscuro)" stroke-width="3" stroke-linecap="round"/>',
  lapiz:'<g transform="rotate(23 90 80)"><path d="M62 30h16v87l-8 19-8-19Z" fill="var(--producto)"/><path d="m62 117 8 19 8-19Z" fill="#d8b38e"/><path d="m67 129 3 7 3-7Z" fill="var(--producto-oscuro)"/><path d="M62 24a8 8 0 0 1 16 0v11H62Z" fill="var(--producto-oscuro)"/><path d="M104 22h16v87l-8 19-8-19Z" fill="var(--producto-oscuro)"/><path d="m104 109 8 19 8-19Z" fill="#d8b38e"/><path d="m109 121 3 7 3-7Z" fill="var(--producto)"/><path d="M104 16a8 8 0 0 1 16 0v11h-16Z" fill="var(--producto)"/></g>',
};
export function ilustracion(nombre) {
  return `<svg class="ilustracion" viewBox="0 0 184 156" fill="none" aria-hidden="true"><ellipse cx="92" cy="139" rx="51" ry="5" fill="var(--producto-oscuro)" opacity=".1"/>${dibujos[nombre] || dibujos.organizador}</svg>`;
}
