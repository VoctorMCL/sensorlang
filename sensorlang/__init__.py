"""
SensorLang: Compilador para ESP32 con soporte de WiFi, OTA y Telemetría.
"""

from .lexer import lexer, Token, LexerError
from .parser import (
    parsear,
    parsear_con_arbol,
    Parser,
    ParserError,
    NodoArbol,
    formatear_arbol,
    arbol_a_dict,
)
from .semantico import (
    analizar as analizar_semantica,
    AnalizadorSemantico,
    ErrorSemantico,
    ResultadoSemantico,
    Simbolo,
    TablaDeSimbolos,
)
from .ir import (
    InstruccionIR,
    generar_ir,
    formatear_ir,
    simular_ir,
)
from .optimizacion import Cambio, ResultadoOptimizacion, optimizar
from .generador import generar_cpp
from .esp32_tools import (
    FQBN_ESP32,
    detectar_info_puertos_usb,
    detectar_puerto_esp32_automatico,
    listar_puertos_usb,
    compilar_sensorlang_a_cpp,
    compilar_con_arduino_cli,
    subir_firmware_wifi,
    subir_firmware_usb,
)

__version__ = "2.0.0"
__all__ = [
    "lexer",
    "Token",
    "LexerError",
    "parsear",
    "parsear_con_arbol",
    "Parser",
    "ParserError",
    "NodoArbol",
    "formatear_arbol",
    "arbol_a_dict",
    "analizar_semantica",
    "AnalizadorSemantico",
    "ErrorSemantico",
    "ResultadoSemantico",
    "Simbolo",
    "TablaDeSimbolos",
    "InstruccionIR",
    "generar_ir",
    "formatear_ir",
    "simular_ir",
    "Cambio",
    "ResultadoOptimizacion",
    "optimizar",
    "generar_cpp",
    "FQBN_ESP32",
    "detectar_info_puertos_usb",
    "detectar_puerto_esp32_automatico",
    "listar_puertos_usb",
    "compilar_sensorlang_a_cpp",
    "compilar_con_arduino_cli",
    "subir_firmware_wifi",
    "subir_firmware_usb",
]
