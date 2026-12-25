// Formato de las celdas de las tablas de búsqueda de raíces (issue #17).
// Con toFixed(6), un error de 3e-8 o un f(xr) de -2e-9 se veían como
// 0.000000 justo en las columnas que explican por qué se detuvo el método.
// Los valores muy chicos o muy grandes pasan a notación científica: ningún
// número distinto de cero se muestra como 0.
const MINIMO_FIJO = 1e-4;
const MAXIMO_FIJO = 1e9;

export function formatearNumero(v: unknown): string {
  if (v === null || v === undefined) return '-';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  if (n === 0) return '0';
  const magnitud = Math.abs(n);
  if (magnitud < MINIMO_FIJO || magnitud >= MAXIMO_FIJO) return n.toExponential(5);
  return n.toFixed(6);
}

export default formatearNumero;
