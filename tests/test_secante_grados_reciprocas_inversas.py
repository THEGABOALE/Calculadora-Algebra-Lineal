"""
Regresión del issue #34: en modo grados la Secante sólo convertía sin, cos y
tan. sec, csc, cot y las inversas se seguían evaluando en radianes y la API
devolvía un número falso sin avisar (sec(x) - 2 en [50, 70] -> -1.1e16 en
vez de 60).

Regla en grados:
- sec, csc y cot reciben el argumento en grados, igual que sin, cos y tan.
- las inversas (asin, acos, atan, asec, acsc, acot) reciben un número sin
  unidad y DEVUELVEN el ángulo en grados: asin(0.5) = 30.

Las comprobaciones usan math directamente, no el motor.
"""
import math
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

from core.numeric.metodos_abiertos import metodo_secante

URL = '/api/v1/numeric/secant'
TOL = 1e-8


class _Base(unittest.TestCase):
    def setUp(self):
        self.client = APIClient()

    def secante(self, function_latex, x0, x1, angle_mode='deg', status=200):
        r = self.client.post(URL, {
            'function_latex': function_latex, 'x0': x0, 'x1': x1,
            'tolerance': TOL, 'angle_mode': angle_mode,
        }, format='json')
        self.assertEqual(r.status_code, status, r.data)
        return r.data


class TestReciprocasEnGrados(_Base):
    def test_secante_de_x_igual_a_2_es_60_grados(self):
        data = self.secante(r'\sec(x)-2', 50, 70)
        self.assertAlmostEqual(data['root'], 60.0, places=6)

    def test_cotangente_de_x_igual_a_1_es_45_grados(self):
        data = self.secante(r'\cot(x)-1', 40, 50)
        self.assertAlmostEqual(data['root'], 45.0, places=6)

    def test_cosecante_de_x_igual_a_2_es_30_grados(self):
        data = self.secante(r'\csc(x)-2', 20, 40)
        self.assertAlmostEqual(data['root'], 30.0, places=6)

    def test_argumento_compuesto(self):
        # sec(2x) = 2 -> 2x = 60 -> x = 30.
        data = self.secante(r'\sec(2x)-2', 25, 35)
        self.assertAlmostEqual(data['root'], 30.0, places=6)


class TestInversasDevuelvenGrados(_Base):
    def test_arcoseno(self):
        # asin(x) = 30 grados -> x = sin(30°) = 0.5.
        data = self.secante(r'\arcsin(x)-30', 0.3, 0.7)
        self.assertAlmostEqual(data['root'], 0.5, places=7)

    def test_arcocoseno(self):
        data = self.secante(r'\arccos(x)-60', 0.3, 0.7)
        self.assertAlmostEqual(data['root'], 0.5, places=7)

    def test_arcotangente(self):
        data = self.secante(r'\arctan(x)-45', 0.5, 1.5)
        self.assertAlmostEqual(data['root'], 1.0, places=7)

    def test_inversa_de_la_directa_es_la_identidad(self):
        # asin(sin(x)) = x en grados para x en [-90, 90]: raíz de esto - 20.
        data = self.secante(r'\arcsin(\sin(x))-20', 10, 30)
        self.assertAlmostEqual(data['root'], 20.0, places=6)

    def test_motor_con_arcotangente_reciproca(self):
        # acot(x) = 45° -> x = 1. No hay LaTeX estándar para acot: se prueba el motor.
        r = metodo_secante('acot(x) - 45', 0.5, 1.5, TOL, modo_angular='deg')
        self.assertAlmostEqual(r['raiz'], 1.0, places=7)

    def test_motor_con_arcosecante(self):
        # asec(x) = 60° -> x = 2.
        r = metodo_secante('asec(x) - 60', 1.5, 2.5, TOL, modo_angular='deg')
        self.assertAlmostEqual(r['raiz'], 2.0, places=7)


class TestSinCambiosEnLoQueYaAndaba(_Base):
    def test_seno_coseno_y_tangente_en_grados(self):
        self.assertAlmostEqual(self.secante(r'\sin(x)-0.5', 20, 40)['root'], 30.0, places=7)
        self.assertAlmostEqual(self.secante(r'\cos(x)', 80, 100)['root'], 90.0, places=7)
        self.assertAlmostEqual(self.secante(r'\tan(x)-1', 40, 50)['root'], 45.0, places=7)

    def test_reciprocas_en_radianes_no_cambian(self):
        data = self.secante(r'\sec(x)-2', 1.0, 1.1, angle_mode='rad')
        self.assertAlmostEqual(data['root'], math.acos(0.5), places=7)

    def test_inversas_en_radianes_no_cambian(self):
        data = self.secante(r'\arcsin(x)-0.5', 0.3, 0.7, angle_mode='rad')
        self.assertAlmostEqual(data['root'], math.sin(0.5), places=7)


if __name__ == '__main__':
    unittest.main()
