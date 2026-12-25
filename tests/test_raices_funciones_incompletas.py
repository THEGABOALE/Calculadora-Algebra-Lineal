"""
Regresión del issue #35: los métodos de búsqueda de raíces aceptaban
funciones incompletas y descartaban en silencio lo que sobraba
(x^{3}-2x- se leía como x^3 - 2x y devolvía una raíz).

Ahora los cuatro endpoints rechazan con 400 y un mensaje que dice qué falta:
operador al final o al principio, paréntesis sin cerrar o de más, operadores
repetidos, lugares vacíos ({}) y expresión vacía. Lo válido sigue andando:
signo menos al inicio, multiplicación implícita (2x, 2(x-1), x\\sin(x)) y
multiplicación por un negativo (x\\cdot-2).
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

TOL = 1e-8

# (ruta, payload base sin function_latex). Todos con f(x) = x^2 - 2 válida
# en el intervalo o punto de partida, para que las incompletas no fallen por
# otra razón (sin cambio de signo, etc.).
ENDPOINTS = {
    'biseccion': ('/api/v1/numeric/bisection-method', {'xi': 1, 'xu': 2, 'tolerance': TOL}),
    'regla_falsa': ('/api/v1/numeric/false-position', {'xi': 1, 'xu': 2, 'tolerance': TOL}),
    'newton': ('/api/v1/numeric/newton-raphson', {'x0': 1.5, 'tolerance': TOL}),
    'secante': ('/api/v1/numeric/secant', {'x0': 1, 'x1': 2, 'tolerance': TOL}),
}

# (entrada, palabra que el mensaje tiene que contener)
INCOMPLETAS = [
    (r'x^{3}-2x-', 'termina'),
    (r'x^{2}-2+', 'termina'),
    (r'x^{2}\cdot', 'termina'),
    (r'\frac{1}{x}-', 'termina'),
    (r'\cdot x^{2}-2', 'empieza'),
    (r'(x^{2}-2', 'paréntesis'),
    (r'\left(x^{2}-2', 'paréntesis'),
    (r'x^{2}-2)', 'paréntesis'),
    (r'x^{2}++2', 'seguidos'),
    (r'x^{2}--2', 'seguidos'),
    (r'x^{2}+\cdot 2', 'seguidos'),
    (r'x^{}-2', 'vacío'),
    (r'\frac{1}{}-x', 'vacío'),
    (r'x^{2}-()', 'vacío'),
]

VALIDAS = [
    r'x^{2}-2',
    r'-x^{2}+2',
    r'2x^{2}-4',
    r'2\left(x^{2}-2\right)',
    r'x\cdot x-2',
    r'x\sin(x)-x\sin(x)+x^{2}-2',
    r'x^{2}+x\cdot-1+x-2',
    r'\left(x-\sqrt{2}\right)\left(x+\sqrt{2}\right)',
    r'x\ -\ \frac{2}{x}',
]


class _Base(unittest.TestCase):
    def setUp(self):
        self.client = APIClient()

    def post(self, metodo, function_latex):
        ruta, base = ENDPOINTS[metodo]
        return self.client.post(ruta, {**base, 'function_latex': function_latex}, format='json')


class TestIncompletasSeRechazan(_Base):
    def test_cada_metodo_rechaza_cada_incompleta_con_mensaje(self):
        for metodo in ENDPOINTS:
            for entrada, palabra in INCOMPLETAS:
                with self.subTest(metodo=metodo, entrada=entrada):
                    r = self.post(metodo, entrada)
                    self.assertEqual(r.status_code, 400, r.data)
                    mensaje = str(r.data['error']['message'])
                    self.assertIn(palabra, mensaje.lower())

    def test_expresion_vacia(self):
        for metodo in ENDPOINTS:
            for entrada in ('', '   ', r'\ \ '):
                with self.subTest(metodo=metodo, entrada=entrada):
                    r = self.post(metodo, entrada)
                    self.assertEqual(r.status_code, 400, r.data)
                    self.assertIn('vacía', str(r.data['error']['message']).lower())

    def test_el_mensaje_nombra_el_operador_que_sobra(self):
        r = self.post('biseccion', r'x^{3}-2x-')
        self.assertIn('-', r.data['error']['message'])


class TestValidasSiguenAndando(_Base):
    def test_cada_metodo_acepta_las_validas(self):
        for metodo in ENDPOINTS:
            for entrada in VALIDAS:
                with self.subTest(metodo=metodo, entrada=entrada):
                    r = self.post(metodo, entrada)
                    self.assertEqual(r.status_code, 200, r.data)
                    self.assertAlmostEqual(abs(r.data['root']), 2 ** 0.5, places=6)


if __name__ == '__main__':
    unittest.main()
