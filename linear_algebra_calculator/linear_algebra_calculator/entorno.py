"""
Lectura de la configuración desde variables de entorno (issue #33).

settings.py toma de acá SECRET_KEY, DEBUG, ALLOWED_HOSTS y los orígenes de
CORS. Para desarrollar alcanza con copiar .env.example a .env (al lado de
manage.py): cargar_archivo_env lo lee sin dependencias nuevas y nunca pisa
una variable que ya está en el entorno, así que en producción mandan las
variables del servidor.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, MutableMapping

_VERDADEROS = {"1", "true", "yes", "on", "si", "sí"}
_FALSOS = {"", "0", "false", "no", "off"}


def cargar_archivo_env(ruta: Path, entorno: MutableMapping[str, str]) -> None:
    """Agrega a `entorno` las líneas CLAVE=valor de `ruta`, si existe.

    Ignora líneas vacías, comentarios (#) y líneas sin "=". Quita las
    comillas que rodean el valor. Una clave que ya está en `entorno` no se
    toca, aunque esté vacía.
    """
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = (parte.strip() for parte in linea.split("=", 1))
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if clave:
            entorno.setdefault(clave, valor)


def booleano(nombre: str, valor: str) -> bool:
    """"1", "true", "sí"... -> True; vacío, "0", "false"... -> False.

    Cualquier otro texto es un error: un DJANGO_DEBUG mal escrito no debe
    decidir en silencio si la API muestra sus errores internos.
    """
    texto = valor.strip().lower()
    if texto in _VERDADEROS:
        return True
    if texto in _FALSOS:
        return False
    raise ValueError(f"{nombre} tiene que ser 1 o 0 (también se acepta true/false); vale {valor!r}.")


def lista(valor: str) -> List[str]:
    """"a.com, b.com" -> ["a.com", "b.com"]; vacío -> []."""
    return [parte.strip() for parte in valor.split(",") if parte.strip()]
