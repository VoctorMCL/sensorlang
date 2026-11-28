"""Pruebas de la segunda entrega: lexer, parser, árbol sintáctico y AST.

Los casos de prueba viven en ``pruebas/validos`` y ``pruebas/errores`` para
que la evidencia sea reproducible desde la línea de comandos.
"""

import os
import unittest

from sensorlang.lexer import lexer, LexerError
from sensorlang.parser import (
    parsear,
    parsear_con_arbol,
    formatear_arbol,
    ParserError,
)
from sensorlang.generador import generar_cpp

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDOS_DIR = os.path.join(BASE_DIR, "pruebas", "validos")
ERRORES_DIR = os.path.join(BASE_DIR, "pruebas", "errores")


def _leer(ruta: str) -> str:
    with open(ruta, "r", encoding="utf-8") as archivo:
        return archivo.read()


def _archivos(directorio: str):
    return sorted(
        os.path.join(directorio, nombre)
        for nombre in os.listdir(directorio)
        if nombre.endswith(".sl")
    )


class TestProgramasValidos(unittest.TestCase):
    def test_hay_al_menos_dos_programas_validos(self):
        self.assertGreaterEqual(len(_archivos(VALIDOS_DIR)), 2)

    def test_programas_validos_generan_tokens_arbol_y_ast(self):
        for ruta in _archivos(VALIDOS_DIR):
            with self.subTest(archivo=os.path.basename(ruta)):
                tokens = list(lexer(_leer(ruta)))
                self.assertGreater(len(tokens), 0)
                self.assertTrue(all(t.linea >= 1 and t.columna >= 1 for t in tokens))

                ast, arbol = parsear_con_arbol(tokens)
                self.assertIsNotNone(arbol)
                self.assertEqual(arbol.regla, "programa")
                self.assertGreaterEqual(len(ast), 3)

                texto_arbol = formatear_arbol(arbol)
                self.assertIn("instruccion", texto_arbol)
                self.assertIn("programa", texto_arbol)

                cpp = generar_cpp(ast)
                self.assertIn("void loop()", cpp)
                self.assertIn("void setup()", cpp)

    def test_ast_conserva_jerarquia_del_condicional(self):
        ruta = os.path.join(VALIDOS_DIR, "monitor_ambiente.sl")
        ast, _ = parsear_con_arbol(lexer(_leer(ruta)))

        condicionales = [n for n in ast if n["tipo"] == "si"]
        self.assertEqual(len(condicionales), 1)
        self.assertEqual(condicionales[0]["op"], ">=")
        self.assertGreaterEqual(len(condicionales[0]["bloque_si"]), 2)
        self.assertGreaterEqual(len(condicionales[0]["bloque_sino"]), 2)

        anidados = [n for n in condicionales[0]["bloque_si"] if n["tipo"] == "si"]
        self.assertEqual(len(anidados), 1)
        self.assertEqual(anidados[0]["op"], ">")


class TestExpresiones(unittest.TestCase):
    def test_precedencia_y_asociatividad(self):
        ast = parsear(lexer("x = 2 + 3 * 4;"))
        expr = ast[0]["expr"]
        self.assertEqual(expr["tipo"], "binaria")
        self.assertEqual(expr["op"], "+")
        self.assertEqual(expr["der"]["op"], "*")
        self.assertEqual(ast[0]["valor"], "2 + 3 * 4")

    def test_parentesis_cambian_el_agrupamiento(self):
        ast = parsear(lexer("x = (2 + 3) * 4;"))
        expr = ast[0]["expr"]
        self.assertEqual(expr["tipo"], "binaria")
        self.assertEqual(expr["op"], "*")
        self.assertEqual(expr["izq"]["tipo"], "agrupada")
        self.assertEqual(ast[0]["valor"], "(2 + 3) * 4")

    def test_expresion_incompleta_es_rechazada(self):
        with self.assertRaises(ParserError):
            parsear(lexer("x = 5 + ;"))

    def test_condicion_sin_operador_es_rechazada(self):
        with self.assertRaises(ParserError):
            parsear(lexer("si (temperatura) { encender(led); }"))


class TestErroresLexicos(unittest.TestCase):
    def test_hay_al_menos_dos_errores_lexicos(self):
        archivos = [
            ruta for ruta in _archivos(ERRORES_DIR)
            if "lexico" in os.path.basename(ruta)
        ]
        self.assertGreaterEqual(len(archivos), 2)

    def test_casos_lexicos_reportan_linea_y_columna(self):
        for ruta in _archivos(ERRORES_DIR):
            if "lexico" not in os.path.basename(ruta):
                continue
            with self.subTest(archivo=os.path.basename(ruta)):
                with self.assertRaises(LexerError) as contexto:
                    list(lexer(_leer(ruta)))
                self.assertGreaterEqual(contexto.exception.linea, 1)
                self.assertGreaterEqual(contexto.exception.columna, 1)


class TestErroresSintacticos(unittest.TestCase):
    def test_hay_al_menos_dos_errores_sintacticos(self):
        archivos = [
            ruta for ruta in _archivos(ERRORES_DIR)
            if "sintactico" in os.path.basename(ruta)
        ]
        self.assertGreaterEqual(len(archivos), 2)

    def test_casos_sintacticos_son_rechazados(self):
        for ruta in _archivos(ERRORES_DIR):
            if "sintactico" not in os.path.basename(ruta):
                continue
            with self.subTest(archivo=os.path.basename(ruta)):
                with self.assertRaises(ParserError):
                    parsear(lexer(_leer(ruta)))


class TestArbolSintactico(unittest.TestCase):
    def test_el_arbol_evidencia_las_producciones(self):
        codigo = """pin led = 2;
encender(led);
si (led > 0) {
    apagar(led);
} sino {
    encender(led);
}
"""
        _, arbol = parsear_con_arbol(lexer(codigo))
        texto = formatear_arbol(arbol)

        for produccion in (
            "programa",
            "declaracion_pin",
            "accion",
            "condicional",
            "condicion",
            "bloque",
            "sino",
        ):
            self.assertIn(produccion, texto)

    def test_el_arbol_es_serializable(self):
        _, arbol = parsear_con_arbol(lexer("pin led = 2; encender(led);"))
        data = arbol.a_dict()
        self.assertEqual(data["regla"], "programa")
        self.assertIn("hijos", data)
        self.assertEqual(data["hijos"][0]["regla"], "instruccion")


if __name__ == "__main__":
    unittest.main()
