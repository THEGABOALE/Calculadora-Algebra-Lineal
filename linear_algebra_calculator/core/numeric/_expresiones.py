"""
Parseo y evaluación de funciones f(x) escritas como texto.

Reemplaza las dos copias de `evaluar_funcion` que vivían duplicadas en
metodos_cerrados.py y metodos_abiertos.py (cuerpo identico, sólo cambiaban
comentarios y el texto de una excepcion). Las dos usaban `eval()` sobre el
string con un dict restringido; aca se usa sympy, que ademas da derivada
simbolica exacta para Newton-Raphson.

IMPORTANTE -- sympy se importa DENTRO de las funciones, nunca a nivel de
modulo. `cli/startup.py` importa `cli.numerical_methods_runners` a nivel de
modulo, y ese runner importa `core.numeric.*` tambien a nivel de modulo: si
sympy se cargara arriba, el CLI entero lo pagaria en cada arranque, antes de
mostrar el menu, aunque el usuario sólo vaya a resolver una matriz. Es el mismo
problema que documenta utils/symbolic_equations.py para symengine, que se
cargaba en cada arranque de la web por venir arrastrado desde
utils.EquationFunctions.

`tests/test_metodos_numericos.py` fija esta regla: verifica que 'sympy' no
quede en sys.modules tras importar cli.startup ni calculator.views.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Tuple

# Nombres que el usuario puede escribir en f(x). Es el mismo repertorio que
# aceptaba el safe_dict del eval() anterior, para no romper entradas validas.
FUNCIONES_SOPORTADAS: Tuple[str, ...] = (
    "sin", "cos", "tan", "exp", "log", "log10", "sqrt", "abs", "pi", "e",
)

# Unidad de los ángulos. En "deg", las trigonométricas (sin, cos, tan, sec,
# csc, cot) reciben el argumento en grados y las inversas (asin, acos, atan,
# asec, acsc, acot) devuelven el ángulo en grados; ver _diccionario_local.
MODOS_ANGULARES: Tuple[str, ...] = ("rad", "deg")


def validar_modo_angular(modo_angular: str) -> None:
    if modo_angular not in MODOS_ANGULARES:
        raise ValueError(
            f"Modo angular desconocido: {modo_angular!r}. "
            f"Los admitidos son: {', '.join(MODOS_ANGULARES)}."
        )


def normalizar(f_str: str) -> str:
    """Traduce la notacion del usuario a la que entiende sympy.

    `^` significa potencia para quien escribe la funcion, pero en sympy (como
    en Python) es XOR binario: `x^2` se parsearia como `Xor(x, 2)` en vez de
    `x**2`, sin error y con un resultado silenciosamente incorrecto. El eval()
    anterior hacia este mismo reemplazo y hay que conservarlo.
    """
    return f_str.replace("^", "**")


def _diccionario_local(modo_angular: str = "rad") -> Dict[str, Any]:
    """Mapea los nombres soportados a sus equivalentes de sympy.

    Con modo_angular="deg":

    - sin, cos, tan, sec, csc y cot reciben el argumento en grados: el parser
      construye sin(pi*arg/180) en el momento de leer la llamada, sobre el
      árbol de sympy y no sobre el texto, así que sólo cambian los argumentos
      de esas funciones (x**2 + sin(x) conserva el x**2) y sin(2*x) queda
      sin(pi*x/90). Se hace al parsear, antes de que sympy simplifique la
      llamada: sin(x + pi) en grados sigue siendo sin(pi*(x + pi)/180), no
      -sin(x) convertido después.
    - asin, acos, atan, asec, acsc y acot reciben un número sin unidad y
      DEVUELVEN el ángulo en grados: asin(arg) se lee como 180*asin(arg)/pi,
      así que asin(0.5) = 30 y asin(sin(x)) = x para x en [-90, 90].

    Antes de esto sólo sin, cos y tan se convertían, y las demás se evaluaban
    en radianes sin avisar (issue #34).
    """
    from sympy import (
        Abs, E, acos, acot, acsc, asec, asin, atan, cos, cot, csc, exp, log,
        pi, sec, sin, sqrt, tan,
    )

    trigonometricas = {"sin": sin, "cos": cos, "tan": tan, "sec": sec, "csc": csc, "cot": cot}
    inversas = {"asin": asin, "acos": acos, "atan": atan, "asec": asec, "acsc": acsc, "acot": acot}

    if modo_angular == "deg":
        def en_grados(funcion):
            return lambda arg: funcion(pi * arg / 180)

        def devuelve_grados(funcion):
            return lambda arg: 180 * funcion(arg) / pi

        angulares = {nombre: en_grados(f) for nombre, f in trigonometricas.items()}
        angulares.update({nombre: devuelve_grados(f) for nombre, f in inversas.items()})
    else:
        angulares = {**trigonometricas, **inversas}

    return {
        **angulares,
        "exp": exp,
        "log": log,
        "log10": lambda arg: log(arg, 10),
        "sqrt": sqrt,
        "abs": Abs,
        "Abs": Abs,
        "pi": pi,
        "e": E,
        "E": E,
    }


def parsear(f_str: str, modo_angular: str = "rad", variable: str = "x"):
    """Devuelve `(expr, x)` a partir del texto de la funcion.

    Levanta ValueError si el texto no parsea o si usa una variable distinta de
    x. La validacion vive aca, en el motor, y no en la capa que llama: CLI y
    web heredan el mismo rechazo sin duplicarlo.

    `modo_angular` ("rad" o "deg") fija la unidad de los argumentos de
    sin/cos/tan; ver _diccionario_local.

    `variable` es la única letra admitida en la expresión. Los métodos
    numéricos usan siempre el default "x"; sólo el cálculo simbólico
    (core/calculo.py) la elige, y la valida antes con validar_variable.
    """
    from sympy import Symbol
    from sympy.parsing.sympy_parser import parse_expr

    validar_modo_angular(modo_angular)
    x = Symbol(variable)
    texto = normalizar(f_str)

    try:
        expr = parse_expr(texto, local_dict=_diccionario_local(modo_angular), evaluate=True)
    except Exception as exc:
        raise ValueError(f"No se pudo interpretar la funcion f({variable}) = {f_str}: {exc}") from exc

    libres = {s.name for s in expr.free_symbols}
    if libres - {variable}:
        ajenas = ", ".join(sorted(libres - {variable}))
        raise ValueError(
            f"La funcion f({variable}) = {f_str} usa variables no soportadas: {ajenas}. "
            f"La unica variable permitida es {variable}."
        )

    # sympy no falla ante un nombre de funcion desconocido: `sen(x)` parsea
    # como una funcion indefinida y su nombre no aparece en free_symbols, asi
    # que el chequeo de variables de arriba lo deja pasar. Sin esto, un typo
    # muy probable en castellano (sen por sin) llegaria hasta lambdify y
    # reventaria recien al evaluar, con un mensaje que no dice que el nombre
    # esta mal. El eval() anterior lo cortaba de una con NameError.
    from sympy.core.function import AppliedUndef

    indefinidas = sorted({type(fn).__name__ for fn in expr.atoms(AppliedUndef)})
    if indefinidas:
        nombres = ", ".join(indefinidas)
        soportadas = ", ".join(FUNCIONES_SOPORTADAS)
        raise ValueError(
            f"La funcion f({variable}) = {f_str} usa funciones desconocidas: {nombres}. "
            f"Las soportadas son: {soportadas}."
        )

    return expr, x


def compilar(f_str: str, modo_angular: str = "rad") -> Tuple[Callable[[float], float], Any, Any]:
    """Devuelve `(f, expr, x)` donde `f` evalua numericamente f(x)."""
    from sympy import lambdify

    expr, x = parsear(f_str, modo_angular)
    return lambdify(x, expr, "math"), expr, x


def derivar(expr, x, derivada_str: str | None = None):
    """Derivada simbolica de `expr`, o la que provea `derivada_str`.

    Reemplaza a `calcular_derivada_numerica` (diferencias centrales, h=1e-8):
    la simbolica es exacta y no arrastra error de truncamiento. Se conserva la
    posibilidad de forzar una derivada escrita a mano porque el CLI la ofrecia.
    """
    from sympy import lambdify

    if derivada_str is not None:
        dexpr, _ = parsear(derivada_str)
    else:
        from sympy import diff

        dexpr = diff(expr, x)

    if dexpr == 0:
        raise ValueError(
            "La derivada de la funcion es cero: Newton-Raphson no es aplicable "
            "a una funcion constante."
        )

    return lambdify(x, dexpr, "math"), dexpr


def evaluar(f: Callable[[float], float], x_val: float, f_str: str = "") -> float:
    """Evalua f en x_val traduciendo cualquier fallo a ValueError."""
    try:
        return float(f(x_val))
    except Exception as exc:
        etiqueta = f" f(x) = {f_str}" if f_str else ""
        raise ValueError(f"Error al evaluar{etiqueta} en x = {x_val}: {exc}") from exc


def error_relativo(x_nuevo: float, x_viejo: float) -> float:
    """Error relativo porcentual entre dos aproximaciones sucesivas.

    Estaba duplicada identica en metodos_cerrados.py y metodos_abiertos.py.
    """
    if abs(x_nuevo) < 1e-15:  # Evitar division por cero
        return 0.0
    return abs((x_nuevo - x_viejo) / x_nuevo) * 100


def a_latex(expr) -> str:
    """Representacion LaTeX de una expresion, para el render web."""
    from sympy import latex

    return latex(expr)


__all__ = [
    "FUNCIONES_SOPORTADAS",
    "MODOS_ANGULARES",
    "validar_modo_angular",
    "normalizar",
    "parsear",
    "compilar",
    "derivar",
    "evaluar",
    "error_relativo",
    "a_latex",
]
