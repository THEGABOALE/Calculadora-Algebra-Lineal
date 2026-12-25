# Estado del proyecto

Resumen para retomar el proyecto sin contexto previo. Verificado contra el
código de `main` (diciembre de 2026); si algo de acá contradice al código,
manda el código.

## Qué es

Una calculadora didáctica de álgebra lineal y métodos numéricos: además del
resultado, cada método muestra los pasos que siguió. Tiene cuatro partes:

| Parte | Carpeta | Qué hace |
|---|---|---|
| Motor | `linear_algebra_calculator/core/` | Toda la matemática. No lee del teclado ni imprime. |
| CLI | `linear_algebra_calculator/cli/` | Menú por consola que llama al motor. |
| API | `linear_algebra_calculator/api/` | Django + Django REST Framework. Expone el motor por HTTP en `/api/v1/`. |
| Web | `frontend/` | React + TypeScript + Vite. Habla sólo con la API. |

```
CLI  ──────────────▶  motor (core/)
Web ──HTTP──▶ API ──▶  motor (core/)
```

El CLI y la API no se conocen entre sí; cada uno traduce los resultados del
motor a su formato (`utils/printMethods.py` para el CLI, `api/adapters/` para
la API). La web nunca importa el motor: sólo llama a la API.

Pruebas: 518 tests de Python (motor y API) en `tests/`. La web no tiene
pruebas propias; se valida con TypeScript, lint y build. El CI
(`.github/workflows/ci.yml`) corre todo eso en cada PR y en cada push a
`main`.

## Qué hay en cada parte

✓ disponible · ✗ no disponible

| Función | Motor | CLI | API | Web |
|---|---|---|---|---|
| Suma, resta, escalar, producto y traspuesta de matrices | ✓ | ✓ | ✓ | ✓ |
| Inversa | ✓ | ✓ | ✓ | ✓ |
| Determinante (Sarrus, cofactores) | ✓ | ✗ (sólo dentro de Cramer e inversa) | ✓ | ✓ |
| Rango, singularidad y núcleo | ✓ | ✗ | ✓ | ✓ |
| Sistemas: Gauss, Gauss-Jordan, Cramer | ✓ | ✓ | ✓ | ✓ |
| Vectores: suma, resta, escalar, combinaciones, producto punto | ✓ | ✓ | ✓ | ✓ |
| Combinación lineal (resolver Ax = b) | ✓ | ✓ | ✓ | ✓ |
| Propiedades de espacio vectorial en Rⁿ | ✓ | ✓ | ✗ | ✗ |
| Notación posicional (base 10 y base 2) | ✓ | ✓ | ✗ | ✗ |
| Memoria de resultados de matrices | ✗ | ✓ | ✗ | ✗ |
| Bisección, regla falsa, Newton-Raphson | ✓ | ✓ | ✓ | ✓ |
| Secante | ✓ | ✓ (sólo radianes) | ✓ (radianes o grados) | ✓ |
| Error absoluto y relativo, error acumulado | ✓ | ✗ | ✓ | ✓ |
| Propagación de error (radianes o grados) | ✓ | ✗ | ✓ | ✓ |
| Derivadas e integrales simbólicas | ✓ | ✗ | ✓ | ✓ |
| Graficadora de funciones | ✗ | ✗ | ✗ | ✓ (Desmos, servicio externo) |

La lista completa de rutas está en [`AppWeb.md`](AppWeb.md).

## Límites conocidos y decisiones tomadas

- **Cero numérico.** Un número calculado "es cero" según una cota de error de
  redondeo, no según un umbral fijo como `1e-12`. Ver
  [`CriterioNumerico.md`](CriterioNumerico.md).
- **Números que se muestran redondeados llevan "≈".** Un valor exacto se
  muestra sin marca; uno aproximado, con "≈". Nunca se muestra como `0` un
  valor que no es cero.
- **Integrales con límite de tiempo.** Se calculan en un proceso aparte que se
  corta a los 10 segundos (la web espera 15). Como máximo corren 2 a la vez
  en toda la máquina. Si SymPy no encuentra una primitiva, la API lo dice sin
  afirmar que no exista. Ver [`CalculoSimbolico.md`](CalculoSimbolico.md).
- **LaTeX.** La web envía las funciones en LaTeX y la API las traduce con
  `api/adapters/latex.py`. Qué rutas usan el modo estricto, que rechaza
  expresiones incompletas en lugar de completarlas en silencio, está en
  [`CalculoSimbolico.md`](CalculoSimbolico.md) y
  [`MetodosNumericos.md`](MetodosNumericos.md). Exponentes y factoriales
  numéricos mayores que 1000 se rechazan antes de calcular.
- **Modo grados.** Lo ofrecen la secante y la propagación de error. Qué
  funciones se convierten y cómo está en
  [`MetodosNumericos.md`](MetodosNumericos.md) (sección 2, "Modo angular").
- **Formato de respuesta de la API.** No es uniforme, porque se respetó lo que
  ya leía la web: la mayoría devuelve `{input, steps, result}`; derivadas e
  integrales, `{ok, data}`; error acumulado, `{input, data}`. Los errores
  siempre son `{"error": {"code", "message"}}`.
- **Detalles que no hay que "arreglar" sin querer:**
  - `antlr4-python3-runtime` está fijado en 4.11.0: es la versión con la que
    SymPy 1.14 generó su gramática de LaTeX.
  - SymPy y antlr4 se importan dentro de las funciones, nunca al cargar el
    módulo, para que el CLI arranque rápido. Lo controla
    `tests/test_metodos_numericos.py` (`TestSympyNoSeCargaAlArrancar`).
  - Bisección usa `max_iter` y los otros tres métodos `max_iterations`: así
    lo envía la web.
  - Bisección y regla falsa cortan por longitud de intervalo en la API
    (`CRITERIO_CERRADOS = "intervalo"`), porque la tabla de la web dice
    "xu-xi < E".
  - `float('inf')` no es JSON válido: `api/adapters/numerico.py` lo convierte
    a `null` con `_finito()`.
- **Etiquetas `archive/*`.** Guardan el trabajo original del proyecto. No se
  borran.

## Qué falta para publicarla en internet

Hoy sólo corre en una computadora de desarrollo:

- `linear_algebra_calculator/linear_algebra_calculator/settings.py` trae la
  `SECRET_KEY` escrita en el código, `DEBUG = True` y `ALLOWED_HOSTS` vacío.
  Con `DEBUG = True` Django muestra páginas de error con detalles internos.
- CORS sólo permite `http://localhost:5173`.
- No hay servidor de producción (gunicorn o similar) ni configuración de
  archivos estáticos.
- La ruta `admin/` de Django está activa.
- `db.sqlite3` no tiene que estar en el repositorio
  ([#37](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/37)).
- La web apunta a `http://localhost:8000` salvo que se defina
  `VITE_API_BASE`.
- La clave de Desmos de la graficadora está escrita en el código. Es la clave
  pública de demostración; la rama `fix/desmos-api-key-env` la pasa a una
  variable de entorno, pero no está en `main`.

## Pendientes

Todo lo pendiente está en los
[issues abiertos](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues),
agrupados en dos milestones:

- [Publicar en internet](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/milestone/1):
  lo necesario antes de abrirla al público.
- [Pulido](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/milestone/2):
  mejoras que no bloquean la publicación.

Al escribir esta página eran:

**Publicar en internet**

- [#34](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/34) Motor: aplicar el modo grados de la Secante también a sec, csc, cot y funciones inversas (crítica)
- [#35](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/35) API: rechazar funciones incompletas en los métodos de búsqueda de raíces (crítica)
- [#33](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/33) Infraestructura: preparar la configuración para producción y publicar la calculadora (alta)
- [#36](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/36) Web: avisar qué celda está vacía o mal escrita y por qué falla un cálculo (alta)
- [#18](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/18) Web: leer la clave de Desmos desde una variable de entorno (media)
- [#20](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/20) API: responder con un mensaje claro ante matrices vacías y números enormes o no válidos (media)
- [#37](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/37) Infraestructura: sacar db.sqlite3 del repositorio (media)

**Pulido**

- [#13](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/13) Web: al cambiar de pestaña en Métodos Numéricos, mostrar una operación de esa pestaña (media)
- [#17](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/17) Web: mostrar los valores pequeños de las tablas de raíces sin redondearlos a cero (media)
- [#38](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/38) Web: que las pestañas se lean bien en el celular (media)
- [#39](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/39) Web: que los lectores de pantalla puedan usar las celdas y el idioma correcto (media)
- [#15](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/15) CLI: aceptar notación científica y explicar por qué se rechaza un valor (baja)
- [#21](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/21) Motor: mostrar fracciones exactas en los pasos cuando la entrada es racional (baja)
- [#22](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/22) Infraestructura: limpiar ramas y worktrees antiguos (baja)
- [#40](https://github.com/THEGABOALE/Calculadora-Algebra-Lineal/issues/40) CLI y web: ofrecer las funciones que hoy solo están en una de las dos (baja)
