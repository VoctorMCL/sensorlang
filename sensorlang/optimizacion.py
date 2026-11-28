"""
Optimizaciones básicas sobre la representación intermedia de SensorLang.

Se aplican tres transformaciones locales y verificables:

1. **Plegado de constantes**: ``t1 = 400 + 200`` se convierte en ``t1 = 600``.
2. **Propagación de constantes**: si ``t1`` vale ``600``, ``umbral = t1`` se
   convierte en ``umbral = 600``. Solo se propagan temporales ``tN``; como el
   generador de IR crea un temporal nuevo por cada expresión, ningún temporal
   se reasigna y la sustitución es segura incluso con saltos condicionales.
3. **Eliminación de código muerto**: se retiran las instrucciones temporales
   cuyo resultado ya no es utilizado por ninguna instrucción posterior.

El módulo no reescribe el AST ni el código C++: actúa únicamente sobre la IR.
"""

import re
from dataclasses import dataclass, replace
from typing import List

from .ir import InstruccionIR, _aplicar, _es_numero


@dataclass
class Cambio:
    """Registro de una transformación aplicada a la IR."""

    regla: str
    antes: str
    despues: str
    linea: int = 0


@dataclass
class ResultadoOptimizacion:
    """IR optimizada y registro de los cambios aplicados."""

    instrucciones: List[InstruccionIR]
    cambios: List[Cambio]

    @property
    def cantidad_cambios(self) -> int:
        return len(self.cambios)

    def a_filas(self) -> List[List[str]]:
        return [
            [str(i), cambio.regla, cambio.antes, cambio.despues]
            for i, cambio in enumerate(self.cambios, start=1)
        ]

    def formatear_cambios(self) -> str:
        if not self.cambios:
            return "No se aplicaron optimizaciones."
        anchos = [4, 26, 42, 42]
        cabecera = ["#", "REGLA", "ANTES", "DESPUÉS"]
        lineas = [
            "  ".join(texto.ljust(ancho) for texto, ancho in zip(cabecera, anchos)),
            "  ".join("-" * ancho for ancho in anchos),
        ]
        for fila in self.a_filas():
            lineas.append("  ".join(texto.ljust(ancho) for texto, ancho in zip(fila, anchos)))
        return "\n".join(lineas)


def _formatear_numero(valor) -> str:
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def optimizar(instrucciones: List[InstruccionIR]) -> ResultadoOptimizacion:
    """Aplica plegado, propagación y eliminación de código muerto sobre la IR."""
    cambios: List[Cambio] = []
    constantes = {}
    primera_pasada: List[InstruccionIR] = []

    for instruccion in instrucciones:
        original = str(instruccion)
        actual = replace(instruccion)

        # 2. Propagación: sustituye temporales conocidos por su valor literal.
        if actual.op1 in constantes:
            actual.op1 = constantes[actual.op1]
        if actual.op2 in constantes:
            actual.op2 = constantes[actual.op2]

        # 1. Plegado de operaciones con ambos operandos literales.
        plegada = None
        if actual.operacion == "bin" and _es_numero(actual.op1) and _es_numero(actual.op2):
            resultado = _aplicar(actual.operador, float(actual.op1), float(actual.op2))
            plegada = replace(actual, operacion="asignar", op1=_formatear_numero(resultado), operador="", op2="")
        elif actual.operacion == "un" and _es_numero(actual.op1):
            resultado = _aplicar(actual.operador, 0, float(actual.op1))
            plegada = replace(actual, operacion="asignar", op1=_formatear_numero(resultado), operador="")

        if plegada is not None:
            primera_pasada.append(plegada)
            if str(plegada) != original:
                cambios.append(Cambio("Plegado de constantes", original, str(plegada), plegada.linea))
            if re.match(r"^t\d+$", plegada.destino):
                constantes[plegada.destino] = plegada.op1
            continue

        # Registro de la propagación cuando modificó la instrucción.
        if str(actual) != original:
            cambios.append(Cambio("Propagación de constantes", original, str(actual), actual.linea))

        if actual.operacion == "asignar" and re.match(r"^t\d+$", actual.destino):
            if _es_numero(actual.op1):
                constantes[actual.destino] = actual.op1

        primera_pasada.append(actual)

    # 3. Eliminación de temporales que ya nadie consume.
    usos = set()
    for instruccion in primera_pasada:
        if instruccion.op1 and re.match(r"^t\d+$", instruccion.op1):
            usos.add(instruccion.op1)
        if instruccion.op2 and re.match(r"^t\d+$", instruccion.op2):
            usos.add(instruccion.op2)

    segunda_pasada: List[InstruccionIR] = []
    for instruccion in primera_pasada:
        es_temporal = bool(re.match(r"^t\d+$", instruccion.destino))
        es_productiva = instruccion.operacion in ("asignar", "bin", "un", "leer")
        if es_temporal and es_productiva and instruccion.destino not in usos:
            cambios.append(Cambio("Eliminación de código muerto", str(instruccion), "(instrucción eliminada)", instruccion.linea))
            continue
        segunda_pasada.append(instruccion)

    return ResultadoOptimizacion(segunda_pasada, cambios)
