"""
Campos numéricos vacíos o mal escritos en los métodos de búsqueda de raíces.

El formulario manda parseFloat('') = NaN, que JSON convierte en null, y la
API respondía con el mensaje de Django en inglés ("This field may not be
null.") sin decir qué campo faltaba. Ahora cada campo tiene su mensaje en
español que lo nombra, igual que la función (_FUNCION_VACIA).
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

FUNCION = r'x^{2}-2'

# ruta, payload válido, campo de iteraciones, {campo: texto que nombra el campo}
ENDPOINTS = {
    'biseccion': (
        '/api/v1/numeric/bisection-method',
        {'function_latex': FUNCION, 'xi': 1, 'xu': 2, 'tolerance': 1e-8},
        'max_iter',
        {'xi': '(xi)', 'xu': '(xu)', 'tolerance': 'tolerancia'},
    ),
    'regla_falsa': (
        '/api/v1/numeric/false-position',
        {'function_latex': FUNCION, 'xi': 1, 'xu': 2, 'tolerance': 1e-8},
        'max_iterations',
        {'xi': '(xi)', 'xu': '(xu)', 'tolerance': 'tolerancia'},
    ),
    'newton': (
        '/api/v1/numeric/newton-raphson',
        {'function_latex': FUNCION, 'x0': 1.5, 'tolerance': 1e-8},
        'max_iterations',
        {'x0': '(x0)', 'tolerance': 'tolerancia'},
    ),
    'secante': (
        '/api/v1/numeric/secant',
        {'function_latex': FUNCION, 'x0': 1, 'x1': 2, 'tolerance': 1e-8},
        'max_iterations',
        {'x0': '(x0)', 'x1': '(x1)', 'tolerance': 'tolerancia'},
    ),
}

EN_INGLES = ('This field', 'valid number', 'valid integer', 'Ensure this', 'required.')


class _Base(unittest.TestCase):
    def setUp(self):
        self.client = APIClient(raise_request_exception=False)

    def rechazo(self, ruta, payload):
        r = self.client.post(ruta, payload, format='json')
        self.assertEqual(r.status_code, 400, getattr(r, 'data', None))
        self.assertEqual(r.data['error']['code'], 'VALIDATION_ERROR')
        mensajes = r.data['error']['message']
        texto = ' '.join(str(m) for lista in mensajes.values() for m in lista)
        for ingles in EN_INGLES:
            self.assertNotIn(ingles, texto)
        return mensajes, texto


class TestCampoVacio(_Base):
    def test_null_dice_cual_falta(self):
        # Lo que llega hoy desde el formulario con el campo vacío.
        for metodo, (ruta, valido, _, campos) in ENDPOINTS.items():
            for campo, nombre in campos.items():
                with self.subTest(metodo=metodo, campo=campo):
                    mensajes, texto = self.rechazo(ruta, {**valido, campo: None})
                    self.assertEqual(list(mensajes), [campo])
                    self.assertIn('Falta', texto)
                    self.assertIn(nombre, texto)

    def test_campo_ausente_dice_cual_falta(self):
        for metodo, (ruta, valido, _, campos) in ENDPOINTS.items():
            for campo, nombre in campos.items():
                with self.subTest(metodo=metodo, campo=campo):
                    payload = {k: v for k, v in valido.items() if k != campo}
                    _, texto = self.rechazo(ruta, payload)
                    self.assertIn('Falta', texto)
                    self.assertIn(nombre, texto)

    def test_varios_vacios_los_nombra_a_todos(self):
        ruta, valido, _, campos = ENDPOINTS['biseccion']
        mensajes, texto = self.rechazo(ruta, {**valido, 'xi': None, 'tolerance': None})
        self.assertEqual(sorted(mensajes), ['tolerance', 'xi'])
        self.assertIn('(xi)', texto)
        self.assertIn('tolerancia', texto)


class TestValorMalEscrito(_Base):
    def test_texto_no_numerico(self):
        for metodo, (ruta, valido, _, campos) in ENDPOINTS.items():
            for campo, nombre in campos.items():
                with self.subTest(metodo=metodo, campo=campo):
                    _, texto = self.rechazo(ruta, {**valido, campo: 'abc'})
                    self.assertIn('número', texto)
                    self.assertIn(nombre, texto)

    def test_no_finito(self):
        for valor in ('NaN', 'Infinity', '-Infinity'):
            with self.subTest(valor=valor):
                _, texto = self.rechazo(ENDPOINTS['newton'][0], {**ENDPOINTS['newton'][1], 'x0': valor})
                self.assertIn('finito', texto)
                self.assertIn('(x0)', texto)

    def test_maximo_de_iteraciones(self):
        for metodo, (ruta, valido, campo_iter, _) in ENDPOINTS.items():
            for valor, palabra in ((None, 'entero'), ('abc', 'entero'), (1.5, 'entero'), (0, 'al menos 1')):
                with self.subTest(metodo=metodo, valor=valor):
                    _, texto = self.rechazo(ruta, {**valido, campo_iter: valor})
                    self.assertIn('iteraciones', texto)
                    self.assertIn(palabra, texto)

    def test_lo_valido_sigue_andando(self):
        for metodo, (ruta, valido, campo_iter, _) in ENDPOINTS.items():
            with self.subTest(metodo=metodo):
                r = self.client.post(ruta, {**valido, campo_iter: 50}, format='json')
                self.assertEqual(r.status_code, 200, getattr(r, 'data', None))
                r = self.client.post(ruta, valido, format='json')
                self.assertEqual(r.status_code, 200, getattr(r, 'data', None))


if __name__ == '__main__':
    unittest.main()
