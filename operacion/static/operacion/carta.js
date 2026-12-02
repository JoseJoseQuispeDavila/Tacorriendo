const bolsa = document.querySelector('#bolsa');
const productos = [...document.querySelectorAll('.producto')];
const catalogo = new Map(productos.filter(p => p.querySelector('.agregar')).map(p => [
  p.dataset.id, {nombre: p.querySelector('h3').textContent, centimos: Math.round(Number(p.dataset.precio) * 100)}
]));
const clave = 'tacorriendo:seleccion:' + location.pathname;
let cantidades = new Map();
try {
  const guardado = JSON.parse(sessionStorage.getItem(clave) || '[]');
  cantidades = new Map(guardado.filter(([id, n]) => catalogo.has(id) && Number.isInteger(n) && n > 0 && n <= 99));
} catch { /* La carta también funciona sin almacenamiento. */ }
const moneda = n => 'S/ ' + (n / 100).toFixed(2);
const confirmar = document.querySelector('#confirmar');
const ruta = confirmar.href;
const aviso = document.querySelector('#aviso');
let temporizador;

function ajustar(id, cambio) {
  const n = Math.min(99, Math.max(0, (cantidades.get(id) || 0) + cambio));
  if (n) cantidades.set(id, n);
  else cantidades.delete(id);
  try { sessionStorage.setItem(clave, JSON.stringify([...cantidades])); } catch {}
  actualizar();
}

function actualizar() {
  const lineas = document.querySelector('#lineas');
  lineas.replaceChildren();
  let total = 0, unidades = 0;
  const url = new URL(ruta);
  if (bolsa.dataset.mesa) url.searchParams.set('mesa', bolsa.dataset.mesa);
  for (const [id, n] of cantidades) {
    const item = catalogo.get(id);
    const subtotal = item.centimos * n;
    total += subtotal;
    unidades += n;
    const fila = document.createElement('div');
    fila.className = 'linea-bolsa';
    const titulo = document.createElement('strong');
    titulo.textContent = item.nombre;
    const controles = document.createElement('div');
    controles.className = 'pasos';
    for (const [simbolo, delta] of [['−', -1], [String(n), 0], ['+', 1]]) {
      const control = document.createElement(delta ? 'button' : 'span');
      control.textContent = simbolo;
      if (delta) {
        control.setAttribute('aria-label', (delta > 0 ? 'Sumar ' : 'Quitar ') + item.nombre);
        control.disabled = delta > 0 && n === 99;
        control.onclick = () => ajustar(id, delta);
      }
      controles.append(control);
    }
    const importe = document.createElement('span');
    importe.textContent = moneda(subtotal);
    fila.append(titulo, controles, importe);
    lineas.append(fila);
    url.searchParams.set('plato_' + id, n);
  }
  if (!unidades) lineas.textContent = 'Todavía no has elegido ningún plato.';
  confirmar.hidden = !unidades;
  confirmar.href = url.href;
  document.querySelector('#total').textContent = moneda(total);
  document.querySelector('#cuenta').textContent = unidades;
}
productos.forEach(p => p.querySelector('.agregar')?.addEventListener('click', () => {
  const id = p.dataset.id;
  ajustar(id, 1);
  aviso.textContent = catalogo.get(id).nombre + ' · ' + cantidades.get(id) + ' en tu selección';
  aviso.classList.add('visible');
  clearTimeout(temporizador);
  temporizador = setTimeout(() => aviso.classList.remove('visible'), 1900);
}));
document.querySelectorAll('[data-filtro]').forEach(boton => boton.onclick = () => {
  document.querySelectorAll('[data-filtro]').forEach(b => b.setAttribute('aria-pressed', String(b === boton)));
  productos.forEach(p => p.hidden = Boolean(boton.dataset.filtro && p.dataset.categoria !== boton.dataset.filtro));
});
document.querySelector('#ver-bolsa').onclick = () => bolsa.showModal();
document.querySelector('#cerrar').onclick = () => bolsa.close();
actualizar();
