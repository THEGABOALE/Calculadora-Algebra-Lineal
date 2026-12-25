"""
Bisección y regla falsa: raíz exacta y errores de la función.

1. Si f(xr) es exactamente 0, el método se detiene y devuelve ese xr, con
   los dos criterios de paro. Antes seguía iterando: con x^2 - x - 2 en
   [1, 3] el primer punto medio es la raíz (f(2) = 0), pero la regla
   "si f(a)·f(xr) < 0 achicar por la derecha, si no por la izquierda" movía
   el intervalo a [2, 3] y devolvía 3, donde f vale 4.
2. Si la función no se puede interpretar o evaluar, el error es ese y no
   "El intervalo no es válido", que queda sólo para cuando no hay cambio de
   signo. verificar_intervalo tragaba cualquier excepción y devolvía False.

Lo mismo se prueba en la API y en la CLI, que usan este mismo código.
"""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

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

from cli import numeric_io, numerical_methods_runners
from core.numeric.metodos_cerrados import (
    CRITERIOS,
    metodo_biseccion,
    metodo_regla_falsa,
    verificar_intervalo,
)

METODOS = {'Bisección': metodo_biseccion, 'Regla Falsa': metodo_regla_falsa}
INTERVALO_INVALIDO = 'intervalo no es válido'


class TestRaizExacta(unittest.TestCase):
    def assertRaizExacta(self, r, raiz, iteraciones):
        self.assertEqual(r['raiz'], raiz)
        self.assertEqual(r['iteraciones'], iteraciones)
        self.assertTrue(r['raiz_exacta'])
        # La fila de la raíz queda en el historial, y es la última.
        self.assertEqual(len(r['historial']), iteraciones)
        self.assertEqual(r['historial'][-1]['xr'], raiz)
        self.assertEqual(r['historial'][-1]['f(xr)'], 0)
        self.assertNotIn('advertencia', r)
        self.assertIn('f(x_r) = 0', r['conclusion']['criterio_paro'])
        self.assertNotIn('tolerancia', r['conclusion']['criterio_paro'])
        self.assertIn('raíz exacta', r['conclusion']['latex'])
        self.assertNotIn('converge', r['conclusion']['latex'])

    def test_x_menos_1_en_0_2(self):
        # El primer x_r es 1 en los dos métodos.
        for nombre, metodo in METODOS.items():
            for criterio in CRITERIOS:
                with self.subTest(metodo=nombre, criterio=criterio):
                    self.assertRaizExacta(metodo('x - 1', 0.0, 2.0, 1e-8, criterio=criterio), 1.0, 1)

    def test_x2_menos_x_menos_2_en_1_3(self):
        for criterio in CRITERIOS:
            with self.subTest(criterio=criterio):
                self.assertRaizExacta(metodo_biseccion('x**2 - x - 2', 1.0, 3.0, 1e-8, criterio=criterio), 2.0, 1)
        # En regla falsa el primer x_r no es 2, pero el método llega a 2: con
        # criterio de intervalo termina cayendo justo en 2.0 en punto
        # flotante (y antes, con f(a) = 0, iteraba hasta max_iter).
        for criterio in CRITERIOS:
            with self.subTest(metodo='Regla Falsa', criterio=criterio):
                r = metodo_regla_falsa('x**2 - x - 2', 1.0, 3.0, 1e-10, criterio=criterio)
                self.assertAlmostEqual(r['raiz'], 2.0, places=8)
                self.assertNotIn('advertencia', r)

    def test_raiz_exacta_en_una_iteracion_posterior(self):
        # Puntos medios 1, 0.5, 0.75: la raíz aparece en la iteración 3,
        # antes de cumplir la tolerancia; el error final es finito.
        for criterio in CRITERIOS:
            with self.subTest(criterio=criterio):
                r = metodo_biseccion('x - 0.75', 0.0, 2.0, 1e-8, criterio=criterio)
                self.assertRaizExacta(r, 0.75, 3)
                self.assertEqual(r['error_final'], r['historial'][-1]['error'])
                self.assertNotEqual(r['error_final'], float('inf'))

    def test_con_max_iter_1_no_hay_advertencia(self):
        for nombre, metodo in METODOS.items():
            with self.subTest(metodo=nombre):
                self.assertRaizExacta(metodo('x - 1', 0.0, 2.0, 1e-8, max_iter=1), 1.0, 1)

    def test_sin_raiz_exacta_no_cambia(self):
        for nombre, metodo in METODOS.items():
            with self.subTest(metodo=nombre):
                r = metodo('x**2 - 2', 1.0, 2.0, 1e-6)
                self.assertFalse(r['raiz_exacta'])
                self.assertAlmostEqual(r['raiz'], 2 ** 0.5, places=5)
                self.assertIn('tolerancia', r['conclusion']['criterio_paro'])


class TestErroresDeLaFuncion(unittest.TestCase):
    CASOS = [
        # (función, a, b, fragmento del error real)
        ('sen(x)', 0.0, 1.0, 'funciones desconocidas'),
        ('x**', 0.0, 1.0, 'No se pudo interpretar'),
        ('x + y', 0.0, 1.0, 'variables no soportadas'),
        ('log(x)', -1.0, 2.0, 'Error al evaluar'),
        ('1/x', 0.0, 1.0, 'Error al evaluar'),
    ]

    def test_muestra_el_error_real(self):
        for nombre, metodo in METODOS.items():
            for f, a, b, fragmento in self.CASOS:
                with self.subTest(metodo=nombre, f=f):
                    with self.assertRaises(ValueError) as ctx:
                        metodo(f, a, b, 1e-6)
                    self.assertIn(fragmento, str(ctx.exception))
                    self.assertNotIn(INTERVALO_INVALIDO, str(ctx.exception))

    def test_sin_cambio_de_signo_sigue_siendo_intervalo_invalido(self):
        for nombre, metodo in METODOS.items():
            with self.subTest(metodo=nombre):
                with self.assertRaisesRegex(ValueError, INTERVALO_INVALIDO):
                    metodo('x**2 + 1', 0.0, 1.0, 1e-6)

    def test_verificar_intervalo(self):
        self.assertTrue(verificar_intervalo('x**2 - 2', 1.0, 2.0))
        self.assertFalse(verificar_intervalo('x**2 - 2', 2.0, 3.0))
        with self.assertRaisesRegex(ValueError, 'funciones desconocidas'):
            verificar_intervalo('sen(x)', 0.0, 1.0)


class TestAPI(unittest.TestCase):
    RUTAS = {'Bisección': '/api/v1/numeric/bisection-method', 'Regla Falsa': '/api/v1/numeric/false-position'}

    def setUp(self):
        self.client = APIClient(raise_request_exception=False)

    def post(self, ruta, function_latex, xi, xu):
        return self.client.post(ruta, {'function_latex': function_latex, 'xi': xi, 'xu': xu,
                                       'tolerance': 1e-8}, format='json')

    def test_raiz_exacta_en_la_primera_iteracion(self):
        for nombre, ruta in self.RUTAS.items():
            with self.subTest(metodo=nombre):
                r = self.post(ruta, 'x-1', 0, 2)
                self.assertEqual(r.status_code, 200, r.data)
                datos = json.loads(r.content)  # JSON válido: sin Infinity
                self.assertEqual(datos['root'], 1.0)
                self.assertIsNone(datos['error_final'])
                self.assertIsNone(datos['table'][-1]['Ea'])
                self.assertNotIn('warning', datos)
                self.assertIn('raíz exacta', datos['conclusion']['latex'])
        r = self.post(self.RUTAS['Bisección'], r'x^{2}-x-2', 1, 3)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(json.loads(r.content)['root'], 2.0)

    def test_errores_de_la_funcion(self):
        for nombre, ruta in self.RUTAS.items():
            for latex, xi, xu, fragmento in ((r'f(x)-2', 0, 1, 'desconocidas'),
                                             (r'\ln(x)', -1, 2, 'Error al evaluar')):
                with self.subTest(metodo=nombre, f=latex):
                    r = self.post(ruta, latex, xi, xu)
                    self.assertEqual(r.status_code, 400)
                    mensaje = str(r.data['error']['message'])
                    self.assertIn(fragmento, mensaje)
                    self.assertNotIn(INTERVALO_INVALIDO, mensaje)
            with self.subTest(metodo=nombre, f='sin cambio de signo'):
                r = self.post(ruta, r'x^{2}+1', 0, 1)
                self.assertEqual(r.status_code, 400)
                self.assertIn(INTERVALO_INVALIDO, str(r.data['error']['message']))


class TestCLI(unittest.TestCase):
    def correr(self, funcion, respuestas):
        salida = io.StringIO()
        with mock.patch('builtins.input', side_effect=respuestas), redirect_stdout(salida):
            resultado = funcion()
        return resultado, salida.getvalue()

    def test_funcion_mal_escrita_se_vuelve_a_pedir(self):
        datos, texto = self.correr(numeric_io.solicitar_datos_metodo_cerrado,
                                   ['sen(x)', 'x**2 - 2', '1', '2', '0.001'])
        self.assertEqual(datos, ('x**2 - 2', 1.0, 2.0, 0.001))
        self.assertIn('funciones desconocidas', texto)
        self.assertNotIn('no es válido', texto)

    def test_error_al_evaluar_no_se_muestra_como_intervalo_invalido(self):
        datos, texto = self.correr(numeric_io.solicitar_datos_metodo_cerrado,
                                   ['log(x)', '-1', '2', '0.5', '2', '0.001'])
        self.assertEqual(datos, ('log(x)', 0.5, 2.0, 0.001))
        self.assertIn('Error al evaluar', texto)
        self.assertNotIn('no es válido', texto)

    def test_sin_cambio_de_signo_sigue_avisando(self):
        _, texto = self.correr(numeric_io.solicitar_datos_metodo_cerrado,
                               ['x**2 - 2', '2', '3', 's', '1', '2', '0.001'])
        self.assertIn('no es válido', texto)

    def test_raiz_exacta_en_la_cli(self):
        for nombre, correr in (('Bisección', numerical_methods_runners.run_biseccion),
                               ('Regla Falsa', numerical_methods_runners.run_regla_falsa)):
            with self.subTest(metodo=nombre):
                _, texto = self.correr(correr, ['x - 1', '0', '2', '0.001'])
                self.assertIn('raíz exacta', texto)
                self.assertNotIn('inf', texto)
                self.assertNotIn('Error:', texto)


if __name__ == '__main__':
    unittest.main()
