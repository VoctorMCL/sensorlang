"""Pruebas de la entrega final: análisis semántico, tabla de símbolos, IR y optimización."""

import os
import unittest

from sensorlang.lexer import lexer
from sensorlang.parser import parsear
from sensorlang.semantico import analizar, analizar_codigo
from sensorlang.ir import generar_ir, formatear_ir, simular_ir
from sensorlang.optimizacion import optimizar

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONDUCTOR = os.path.join(BASE_DIR, "pruebas", "conductor", "sistema_alerta.sl")
ERROR_SEMANTICO = os.path.join(
    BASE_DIR, "pruebas", "errores", "error_semantico_pin_y_variable.sl"
)


def _leer(ruta):
    with open(ruta, "r", encoding="utf-8") as archivo:
        return archivo.read()


def _ast_conductor():
    return parsear(lexer(_leer(CONDUCTOR)))


class TestAnalisisSemantico(unittest.TestCase):
    def test_caso_conductor_es_semanticamente_valido(self):
        resultado = analizar(_ast_conductor())
        self.assertTrue(resultado.correcto, resultado.formatear_errores())

    def test_tabla_de_simbolos_registra_categoria_tipo_ambito_y_usos(self):
        tabla = analizar(_ast_conductor()).tabla
        nombres = {simbolo.nombre: simbolo for simbolo in tabla.simbolos()}
        self.assertEqual(nombres["led"].categoria, "pin")
        self.assertEqual(nombres["led"].tipo, "digital")
        self.assertEqual(nombres["sensor_luz"].tipo, "analogico")
        self.assertEqual(nombres["promedio"].categoria, "variable")
        self.assertEqual(nombres["promedio"].ambito, "global")
        self.assertTrue(nombres["promedio"].implicita)
        self.assertIn(13, nombres["promedio"].usos)

    def test_errores_semanticos_del_caso_de_prueba(self):
        resultado = analizar(parsear(lexer(_leer(ERROR_SEMANTICO))))
        mensajes = " ".join(str(error) for error in resultado.errores)
        self.assertFalse(resultado.correcto)
        self.assertEqual(len(resultado.errores), 2)
        self.assertIn("pin 'bomba' no fue declarado", mensajes)
        self.assertIn("variable 'valor' se usa antes de ser definida", mensajes)

    def test_redeclaracion_de_pin(self):
        resultado = analizar_codigo("pin led = 2; pin led = 3;")
        self.assertIn("redeclaración de 'led'", str(resultado.errores[0]))

    def test_pin_analogico_no_puede_ser_salida_digital(self):
        resultado = analizar_codigo("pin sensor = A0; encender(sensor);")
        self.assertIn("pin analógico", str(resultado.errores[0]))

    def test_division_por_cero_literal(self):
        resultado = analizar_codigo("x = 10 / 0;")
        self.assertIn("división por cero", str(resultado.errores[0]))

    def test_cadena_en_expresion_aritmetica(self):
        resultado = analizar_codigo('x = "texto" + 2;')
        self.assertIn("operandos numéricos", str(resultado.errores[0]))


class TestRepresentacionIntermedia(unittest.TestCase):
    def setUp(self):
        self.ir = generar_ir(_ast_conductor())
        self.texto = formatear_ir(self.ir)

    def test_temporales_etiquetas_y_saltos(self):
        self.assertIn("L0:", self.texto)
        self.assertIn("ifFalse", self.texto)
        self.assertIn("goto", self.texto)
        self.assertIn("t3 = luz + gas", self.texto)
        self.assertIn("t6 = promedio >= umbral", self.texto)

    def test_lectura_resuelve_el_alias_del_pin(self):
        self.assertIn("t1 = leer_analogo(A0)", self.texto)
        self.assertIn("t2 = leer_analogo(A3)", self.texto)

    def test_simulador_recorre_los_dos_bloques_del_condicional(self):
        alto = simular_ir(self.ir, {"A0": 300, "A3": 900})
        bajo = simular_ir(self.ir, {"A0": 100, "A3": 100})
        self.assertEqual(alto["variables"]["promedio"], 600.0)
        self.assertIn(("alerta", "Gas detectado"), alto["registros"])
        self.assertIn(("mostrar", 90.0), bajo["registros"])


class TestOptimizacion(unittest.TestCase):
    def setUp(self):
        self.ir = generar_ir(_ast_conductor())
        self.resultado = optimizar(self.ir)
        self.texto = formatear_ir(self.resultado.instrucciones)

    def test_aplica_plegado_propagacion_y_codigo_muerto(self):
        reglas = {cambio.regla for cambio in self.resultado.cambios}
        self.assertIn("Plegado de constantes", reglas)
        self.assertIn("Propagación de constantes", reglas)
        self.assertIn("Eliminación de código muerto", reglas)
        self.assertIn("umbral = 600", self.texto)
        self.assertIn("esperar 250", self.texto)
        self.assertNotIn("400 + 200", self.texto)
        self.assertNotIn("100 + 150", self.texto)

    def test_equivalencia_de_comportamiento_antes_y_despues(self):
        for entradas in ({"A0": 300, "A3": 900}, {"A0": 100, "A3": 100}):
            with self.subTest(entradas=entradas):
                antes = simular_ir(self.ir, entradas)
                despues = simular_ir(self.resultado.instrucciones, entradas)
                self.assertEqual(antes["variables"], despues["variables"])
                self.assertEqual(antes["registros"], despues["registros"])
        self.assertLess(
            self.resultado.cantidad_cambios,
            10,
        )

    def test_no_quedan_operaciones_plegables(self):
        for instruccion in self.resultado.instrucciones:
            if instruccion.operacion == "bin":
                self.assertFalse(
                    instruccion.op1.replace(".", "", 1).isdigit()
                    and instruccion.op2.replace(".", "", 1).isdigit()
                )


if __name__ == "__main__":
    unittest.main()
