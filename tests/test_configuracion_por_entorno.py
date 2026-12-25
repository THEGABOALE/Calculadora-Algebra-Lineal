"""
Configuración de Django desde variables de entorno (issue #33).

SECRET_KEY, DEBUG, ALLOWED_HOSTS y los orígenes de CORS salían escritos en
settings.py (con DEBUG = True y la clave en el repositorio público). Ahora
salen de DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS y
DJANGO_CORS_ALLOWED_ORIGINS, con valores seguros por defecto: DEBUG apagado,
y sin clave la API no arranca salvo en desarrollo (DJANGO_DEBUG=1). Para
desarrollar alcanza con copiar .env.example a .env.

Cada configuración se prueba arrancando Django en un proceso aparte, con el
entorno controlado: settings se lee una sola vez por proceso. Las cuatro
variables se pasan siempre (vacías si el caso no las usa) para que un .env
local del desarrollador no cambie el resultado: el .env nunca pisa una
variable que ya existe.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_LAC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linear_algebra_calculator')
sys.path.insert(0, _LAC_DIR)

import django
from django.apps import apps

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'linear_algebra_calculator.settings')
if not apps.ready:
    django.setup()

from django.conf import settings
if 'testserver' not in settings.ALLOWED_HOSTS:
    settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ['testserver']

from rest_framework.test import APIClient

from linear_algebra_calculator import entorno

VARIABLES = ('DJANGO_SECRET_KEY', 'DJANGO_DEBUG', 'DJANGO_ALLOWED_HOSTS', 'DJANGO_CORS_ALLOWED_ORIGINS')
CLAVE = 'clave-de-prueba-' + 'x' * 40
ENV_EXAMPLE = Path(_LAC_DIR) / '.env.example'

_LEER_SETTINGS = (
    'import json, django; django.setup(); from django.conf import settings as s; '
    'print(json.dumps({"DEBUG": s.DEBUG, "ALLOWED_HOSTS": s.ALLOWED_HOSTS, '
    '"CORS": s.CORS_ALLOWED_ORIGINS, "hay_clave": bool(s.SECRET_KEY), '
    '"admin": "django.contrib.admin" in s.INSTALLED_APPS}))'
)


def _entorno(**variables):
    env = {k: v for k, v in os.environ.items() if not k.startswith('DJANGO_')}
    env['DJANGO_SETTINGS_MODULE'] = 'linear_algebra_calculator.settings'
    env.update({nombre: '' for nombre in VARIABLES})
    env.update(variables)
    return env


def _arrancar(**variables):
    return subprocess.run([sys.executable, '-c', _LEER_SETTINGS], cwd=_LAC_DIR,
                          env=_entorno(**variables), capture_output=True, text=True, timeout=120)


class TestArranque(unittest.TestCase):
    def leer(self, **variables):
        r = _arrancar(**variables)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def assertNoArranca(self, fragmento, **variables):
        r = _arrancar(**variables)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('ImproperlyConfigured', r.stderr)
        self.assertIn(fragmento, r.stderr)

    def test_sin_clave_no_arranca_en_produccion(self):
        self.assertNoArranca('DJANGO_SECRET_KEY')
        self.assertNoArranca('DJANGO_SECRET_KEY', DJANGO_DEBUG='0')
        self.assertNoArranca('DJANGO_SECRET_KEY', DJANGO_ALLOWED_HOSTS='calc.example.com')

    def test_produccion_por_defecto(self):
        s = self.leer(DJANGO_SECRET_KEY=CLAVE)
        self.assertFalse(s['DEBUG'])
        self.assertEqual(s['ALLOWED_HOSTS'], [])
        self.assertEqual(s['CORS'], [])

    def test_produccion_con_hosts_y_origenes(self):
        s = self.leer(DJANGO_SECRET_KEY=CLAVE,
                      DJANGO_ALLOWED_HOSTS=' calc.example.com, api.example.com ,',
                      DJANGO_CORS_ALLOWED_ORIGINS='https://calc.example.com,https://www.calc.example.com')
        self.assertFalse(s['DEBUG'])
        self.assertEqual(s['ALLOWED_HOSTS'], ['calc.example.com', 'api.example.com'])
        self.assertEqual(s['CORS'], ['https://calc.example.com', 'https://www.calc.example.com'])

    def test_desarrollo_arranca_sin_clave(self):
        for valor in ('1', 'true', 'True', 'sí'):
            with self.subTest(valor=valor):
                s = self.leer(DJANGO_DEBUG=valor)
                self.assertTrue(s['DEBUG'])
                self.assertTrue(s['hay_clave'])
                self.assertEqual(s['CORS'], ['http://localhost:5173'])

    def test_debug_con_valor_raro_no_arranca(self):
        self.assertNoArranca('DJANGO_DEBUG', DJANGO_SECRET_KEY=CLAVE, DJANGO_DEBUG='quizás')

    def test_sin_admin(self):
        self.assertFalse(self.leer(DJANGO_DEBUG='1')['admin'])

    def test_pagina_inexistente_sin_detalles_internos(self):
        # Con DEBUG, Django responde la página amarilla con la lista de rutas.
        script = ('import django; django.setup(); from django.test import Client; '
                  'r = Client().get("/no-existe/"); '
                  'print(r.status_code, "api/v1/" in r.content.decode())')
        r = subprocess.run([sys.executable, '-c', script], cwd=_LAC_DIR, capture_output=True, text=True,
                           env=_entorno(DJANGO_SECRET_KEY=CLAVE, DJANGO_ALLOWED_HOSTS='testserver'),
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), ['404', 'False'])

    def test_manage_py_check(self):
        for variables in ({'DJANGO_DEBUG': '1'},
                          {'DJANGO_SECRET_KEY': CLAVE, 'DJANGO_ALLOWED_HOSTS': 'calc.example.com'}):
            with self.subTest(variables=variables):
                r = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=_LAC_DIR,
                                   env=_entorno(**variables), capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr)


class TestEnvExample(unittest.TestCase):
    def leer(self):
        valores = {}
        entorno.cargar_archivo_env(ENV_EXAMPLE, valores)
        return valores

    def test_trae_las_cuatro_variables_sin_valores_reales(self):
        valores = self.leer()
        self.assertEqual(sorted(valores), sorted(VARIABLES))
        self.assertEqual(valores['DJANGO_SECRET_KEY'], '')
        for nombre, valor in valores.items():
            with self.subTest(nombre=nombre):
                self.assertLess(len(valor), 40)

    def test_copiarlo_alcanza_para_desarrollar(self):
        s = TestArranque.leer(self, **self.leer())
        self.assertTrue(s['DEBUG'])


class TestLectorDeEntorno(unittest.TestCase):
    def test_archivo_env(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / '.env'
            ruta.write_text(
                '# comentario\n\nDJANGO_DEBUG=1\nDJANGO_SECRET_KEY = "con comillas"\n'
                "DJANGO_ALLOWED_HOSTS='a.com,b.com'\nYA_ESTABA=del archivo\nlinea sin igual\n",
                encoding='utf-8')
            valores = {'YA_ESTABA': 'del entorno'}
            entorno.cargar_archivo_env(ruta, valores)
        self.assertEqual(valores, {
            'DJANGO_DEBUG': '1',
            'DJANGO_SECRET_KEY': 'con comillas',
            'DJANGO_ALLOWED_HOSTS': 'a.com,b.com',
            'YA_ESTABA': 'del entorno',
        })

    def test_archivo_inexistente_no_hace_nada(self):
        valores = {}
        entorno.cargar_archivo_env(Path(tempfile.gettempdir()) / 'no-existe-este-archivo.env', valores)
        self.assertEqual(valores, {})

    def test_booleano(self):
        for texto in ('1', 'true', 'TRUE', 'yes', 'on', 'si', 'sí'):
            self.assertIs(entorno.booleano('X', texto), True, texto)
        for texto in ('', '0', 'false', 'no', 'off'):
            self.assertIs(entorno.booleano('X', texto), False, texto)
        with self.assertRaisesRegex(ValueError, 'X'):
            entorno.booleano('X', 'quizás')

    def test_lista(self):
        self.assertEqual(entorno.lista(''), [])
        self.assertEqual(entorno.lista(' a , b,,c '), ['a', 'b', 'c'])


class TestSinAdmin(unittest.TestCase):
    def test_admin_ya_no_existe(self):
        r = APIClient(raise_request_exception=False).get('/admin/')
        self.assertEqual(r.status_code, 404)


if __name__ == '__main__':
    unittest.main()
