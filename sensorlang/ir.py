"""
Representación intermedia (IR) para SensorLang.

Genera código de tres direcciones a partir del AST: cada operación tiene a lo
sumo un destino y dos operandos. Las expresiones se descomponen en temporales
``t1, t2, ...``; los condicionales se traducen con etiquetas ``L0, L1, ...`` y
saltos condicionales ``ifFalse``. El módulo incluye además un simulador muy
simple de la IR, utilizado para comprobar que la optimización conserva el
comportamiento del programa.
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .lexer import lexer
from .parser import parsear


@dataclass
class InstruccionIR:
    """Una instrucción de tres direcciones."""

    operacion: str
    destino: str = ""
    op1: str = ""
    operador: str = ""
    op2: str = ""
    etiqueta: str = ""
    linea: int = 0

    def __str__(self) -> str:
        if self.operacion == "label":
            return f"{self.etiqueta}:"
        sangria = "  "
        if self.operacion == "asignar":
            return f"{sangria}{self.destino} = {self.op1}"
        if self.operacion == "bin":
            return f"{sangria}{self.destino} = {self.op1} {self.operador} {self.op2}"
        if self.operacion == "un":
            return f"{sangria}{self.destino} = {self.operador}{self.op1}"
        if self.operacion == "leer":
            return f"{sangria}{self.destino} = leer_{self.operador}({self.op1})"
        if self.operacion == "mostrar":
            return f"{sangria}mostrar {self.op1}"
        if self.operacion == "alerta":
            return f"{sangria}alerta {self.op1}"
        if self.operacion == "esperar":
            return f"{sangria}esperar {self.op1}"
        if self.operacion == "ifFalse":
            return f"{sangria}ifFalse {self.op1} goto {self.etiqueta}"
        if self.operacion == "goto":
            return f"{sangria}goto {self.etiqueta}"
        return f"{sangria}{self.operacion}"


class GeneradorIR:
    """Traduce el AST a una lista de instrucciones de tres direcciones."""

    def __init__(self) -> None:
        self.instrucciones: List[InstruccionIR] = []
        self._pines: Dict[str, str] = {}
        self._temp = 0
        self._etiqueta = 0

    def _nuevo_temp(self) -> str:
        self._temp += 1
        return f"t{self._temp}"

    def _nueva_etiqueta(self) -> str:
        nombre = f"L{self._etiqueta}"
        self._etiqueta += 1
        return nombre

    def _emitir(self, instruccion: InstruccionIR) -> None:
        self.instrucciones.append(instruccion)

    def generar(self, ast: List[Dict[str, Any]]) -> List[InstruccionIR]:
        self.instrucciones = []
        self._pines = {
            nodo["var"]: str(nodo["pin"])
            for nodo in ast
            if nodo.get("tipo") == "declaracion_pin"
        }
        self._temp = 0
        self._etiqueta = 0
        self._emitir(InstruccionIR("label", etiqueta=self._nueva_etiqueta()))
        self._visitar_bloque(ast)
        return self.instrucciones

    def _resolver_pin(self, nombre: str) -> str:
        """Sustituye el alias declarado por su GPIO/alias analógico real."""
        return self._pines.get(nombre, nombre)

    def _visitar_bloque(self, nodos: List[Dict[str, Any]]) -> None:
        for nodo in nodos:
            self._visitar(nodo)

    def _visitar(self, nodo: Dict[str, Any]) -> None:
        tipo = nodo.get("tipo")
        linea = int(nodo.get("linea", 0))

        if tipo == "declaracion_pin":
            self._emitir(InstruccionIR("asignar", destino=nodo["var"], op1=str(nodo["pin"]), linea=linea))

        elif tipo == "lectura":
            temporal = self._nuevo_temp()
            self._emitir(
                InstruccionIR(
                    "leer",
                    destino=temporal,
                    op1=self._resolver_pin(str(nodo["sensor"])),
                    operador=str(nodo.get("modo", "analogo")),
                    linea=linea,
                )
            )
            self._emitir(InstruccionIR("asignar", destino=nodo["var"], op1=temporal, linea=linea))

        elif tipo == "asignacion":
            operando = self._bajar_expresion(nodo.get("expr"), linea)
            self._emitir(InstruccionIR("asignar", destino=nodo["var"], op1=operando, linea=linea))

        elif tipo == "mostrar":
            operando = self._bajar_expresion(nodo.get("expr"), linea)
            self._emitir(InstruccionIR("mostrar", op1=operando, linea=linea))

        elif tipo == "alerta":
            operando = self._bajar_expresion(nodo.get("expr"), linea)
            self._emitir(InstruccionIR("alerta", op1=operando, linea=linea))

        elif tipo == "esperar":
            operando = self._bajar_expresion(nodo.get("expr"), linea)
            self._emitir(InstruccionIR("esperar", op1=operando, linea=linea))

        elif tipo == "si":
            izq = self._bajar_expresion(nodo.get("izq"), linea)
            der = self._bajar_expresion(nodo.get("der"), linea)
            condicion = self._nuevo_temp()
            self._emitir(
                InstruccionIR(
                    "bin",
                    destino=condicion,
                    op1=izq,
                    operador=str(nodo["op"]),
                    op2=der,
                    linea=linea,
                )
            )

            sin_else = not nodo.get("bloque_sino")
            destino_salto = self._nueva_etiqueta()  # inicio del 'sino' o fin del 'si'
            fin = None if sin_else else self._nueva_etiqueta()

            # Cuando hay 'sino' se salta al inicio del bloque alternativo;
            # cuando no lo hay, directamente al final del condicional.
            self._emitir(
                InstruccionIR("ifFalse", op1=condicion, etiqueta=destino_salto, linea=linea)
            )
            self._visitar_bloque(nodo.get("bloque_si", []))

            if sin_else:
                self._emitir(InstruccionIR("label", etiqueta=destino_salto, linea=linea))
            else:
                assert fin is not None
                self._emitir(InstruccionIR("goto", etiqueta=fin, linea=linea))
                self._emitir(InstruccionIR("label", etiqueta=destino_salto, linea=linea))
                self._visitar_bloque(nodo.get("bloque_sino", []))
                self._emitir(InstruccionIR("label", etiqueta=fin, linea=linea))

    def _bajar_expresion(self, expr: Optional[Dict[str, Any]], linea: int) -> str:
        """Descompone una expresión y retorna el operando que la representa."""
        if not expr:
            return "0"
        tipo = expr.get("tipo")
        valor = str(expr.get("valor", ""))

        if tipo in ("literal", "variable"):
            return valor
        if tipo == "agrupada":
            return self._bajar_expresion(expr.get("expr"), linea)
        if tipo == "unaria":
            operando = self._bajar_expresion(expr.get("expr"), linea)
            destino = self._nuevo_temp()
            self._emitir(
                InstruccionIR("un", destino=destino, op1=operando, operador=str(expr.get("op")), linea=linea)
            )
            return destino
        if tipo == "binaria":
            izq = self._bajar_expresion(expr.get("izq"), linea)
            der = self._bajar_expresion(expr.get("der"), linea)
            destino = self._nuevo_temp()
            self._emitir(
                InstruccionIR(
                    "bin",
                    destino=destino,
                    op1=izq,
                    operador=str(expr.get("op")),
                    op2=der,
                    linea=linea,
                )
            )
            return destino
        return valor or "0"


def generar_ir(ast: List[Dict[str, Any]]) -> List[InstruccionIR]:
    """Genera código de tres direcciones para el AST indicado."""
    return GeneradorIR().generar(ast)


def generar_ir_codigo(codigo: str) -> List[InstruccionIR]:
    """Conveniencia: tokeniza, parsea y genera IR para una cadena SensorLang."""
    return generar_ir(parsear(lexer(codigo)))


def formatear_ir(instrucciones: List[InstruccionIR]) -> str:
    """Representación textual legible de la IR."""
    return "\n".join(str(instruccion) for instruccion in instrucciones)


# =========================================================================
# Simulador de la IR (verificación de comportamiento)
# =========================================================================
_NUMERO = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _es_numero(texto: str) -> bool:
    """Indica si una cadena es un literal numérico de la IR."""
    return bool(_NUMERO.match(str(texto)))


def _valor_ir(operando: str, variables: Dict[str, Any]) -> Any:
    texto = str(operando)
    if _NUMERO.match(texto):
        return float(texto) if "." in texto else int(texto)
    if len(texto) >= 2 and texto[0] == texto[-1] and texto[0] in ("'", '"'):
        return texto[1:-1]
    return variables.get(texto, 0)


def _aplicar(operador: str, izq: Any, der: Any) -> Any:
    try:
        if operador == "+":
            return izq + der
        if operador == "-":
            return izq - der
        if operador == "*":
            return izq * der
        if operador == "/":
            return izq / der if der != 0 else 0
        if operador == "%":
            return izq % der if der != 0 else 0
        if operador == "==":
            return 1 if izq == der else 0
        if operador == "!=":
            return 1 if izq != der else 0
        if operador == "<":
            return 1 if izq < der else 0
        if operador == ">":
            return 1 if izq > der else 0
        if operador == "<=":
            return 1 if izq <= der else 0
        if operador == ">=":
            return 1 if izq >= der else 0
    except (TypeError, ZeroDivisionError):
        return 0
    return 0


def simular_ir(
    instrucciones: List[InstruccionIR],
    entradas: Optional[Dict[str, Any]] = None,
    max_pasos: int = 1000,
) -> Dict[str, Any]:
    """
    Ejecuta la IR con valores de sensor provistos en ``entradas``.

    Retorna un diccionario con las variables visibles (sin temporales), los
    eventos de telemetria/alerta/espera y la cantidad de pasos ejecutados.
    """
    entradas = entradas or {}
    variables: Dict[str, Any] = {}
    registros: List[Tuple[str, Any]] = []
    etiquetas = {
        instruccion.etiqueta: indice
        for indice, instruccion in enumerate(instrucciones)
        if instruccion.operacion == "label"
    }

    pc = 0
    pasos = 0
    while pc < len(instrucciones) and pasos < max_pasos:
        instruccion = instrucciones[pc]
        pasos += 1
        operacion = instruccion.operacion

        if operacion == "label":
            pc += 1
        elif operacion == "asignar":
            variables[instruccion.destino] = _valor_ir(instruccion.op1, variables)
            pc += 1
        elif operacion == "bin":
            izq = _valor_ir(instruccion.op1, variables)
            der = _valor_ir(instruccion.op2, variables)
            variables[instruccion.destino] = _aplicar(instruccion.operador, izq, der)
            pc += 1
        elif operacion == "un":
            operando = _valor_ir(instruccion.op1, variables)
            variables[instruccion.destino] = _aplicar(instruccion.operador, 0, operando)
            pc += 1
        elif operacion == "leer":
            variables[instruccion.destino] = entradas.get(instruccion.op1, 0)
            pc += 1
        elif operacion == "mostrar":
            registros.append(("mostrar", _valor_ir(instruccion.op1, variables)))
            pc += 1
        elif operacion == "alerta":
            registros.append(("alerta", _valor_ir(instruccion.op1, variables)))
            pc += 1
        elif operacion == "esperar":
            registros.append(("esperar", _valor_ir(instruccion.op1, variables)))
            pc += 1
        elif operacion == "ifFalse":
            if not bool(_valor_ir(instruccion.op1, variables)):
                pc = etiquetas.get(instruccion.etiqueta, pc + 1)
            else:
                pc += 1
        elif operacion == "goto":
            pc = etiquetas.get(instruccion.etiqueta, pc + 1)
        else:
            pc += 1

    visibles = {
        nombre: valor
        for nombre, valor in variables.items()
        if not (len(nombre) > 1 and nombre[0] == "t" and nombre[1:].isdigit())
    }
    return {"variables": visibles, "registros": registros, "pasos": pasos}
