// El backend responde {"error": {"code", "message"}}; message es un texto o,
// en errores de validación, un objeto campo -> lista de mensajes (a veces
// anidado por fila y columna). Se muestran esos mensajes en vez del genérico
// de Axios "Request failed with status code 400".
function textos(valor: unknown): string[] {
  if (typeof valor === 'string') return valor ? [valor] : [];
  if (Array.isArray(valor)) return valor.flatMap(textos);
  if (valor && typeof valor === 'object') return Object.values(valor).flatMap(textos);
  return [];
}

export function mensajeDeError(err: any): string {
  const encontrados = textos(err?.response?.data?.error?.message);
  if (encontrados.length) return [...new Set(encontrados)].join(' ');
  if (err?.response) return 'La calculadora no pudo procesar el pedido.';
  if (err?.request) return 'No hubo respuesta del servidor. Revisá que la API esté corriendo.';
  return err?.message || 'Error en la petición';
}

export default mensajeDeError;
