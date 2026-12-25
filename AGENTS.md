# Guía para agentes y colaboradores

Antes de tocar nada, leé [`documentation/ESTADO.md`](documentation/ESTADO.md):
qué hay, qué falta y qué decisiones ya están tomadas.

## Estructura

```
linear_algebra_calculator/
├── core/        motor matemático (toda la matemática vive acá)
├── cli/         menú por consola
├── api/         API REST (Django REST Framework): serializers, views, adapters/
├── utils/       formato de números y registro de pasos, compartidos
└── manage.py
frontend/        web: React + TypeScript + Vite
tests/           pruebas de Python (motor y API)
documentation/   un documento por tema
```

## Comandos

Requisitos: Python 3.12 y Node 20.19+ o 22.

```bash
python -m venv .venv
pip install -r requirements.txt
```

| Qué | Comando |
|---|---|
| Configuración de desarrollo (una vez) | `cd linear_algebra_calculator && cp .env.example .env` |
| Pruebas de Python (desde la raíz) | `PYTHONPATH=linear_algebra_calculator python -m unittest discover tests` |
| Chequeo de Django | `cd linear_algebra_calculator && python manage.py check` |
| CLI | `cd linear_algebra_calculator && python -m cli.main` |
| API (puerto 8000) | `cd linear_algebra_calculator && python manage.py runserver` |
| Web (puerto 5173) | `cd frontend && npm ci && npm run dev` |
| Web: tipos, lint y build | `cd frontend && npx tsc --noEmit && npm run lint && npm run build` |

En PowerShell, la copia es `Copy-Item .env.example .env` y la línea de
pruebas es
`$env:PYTHONPATH="linear_algebra_calculator"; python -m unittest discover tests`.
Sin el `.env` ni las pruebas ni la API arrancan: `DEBUG` está apagado por
defecto y pide `DJANGO_SECRET_KEY` (variables en el README, sección
Configuración). Nunca escribas una clave real en `.env.example` ni en el
código.

## Reglas

- **La matemática vive sólo en `core/`.** El CLI, la API y la web la usan;
  no la repiten.
- **`core/` no usa `input()` ni `print()`.** Leer y mostrar es trabajo del CLI
  o de la API.
- **Cada método guarda sus pasos**, no sólo el resultado: es una calculadora
  para aprender.
- **Todo cambio en `core/` lleva su prueba** en `tests/`.
- **Ramas y pull requests.** Nadie hace push a `main`; todo entra por PR, con
  el CI en verde.
- **Nunca `git push --force`.**
- **No borrar las etiquetas `archive/*`**: guardan el trabajo original del
  proyecto.
- **Commits en formato conventional commits**, como los del historial:
  `fix(core): ...`, `feat(api): ...`, `docs: ...`, `test: ...`, en español.
- **Sin firmas de IA**: nada de `Co-Authored-By` ni "Generated with ..." en
  commits ni PR.
- El repositorio es público: no subas claves, `.env` ni datos personales.
- **Issues:** título "Área: qué se quiere lograr" (por ejemplo, "Web: ...",
  "Motor: ...") y exactamente un label de prioridad (`crítica`, `alta`,
  `media`, `baja`) y uno de tipo (`error`, `mejora`, `documentación`).
