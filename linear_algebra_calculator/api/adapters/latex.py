"""
LaTeX -> texto plano para core/numeric.

core/numeric/_expresiones.py parsea con sympy.parsing.sympy_parser.parse_expr,
texto tipo "x**2 - 2" -- no LaTeX. El frontend a portar tiene un teclado
matemático (MathQuill/KaTeX) que emite LaTeX, así que hace falta traducir
antes de llegar a core/.

sympy.parsing.latex.parse_latex necesita antlr4-python3-runtime, una
dependencia pesada y con una versión puntual (4.11.x: sympy 1.14 generó su
gramática con esa versión; una más nueva revienta con ImportError al primer
parseo, verificado). Se confina ACÁ, en la capa API -- core/ sigue
string-first sin saber que LaTeX existe, y el CLI (que sólo escribe texto
plano tipo "x**2 - 2") nunca importa este módulo ni antlr4. Import diferido
dentro de la función, mismo criterio que sympy en core/numeric/_expresiones.py.
"""

from __future__ import annotations

import re


# Tope para exponentes y factoriales numéricos. 2^{1000000000} o 1000000!
# construirían enteros gigantes al reparsear el texto con evaluate=True
# (core/numeric/_expresiones.parsear): se rechazan sobre el árbol que deja
# parse_latex, que todavía no evaluó nada.
NUMERO_MAXIMO_EN_EXPONENTE = 1000


def _rechazar_numeros_enormes(expr) -> None:
    from sympy import Pow, factorial

    for nodo in expr.atoms(Pow, factorial):
        argumento = nodo.exp if isinstance(nodo, Pow) else nodo.args[0]
        if not argumento.is_number:
            continue
        try:
            # evalf sobre el árbol sin evaluar: punto flotante de mpmath,
            # barato aunque el exponente sea 10^10.
            magnitud = abs(argumento.evalf(15))
            demasiado = bool(magnitud > NUMERO_MAXIMO_EN_EXPONENTE)
        except Exception:
            demasiado = True
        if demasiado:
            que = "un exponente" if isinstance(nodo, Pow) else "un factorial"
            raise ValueError(
                f"La expresión tiene {que} demasiado grande "
                f"(máximo {NUMERO_MAXIMO_EN_EXPONENTE} en valor absoluto)."
            )


# Nombres que se usan para funciones: f(x), g(x) y h(x) se siguen leyendo
# como funciones aunque sean una sola letra.
NOMBRES_DE_FUNCION = frozenset("fgh")


def _letra_junto_a_parentesis_es_producto(expr):
    """x(x-1) -> x·(x-1): una letra pegada a un paréntesis multiplica.

    parse_latex lee "x(x-1)" como la llamada a una función llamada x (lo
    mismo con 2x(x+1), \\pi(x+1) o e(x+1)), y el motor la rechazaba por
    función desconocida. Una función indefinida cuyo nombre es una sola
    letra -- o pi -- con un único argumento se reemplaza por el producto.
    Las funciones de verdad (sin, ln, sqrt...) no son indefinidas y no se
    tocan; f, g y h quedan como funciones (NOMBRES_DE_FUNCION).
    """
    from sympy import Symbol, pi
    from sympy.core.function import AppliedUndef

    def es_producto(nodo) -> bool:
        if not isinstance(nodo, AppliedUndef) or len(nodo.args) != 1:
            return False
        nombre = nodo.func.__name__
        return nombre == "pi" or (
            len(nombre) == 1 and nombre.isalpha() and nombre not in NOMBRES_DE_FUNCION
        )

    def producto(nodo):
        nombre = nodo.func.__name__
        factor = pi if nombre == "pi" else Symbol(nombre)
        return factor * nodo.args[0]

    return expr.replace(es_producto, producto)


_ESPACIADO = re.compile(r"\\(?:qquad|quad)(?![A-Za-z])|\\[ ,;:!]|~")

# Operadores binarios tal como los escribe MathQuill. Los aditivos pueden
# hacer de signo; los multiplicativos, no.
_ADITIVOS = r"[+\-]"
_MULTIPLICATIVOS = r"\\cdot|\\times|\\div|[*/]"
_OPERADOR = rf"(?:{_MULTIPLICATIVOS}|{_ADITIVOS})"
_VISIBLE = {r"\cdot": "·", r"\times": "×", r"\div": "÷", "*": "·"}


def _visible(operador: str) -> str:
    return _VISIBLE.get(operador, operador)


def _diagnosticar_incompleta(texto: str) -> None:
    """Rechaza, con un mensaje que dice qué falta, una expresión incompleta.

    El modo estricto de parse_latex ya rechaza casi todos estos casos, pero
    con mensajes de antlr ("Invalid LaTeX", "I don't understand this") que no
    dicen qué corregir. Se revisa antes sobre el texto: lugares vacíos,
    paréntesis, operador al principio o al final y operadores seguidos.
    Signo menos al inicio, multiplicación implícita (2x) y multiplicar por un
    negativo (x\\cdot-2) son válidos y pasan.
    """
    t = re.sub(r"\s+", "", texto)

    if "{}" in t:
        raise ValueError(
            "Hay un lugar vacío sin completar (por ejemplo, un exponente, un numerador "
            "o un denominador)."
        )
    if "()" in t:
        raise ValueError("Hay paréntesis vacíos «()»: falta lo que va adentro.")

    profundidad = 0
    for caracter in t:
        if caracter == "(":
            profundidad += 1
        elif caracter == ")":
            profundidad -= 1
            if profundidad < 0:
                raise ValueError(
                    "Sobra un paréntesis de cierre «)»: no hay ningún «(» abierto antes."
                )
    if profundidad > 0:
        raise ValueError(
            f"Falta cerrar un paréntesis: hay {t.count('(')} «(» y {t.count(')')} «)»."
        )

    inicio = re.match(rf"(?:{_MULTIPLICATIVOS})", t)
    if inicio:
        raise ValueError(
            f"La función empieza con «{_visible(inicio.group(0))}»: falta lo que va antes."
        )
    final = re.search(rf"({_OPERADOR}|\^|_)$", t)
    if final:
        raise ValueError(
            f"La función termina en «{_visible(final.group(1))}»: falta lo que va después."
        )
    antes_de_cerrar = re.search(rf"({_OPERADOR})\)", t)
    if antes_de_cerrar:
        raise ValueError(
            f"Después de «{_visible(antes_de_cerrar.group(1))}» falta algo antes de cerrar "
            "el paréntesis."
        )

    # Dos operadores seguidos. Sólo se admite multiplicativo + signo menos
    # (x\\cdot-2); cualquier otra pareja deja algo sin escribir entre medio.
    for pareja in re.finditer(rf"(?=({_OPERADOR})({_OPERADOR}))", t):
        primero, segundo = pareja.group(1), pareja.group(2)
        if re.fullmatch(_MULTIPLICATIVOS, primero) and segundo == "-":
            continue
        raise ValueError(
            f"Hay dos operadores seguidos («{_visible(primero)}{_visible(segundo)}»): falta "
            "un número o una expresión entre ellos. Para operar con un negativo, usá "
            "paréntesis, por ejemplo x-(-2)."
        )


def latex_a_texto(latex: str, estricto: bool = False) -> str:
    """Convierte una expresión LaTeX a texto que core/numeric puede parsear.

    parse_latex ya devuelve un Expr de sympy; se lo vuelve a convertir a
    texto con str() -- sympy garantiza que sea reparseable -- para que
    core/numeric._expresiones.parsear() lo reciba como el string plano que
    espera (compilar()/parsear() lo vuelven a parsear con parse_expr). No se
    le pasa el Expr directo: así el mismo camino (texto plano) sirve para
    CLI y web, y core/ no necesita saber que este módulo existe.

    `estricto=True` usa el modo estricto de parse_latex: el modo por defecto
    "recupera" entradas truncadas en silencio ("x^{" o "x+" se leen como
    "x"). En entradas válidas los dos modos dan lo mismo. El cálculo
    simbólico, la propagación de error y los métodos de búsqueda de raíces
    usan el estricto para no trabajar con una función distinta de la escrita
    (issue #35); antes de parsear, _diagnosticar_incompleta explica qué falta.
    """
    from sympy.parsing.latex import parse_latex

    texto = latex.strip()
    if texto.startswith("$") and texto.endswith("$"):
        texto = texto[1:-1].strip()
    texto = texto.replace(r"\left", "").replace(r"\right", "")
    # Comandos de espaciado (\ , \, \; \: \! \quad \qquad, ~): MathQuill los
    # inserta al escribir un espacio y no tienen significado matemático, pero
    # el parser estricto no los entiende ("\sqrt{\ x}", "\pi\ \frac{1}{4}").
    texto = _ESPACIADO.sub(" ", texto).strip()
    # Una barra suelta al final es un espacio de MathQuill ("\\ ") al que el
    # serializer le recortó el blanco.
    texto = re.sub(r"\\$", "", texto).strip()

    if not texto:
        raise ValueError("La expresión está vacía: escribí la función.")
    if estricto:
        _diagnosticar_incompleta(texto)

    try:
        expr = parse_latex(texto, strict=estricto)
    except Exception as exc:
        raise ValueError(f"No se pudo interpretar la expresión LaTeX {latex!r}: {exc}") from exc

    expr = _letra_junto_a_parentesis_es_producto(expr)
    _rechazar_numeros_enormes(expr)
    return str(expr)


__all__ = ["latex_a_texto"]
