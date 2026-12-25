"""
Regresión del issue #20: datos extremos rompían la API con 500 (el resultado
traía inf o NaN, que no son JSON válido) y las matrices o vectores vacíos se
aceptaban con 200 y un resultado vacío.

Ahora todos responden 400 con un mensaje claro:
- NaN e Infinity como dato (texto "NaN" o "Infinity", o 1e309, que json lee
  como inf). Los literales NaN/Infinity sin comillas no son JSON estándar y
  ya los rechazaba el parser de DRF con 400 ({"detail": ...}).
- resultados que desbordan la coma flotante (sumas, productos,
  determinantes, Gauss-Jordan);
- [[]], [[], []] y [] como matriz o vector.
"""
import json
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

OPERATE = '/api/v1/matrix/operate'
REDUCE = '/api/v1/matrix/reduce'
DETERMINANT = '/api/v1/matrix/determinant'
PROPERTIES = '/api/v1/matrix/properties'
VECTORS = '/api/v1/vectors/operate'
COMBINATION = '/api/v1/vectors/combination'

ENORME = [[1e200, 0], [0, 1e200]]


class _Base(unittest.TestCase):
    def setUp(self):
        self.client = APIClient()

    def post_crudo(self, url, payload):
        # json.dumps escribe NaN/Infinity sin comillas, que no es JSON estándar.
        return self.client.post(url, data=json.dumps(payload), content_type='application/json')

    def assert_400_claro(self, r, palabras):
        self.assertEqual(r.status_code, 400, getattr(r, 'data', r.content))
        mensaje = json.dumps(r.data['error']['message'], ensure_ascii=False).lower()
        self.assertTrue(any(p in mensaje for p in palabras), mensaje)


class TestNoFinitosComoDato(_Base):
    PALABRAS = ('finito', 'nan', 'infinito')

    def test_escalar_nan_e_infinity_como_texto(self):
        for valor in ('NaN', 'Infinity', '-Infinity'):
            with self.subTest(valor=valor):
                r = self.client.post(OPERATE, {'operation': 'scalar', 'A': [[1, 2]], 'scalar': valor}, format='json')
                self.assert_400_claro(r, self.PALABRAS)

    def test_literal_nan_sin_comillas_lo_rechaza_el_parser(self):
        r = self.post_crudo(OPERATE, {'operation': 'scalar', 'A': [[1, 2]], 'scalar': float('nan')})
        self.assertEqual(r.status_code, 400)
        self.assertIn('json', str(r.data['detail']).lower())

    def test_celda_infinita_en_matriz(self):
        r = self.client.post(OPERATE, {'operation': 'transpose', 'A': [[1, 'Infinity']]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_numero_que_no_entra_en_float(self):
        r = self.client.post(DETERMINANT, data='{"method": "cofactors", "A": [[1e309, 0], [0, 1]]}',
                             content_type='application/json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_celda_nan_en_sistema_y_vector(self):
        r = self.client.post(REDUCE, {'method': 'gauss', 'A': [[1, 0], [0, 'NaN']], 'b': [1, 1]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)
        r = self.client.post(VECTORS, {'operation': 'add', 'vectors': {'u': [1, 'NaN'], 'v': [1, 2]}}, format='json')
        self.assert_400_claro(r, self.PALABRAS)


class TestResultadosQueDesbordan(_Base):
    PALABRAS = ('demasiado grande', 'representar')

    def test_suma(self):
        r = self.client.post(OPERATE, {'operation': 'add', 'A': [[1.7e308]], 'B': [[1.7e308]]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_producto(self):
        r = self.client.post(OPERATE, {'operation': 'matmul', 'A': [[1e200]], 'B': [[1e200]]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_escalar(self):
        r = self.client.post(OPERATE, {'operation': 'scalar', 'A': [[1e300]], 'scalar': 1e10}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_determinante_cofactores_y_sarrus(self):
        r = self.client.post(DETERMINANT, {'method': 'cofactors', 'A': ENORME}, format='json')
        self.assert_400_claro(r, self.PALABRAS)
        A3 = [[1e200, 0, 0], [0, 1e200, 0], [0, 0, 1]]
        r = self.client.post(DETERMINANT, {'method': 'sarrus', 'A': A3}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_gauss_jordan(self):
        r = self.client.post(REDUCE, {'method': 'gauss-jordan', 'A': ENORME, 'b': [1, 1]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_vectores(self):
        r = self.client.post(VECTORS, {'operation': 'add', 'vectors': {'u': [1.7e308], 'v': [1.7e308]}}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_valores_grandes_pero_representables_siguen_andando(self):
        r = self.client.post(OPERATE, {'operation': 'add', 'A': [[1e307]], 'B': [[1e307]]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        r = self.client.post(PROPERTIES, {'A': ENORME}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['result']['rank'], 2)


class TestVacios(_Base):
    PALABRAS = ('vacía', 'vacío')

    def test_matrices_vacias_en_operate(self):
        for A in ([[]], [[], []]):
            for op in ('transpose', 'inverse'):
                with self.subTest(A=A, op=op):
                    r = self.client.post(OPERATE, {'operation': op, 'A': A}, format='json')
                    self.assert_400_claro(r, self.PALABRAS)
        r = self.client.post(OPERATE, {'operation': 'add', 'A': [[]], 'B': [[]]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)
        r = self.client.post(OPERATE, {'operation': 'sum_many', 'matrices': [[[]], [[]]]}, format='json')
        self.assert_400_claro(r, self.PALABRAS)

    def test_matriz_vacia_en_las_demas_rutas(self):
        casos = [
            (REDUCE, {'method': 'gauss', 'A': [[]], 'b': [1]}),
            (REDUCE, {'method': 'gauss', 'Ab': [[], []]}),
            (DETERMINANT, {'method': 'cofactors', 'A': [[]]}),
            (PROPERTIES, {'A': [[]]}),
            (COMBINATION, {'A': [[]], 'b': [1]}),
        ]
        for url, payload in casos:
            with self.subTest(url=url, payload=payload):
                self.assert_400_claro(self.client.post(url, payload, format='json'), self.PALABRAS)

    def test_vectores_vacios(self):
        for op, vectores, escalares in (
            ('add', {'u': [], 'v': []}, None),
            ('escalar', {'u': []}, {'c': 2}),
            ('dot', {'v': [], 'w': []}, None),
        ):
            with self.subTest(op=op):
                payload = {'operation': op, 'vectors': vectores}
                if escalares:
                    payload['scalars'] = escalares
                r = self.client.post(VECTORS, payload, format='json')
                self.assert_400_claro(r, self.PALABRAS)


if __name__ == '__main__':
    unittest.main()
