"""
Análisis semántico y tabla de símbolos para SensorLang.

El módulo recorre el AST producido por ``parser.py`` y aplica reglas que el
análisis sintáctico no puede verificar: existencia y categoría de los pins,
definición previa de las variables, compatibilidad de tipos y división por
cero literal. No modifica el AST: produce una tabla de símbolos y una lista de
errores semánticos con la línea del AST donde se detectaron.

La tabla de símbolos es de ámbito global porque el subconjunto implementado no
tiene funciones ni bloques con ámbito propio; los bloques ``si``/``sino``
comparten el mismo ámbito del programa.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .lexer import lexer
from .parser import parsear


@dataclass
class Simbolo:
    """Entrada de la tabla de símbolos."""

    nombre: str
    categoria: str  # "pin" o "variable"
    tipo: str  # "numero", "analogico", "digital", "cadena" o "desconocido"
    ambito: str = "global"
    linea: int = 0
    usos: List[int] = field(default_factory=list)
    implicita: bool = False


@dataclass
class ErrorSemantico:
    """Error semántico detectable en el AST."""

    mensaje: str
    linea: int

    def __str__(self) -> str:
        return f"Error semántico [Línea {self.linea}]: {self.mensaje}"


class TablaDeSimbolos:
    """Colección ordenada de símbolos con información de declaración y usos."""

    def __init__(self) -> None:
        self._simbolos: Dict[str, Simbolo] = {}

    def declarar(self, simbolo: Simbolo) -> None:
        self._simbolos[simbolo.nombre] = simbolo

    def buscar(self, nombre: str) -> Optional[Simbolo]:
        return self._simbolos.get(nombre)

    def usar(self, nombre: str, linea: int) -> None:
        simbolo = self.buscar(nombre)
        if simbolo is not None and linea not in simbolo.usos:
            simbolo.usos.append(linea)

    def simbolos(self) -> List[Simbolo]:
        return list(self._simbolos.values())

    def a_filas(self) -> List[List[str]]:
        filas: List[List[str]] = []
        for simbolo in self.simbolos():
            declaracion = f"{simbolo.linea} (implícita)" if simbolo.implicita else str(simbolo.linea)
            filas.append([
                simbolo.nombre,
                simbolo.categoria,
                simbolo.tipo,
                simbolo.ambito,
                declaracion,
                ", ".join(str(u) for u in simbolo.usos) or "—",
            ])
        return filas

    def formatear(self) -> str:
        anchos = [14, 11, 11, 8, 17, 10]
        cabecera = ["NOMBRE", "CATEGORÍA", "TIPO", "ÁMBITO", "DECLARACIÓN", "USOS"]
        lineas = [
            "  ".join(texto.ljust(ancho) for texto, ancho in zip(cabecera, anchos)),
            "  ".join("-" * ancho for ancho in anchos),
        ]
        for fila in self.a_filas():
            lineas.append("  ".join(texto.ljust(ancho) for texto, ancho in zip(fila, anchos)))
        return "\n".join(lineas)


@dataclass
class ResultadoSemantico:
    """Resultado de la validación semántica de un programa."""

    tabla: TablaDeSimbolos
    errores: List[ErrorSemantico]

    @property
    def correcto(self) -> bool:
        return not self.errores

    def formatear_errores(self) -> str:
        return "\n".join(str(error) for error in self.errores) if self.errores else "Sin errores semánticos."


class AnalizadorSemantico:
    """Valida el AST y construye la tabla de símbolos."""

    def __init__(self) -> None:
        self.tabla = TablaDeSimbolos()
        self.errores: List[ErrorSemantico] = []

    # ------------------------------------------------------------------ API
    def analizar(self, ast: List[Dict[str, Any]]) -> ResultadoSemantico:
        self.tabla = TablaDeSimbolos()
        self.errores = []
        self._visitar_bloque(ast)
        return ResultadoSemantico(self.tabla, self.errores)

    def _error(self, mensaje: str, linea: int) -> None:
        self.errores.append(ErrorSemantico(mensaje, linea))

    # ------------------------------------------------------------ sentencias
    def _visitar_bloque(self, nodos: List[Dict[str, Any]]) -> None:
        for nodo in nodos:
            self._visitar(nodo)

    def _visitar(self, nodo: Dict[str, Any]) -> None:
        tipo = nodo.get("tipo")
        linea = int(nodo.get("linea", 0))

        if tipo == "declaracion_pin":
            nombre = nodo["var"]
            if self.tabla.buscar(nombre) is not None:
                self._error(f"redeclaración de '{nombre}': el nombre ya está declarado", linea)
                return
            valor = str(nodo["pin"])
            if valor.startswith("A") and valor[1:].isdigit():
                tipo_pin = "analogico"
            elif valor.replace(".", "", 1).isdigit():
                tipo_pin = "digital"
            else:
                tipo_pin = "numero"
            self.tabla.declarar(Simbolo(nombre, "pin", tipo_pin, linea=linea))

        elif tipo == "lectura":
            sensor = str(nodo["sensor"])
            self._validar_pin(sensor, linea, modo_lectura=str(nodo.get("modo", "analogo")))
            if self.tabla.buscar(nodo["var"]) is not None:
                self._error(f"redeclaración de '{nodo['var']}': el nombre ya está declarado", linea)
            else:
                self.tabla.declarar(
                    Simbolo(nodo["var"], "variable", "numero", linea=linea, implicita=True)
                )
            self.tabla.usar(sensor, linea)

        elif tipo == "asignacion":
            tipo_expr = self._validar_expresion(nodo.get("expr"), linea, "numero")
            if self.tabla.buscar(nodo["var"]) is not None:
                self.tabla.usar(nodo["var"], linea)
            else:
                self.tabla.declarar(
                    Simbolo(
                        nodo["var"],
                        "variable",
                        "numero" if tipo_expr == "cadena" else tipo_expr,
                        linea=linea,
                        implicita=True,
                    )
                )

        elif tipo == "mostrar":
            self._validar_expresion(nodo.get("expr"), linea, "cualquiera")

        elif tipo == "alerta":
            self._validar_expresion(nodo.get("expr"), linea, "cualquiera")

        elif tipo == "accion":
            pin = str(nodo["pin"])
            self._validar_pin(pin, linea, modo_lectura=None)
            self.tabla.usar(pin, linea)

        elif tipo == "esperar":
            self._validar_expresion(nodo.get("expr"), linea, "numero")

        elif tipo == "si":
            self._validar_expresion(nodo.get("izq"), linea, "numero")
            self._validar_expresion(nodo.get("der"), linea, "numero")
            self._visitar_bloque(nodo.get("bloque_si", []))
            self._visitar_bloque(nodo.get("bloque_sino", []))

    # ----------------------------------------------------------------- pins
    def _validar_pin(self, nombre: str, linea: int, modo_lectura: Optional[str]) -> None:
        """Verifica que un identificador usado como pin exista y sea adecuado."""
        es_literal = nombre.replace(".", "", 1).isdigit()
        if es_literal:
            return  # GPIO literal: el backend lo usa directamente.
        simbolo = self.tabla.buscar(nombre)
        if simbolo is None:
            self._error(f"el pin '{nombre}' no fue declarado", linea)
            return
        if simbolo.categoria != "pin":
            self._error(f"'{nombre}' es una variable, no un pin declarado", linea)
            return
        if modo_lectura is None and simbolo.tipo == "analogico":
            self._error(
                f"el pin analógico '{nombre}' no puede usarse como salida digital",
                linea,
            )
        if modo_lectura == "digital" and simbolo.tipo == "analogico":
            self._error(
                f"el pin analógico '{nombre}' no admite lectura digital",
                linea,
            )

    # ------------------------------------------------------------ expresiones
    def _validar_expresion(
        self,
        expr: Optional[Dict[str, Any]],
        linea: int,
        contexto: str,
    ) -> str:
        """Valida una expresión y devuelve su tipo inferido."""
        if not expr:
            return "desconocido"

        tipo_nodo = expr.get("tipo")
        valor = str(expr.get("valor", ""))

        if tipo_nodo == "literal":
            return "cadena" if valor.startswith(("'", '"')) else "numero"

        if tipo_nodo == "variable":
            simbolo = self.tabla.buscar(valor)
            if simbolo is None:
                self._error(f"la variable '{valor}' se usa antes de ser definida", linea)
                return "desconocido"
            self.tabla.usar(valor, linea)
            if contexto == "numero" and simbolo.tipo == "cadena":
                self._error(f"la cadena '{valor}' no es válida en una expresión numérica", linea)
            return simbolo.tipo

        if tipo_nodo == "agrupada":
            return self._validar_expresion(expr.get("expr"), linea, contexto)

        if tipo_nodo == "unaria":
            tipo_interno = self._validar_expresion(expr.get("expr"), linea, "numero")
            if contexto == "numero" and tipo_interno == "cadena":
                self._error("el operador unario requiere un operando numérico", linea)
            return "numero"

        if tipo_nodo == "binaria":
            operador = str(expr.get("op", ""))
            tipo_izq = self._validar_expresion(expr.get("izq"), linea, "numero")
            tipo_der = self._validar_expresion(expr.get("der"), linea, "numero")
            if operador in ("/", "%"):
                operando_der = expr.get("der") or {}
                if operando_der.get("tipo") == "literal" and str(operando_der.get("valor")) in ("0", "0.0"):
                    self._error(f"división por cero en la operación '{operador}'", linea)
            if tipo_izq == "cadena" or tipo_der == "cadena":
                self._error(
                    f"el operador '{operador}' requiere operandos numéricos",
                    linea,
                )
            return "numero"

        return "desconocido"


def analizar(ast: List[Dict[str, Any]]) -> ResultadoSemantico:
    """Función pública: valida el AST y retorna tabla de símbolos y errores."""
    return AnalizadorSemantico().analizar(ast)


def analizar_codigo(codigo: str) -> ResultadoSemantico:
    """Conveniencia: tokeniza, parsea y analiza una cadena de código SensorLang."""
    return analizar(parsear(lexer(codigo)))
