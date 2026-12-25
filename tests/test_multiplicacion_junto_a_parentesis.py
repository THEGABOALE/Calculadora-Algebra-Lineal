"""
Una letra pegada a un paréntesis es una multiplicación: x(x-1) = x·(x-1).

parse_latex lee x(x-1) como la llamada a una función llamada x, y el motor
la rechazaba por "función desconocida: x"; 2x(x+1), \\pi(x+1) y e(x+1)
fallaban igual. Ahora se leen como producto. Las funciones de verdad siguen
siendo funciones: sin(x), ln(x), sqrt(x) no cambian, y f(x), g(x) y h(x)
-- los nombres que se usan para funciones -- se siguen leyendo como
funciones (y el motor las sigue rechazando por desconocidas).
"""
import os
import sys
import unittest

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
from sympy import E, Symbol, cos, log, pi, simplify, sin, sqrt

from api.adapters.latex import latex_a_texto
from core.numeric._expresiones import parsear

x = Symbol('x')

# (LaTeX como lo escribe MathQuill, expresión que tiene que entenderse)
MULTIPLICACIONES = [
    (r'x(x-1)', x * (x - 1)),
    (r'2x(x+1)', 2 * x * (x + 1)),
    (r'x\left(x-1\right)', x * (x - 1)),
    (r'x (x-1)', x * (x - 1)),
    (r'x(x-1)(x+2)', x * (x - 1) * (x + 2)),
    (r'x(x(x-1))', x * x * (x - 1)),
    (r'\frac{x(x-1)}{2}', x * (x - 1) / 2),
    (r'x^{2}-x(x+3)', x**2 - x * (x + 3)),
    (r'\pi(x+1)', pi * (x + 1)),
    (r'e(x+1)', E * (x + 1)),
    (r'x\cdot(x-1)', x * (x - 1)),
    (r'3(x-1)', 3 * (x - 1)),
]

FUNCIONES_QUE_NO_CAMBIAN = [
    (r'\sin(x)', sin(x)),
    (r'\cos(x)(x-1)', cos(x) * (x - 1)),
    (r'\ln(x)', log(x)),
    (r'\sqrt{x}(x-1)', sqrt(x) * (x - 1)),
]


def _entendida(latex):
    expr, _ = parsear(latex_a_texto(latex, estricto=True))
    return expr


class TestTraduccion(unittest.TestCase):
    def test_letra_junto_a_parentesis_es_producto(self):
        for latex, esperada in MULTIPLICACIONES:
            with self.subTest(latex=latex):
                self.assertEqual(simplify(_entendida(latex) - esperada), 0)

    def test_funciones_de_verdad_no_cambian(self):
        for latex, esperada in FUNCIONES_QUE_NO_CAMBIAN:
            with self.subTest(latex=latex):
                self.assertEqual(simplify(_entendida(latex) - esperada), 0)

    def test_f_g_h_siguen_siendo_funciones(self):
        for latex in (r'f(x)', r'g(x)+1', r'h(x-1)'):
            with self.subTest(latex=latex):
                with self.assertRaisesRegex(ValueError, 'funciones desconocidas'):
                    _entendida(latex)


class TestEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = APIClient(raise_request_exception=False)

    def post(self, url, payload):
        r = self.client.post(url, payload, format='json')
        self.assertEqual(r.status_code, 200, getattr(r, 'data', None))
        return r.data

    def test_biseccion_con_x_por_parentesis(self):
        # x(x-1) - 2 = (x-2)(x+1): raíz 2 en [1.5, 3]. (No [1, 3]: ahí el
        # primer punto medio es justo la raíz y la bisección, aparte de esto,
        # no se detiene en f(x_r) = 0.)
        data = self.post('/api/v1/numeric/bisection-method',
                         {'function_latex': r'x(x-1)-2', 'xi': 1.5, 'xu': 3, 'tolerance': 1e-10})
        self.assertAlmostEqual(float(data['root']), 2.0, places=8)

    def test_newton_con_2x_por_parentesis(self):
        # 2x(x+1) - 4 = 2(x-1)(x+2): raíz 1 desde x0 = 0.5.
        data = self.post('/api/v1/numeric/newton-raphson',
                         {'function_latex': r'2x(x+1)-4', 'x0': 0.5, 'tolerance': 1e-12})
        self.assertAlmostEqual(float(data['root']), 1.0, places=9)

    def test_derivada_e_integral(self):
        data = self.post('/api/v1/calculus/derivate', {'function_latex': r'2x(x+1)'})
        self.assertEqual(simplify(parsear(data['data']['result']['expression'])[0] - (4 * x + 2)), 0)
        data = self.post('/api/v1/calculus/integral', {'function_latex': r'x(x-1)'})
        primitiva, _ = parsear(data['data']['result']['expression'])
        self.assertEqual(simplify(primitiva.diff(x) - x * (x - 1)), 0)

    def test_con_otra_variable(self):
        t = Symbol('t')
        data = self.post('/api/v1/calculus/derivate', {'function_latex': r't(t+1)', 'variable': 't'})
        derivada, _ = parsear(data['data']['result']['expression'], variable='t')
        self.assertEqual(simplify(derivada - (2 * t + 1)), 0)

    def test_funcion_f_sigue_rechazada(self):
        # Newton muestra el motivo del motor. (Bisección y regla falsa lo
        # tapan con "el intervalo no es válido": es otro problema, aparte.)
        r = self.client.post('/api/v1/numeric/newton-raphson',
                             {'function_latex': r'f(x)-2', 'x0': 1, 'tolerance': 1e-8},
                             format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('desconocidas', str(r.data))


if __name__ == '__main__':
    unittest.main()
