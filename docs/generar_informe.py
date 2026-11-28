"""Genera el informe técnico de la segunda entrega en Markdown, DOCX y PDF.

Uso:
    python3 docs/generar_informe.py

El contenido de las evidencias se obtiene ejecutando el lexer y el parser sobre
los archivos reales del proyecto, de modo que el informe no queda desfasado.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any, List, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from sensorlang.lexer import lexer, LexerError  # noqa: E402
from sensorlang.parser import (  # noqa: E402
    parsear_con_arbol,
    formatear_arbol,
    ParserError,
)
from sensorlang.generador import generar_cpp  # noqa: E402

DOCS_DIR = os.path.join(BASE_DIR, "docs")
PRUEBAS_DIR = os.path.join(BASE_DIR, "pruebas")

INTEGRANTES = "Integrante 1, Integrante 2, Integrante 3 (completar nombres)"

CODIGO_EVIDENCIA = """pin led = 2;
si (led > 0) {
    encender(led);
} sino {
    apagar(led);
}
"""


# =========================================================================
# Recolección de evidencias reales
# =========================================================================
def _leer(ruta: str) -> str:
    with open(ruta, "r", encoding="utf-8") as archivo:
        return archivo.read()


def _tokens_evidencia():
    return list(lexer(CODIGO_EVIDENCIA))


def _filas_tokens(tokens) -> List[List[str]]:
    return [
        [str(i), tok.type, tok.value, str(tok.linea), str(tok.columna)]
        for i, tok in enumerate(tokens, start=1)
    ]


def _resumen_validos() -> List[List[str]]:
    filas = []
    directorio = os.path.join(PRUEBAS_DIR, "validos")
    for nombre in sorted(os.listdir(directorio)):
        if not nombre.endswith(".sl"):
            continue
        ruta = os.path.join(directorio, nombre)
        tokens = list(lexer(_leer(ruta)))
        ast, arbol = parsear_con_arbol(tokens)
        cpp = generar_cpp(ast)
        tipos = ", ".join(sorted({n["tipo"] for n in ast}))
        filas.append([
            nombre,
            str(len(tokens)),
            str(len(ast)),
            tipos,
            "Sí" if "void loop()" in cpp else "No",
        ])
    return filas


def _evidencias_error() -> List[List[str]]:
    filas = []
    directorio = os.path.join(PRUEBAS_DIR, "errores")
    for nombre in sorted(os.listdir(directorio)):
        if not nombre.endswith(".sl"):
            continue
        ruta = os.path.join(directorio, nombre)
        codigo = _leer(ruta)
        try:
            tokens = list(lexer(codigo))
            parsear_con_arbol(tokens)
            resultado = "No se detectó el error"
            detalle = "El caso debería fallar, pero fue aceptado."
        except (LexerError, ParserError) as exc:
            resultado = type(exc).__name__
            detalle = str(exc)
        tipo = "Léxico" if "lexico" in nombre else "Sintáctico"
        filas.append([tipo, nombre, resultado, detalle])
    return filas


TOKENS_EVIDENCIA = _tokens_evidencia()
AST_EVIDENCIA, ARBOL_EVIDENCIA = parsear_con_arbol(TOKENS_EVIDENCIA)
TEXTO_ARBOL = formatear_arbol(ARBOL_EVIDENCIA)
TEXTO_AST = json.dumps(AST_EVIDENCIA, ensure_ascii=False, indent=2)
FILAS_TOKENS = _filas_tokens(TOKENS_EVIDENCIA)
FILAS_VALIDOS = _resumen_validos()
FILAS_ERRORES = _evidencias_error()


# =========================================================================
# Contenido del documento
# =========================================================================
Bloque = Tuple[Any, ...]
CONTENIDO: List[Bloque] = []


def h1(texto: str):
    CONTENIDO.append(("h1", texto))


def h2(texto: str):
    CONTENIDO.append(("h2", texto))


def p(texto: str):
    CONTENIDO.append(("p", texto))


def bullets(items: List[str]):
    CONTENIDO.append(("bullets", items))


def code(texto: str):
    CONTENIDO.append(("code", texto.rstrip("\n")))


def table(headers: List[str], rows: List[List[str]], widths: List[float] | None = None):
    CONTENIDO.append(("table", headers, rows, widths))


def nota(texto: str):
    CONTENIDO.append(("note", texto))


def pagebreak():
    CONTENIDO.append(("pagebreak",))


CONTENIDO.append(("title", "SensorLang"))
CONTENIDO.append((
    "subtitle",
    "Segunda entrega del proyecto: análisis léxico, sintáctico, árbol sintáctico y AST",
))
CONTENIDO.append((
    "meta",
    [
        ("Asignatura", "Compiladores e Intérpretes"),
        ("Lenguaje", "SensorLang"),
        ("Integrantes", INTEGRANTES),
        ("Fecha", "30 de octubre de 2026"),
        ("Modalidad", "Trabajo en equipo — 20% de la calificación definitiva"),
    ],
))

h1("1. Propósito y alcance")
p(
    "Esta entrega implementa una primera versión funcional del mini compilador de "
    "SensorLang. El flujo implementado es: código fuente, analizador léxico, secuencia "
    "de tokens, analizador sintáctico, árbol sintáctico concreto y AST simplificado. "
    "El AST conserva los elementos esenciales del programa y es consumido por el "
    "generador de C++ para ESP32 que ya formaba parte del proyecto."
)
p(
    "El subconjunto implementado es deliberadamente acotado: declaración de pines, "
    "lecturas analógicas y digitales, asignaciones con expresiones aritméticas, "
    "telemetría, alertas, control de actuadores, retardos y condicionales con bloque "
    "sino. No se incluyen todavía análisis semántico, tabla de símbolos, funciones "
    "definidas por el usuario, ciclos ni arreglos; esos elementos quedan para la "
    "siguiente fase del proyecto."
)
p(
    "La implementación no usa Lark. Se optó por un analizador descendente recursivo "
    "propio, escrito en Python, que permite mostrar con claridad las producciones "
    "gramaticales y construir simultáneamente el árbol sintáctico y el AST. El "
    "lenguaje solo requiere la biblioteca estándar de Python."
)

pagebreak()
h1("2. Descripción del lenguaje")
p(
    "SensorLang es un lenguaje específico de dominio para adquirir datos de sensores "
    "y controlar actuadores en una placa ESP32. La sintaxis prioriza instrucciones "
    "cortas y legibles: los pines se declaran una vez, las lecturas se asignan a "
    "variables y las condiciones usan comparaciones aritméticas."
)
table(
    ["Instrucción", "Forma general", "Finalidad"],
    [
        ["Declaración de pin", "pin led = 2;", "Asocia un nombre a un GPIO o alias analógico."],
        ["Lectura de sensor", "temp = leer_analogo(A1);", "Lee un canal analógico o digital."],
        ["Asignación", "promedio = (a + b) / 2;", "Guarda el resultado de una expresión."],
        ["Telemetría", "mostrar(temp);", "Publica un valor en el dashboard."],
        ["Alerta", 'alerta("Temperatura alta");', "Registra un mensaje de advertencia."],
        ["Actuador", "encender(led); / apagar(led);", "Cambia el estado de un pin digital."],
        ["Retardo", "esperar(500);", "Pausa la ejecución en milisegundos."],
        ["Condicional", "si (temp > 650) { ... } sino { ... }", "Ejecuta bloques según una comparación."],
    ],
    widths=[3.3, 5.5, 7.8],
)
p("Ajustes realizados respecto de la primera entrega:")
bullets([
    "Se exige el punto y coma al final de cada instrucción para eliminar ambigüedades.",
    "Las expresiones ahora tienen gramática propia, precedencia y asociatividad; antes se aceptaban secuencias arbitrarias de tokens.",
    "Las condiciones deben contener un operador de comparación explícito.",
    "Se añadió el árbol sintáctico concreto, además del AST que ya existía.",
    "Los errores léxicos y sintácticos reportan línea y columna.",
    "Se incorporaron dos programas válidos y cuatro casos de error reproducibles.",
])

h1("3. Análisis léxico")
h2("3.1. Diccionario de tokens")
table(
    ["Categoría", "Token", "Patrón / lexema", "Ejemplo"],
    [
        ["Reservada", "PIN_DECL", "pin", "pin"],
        ["Reservada", "LEER", "leer", "leer"],
        ["Reservada", "LEER_ANALOGO", "leer_analogo", "leer_analogo"],
        ["Reservada", "LEER_DIGITAL", "leer_digital", "leer_digital"],
        ["Reservada", "ENCENDER", "encender", "encender"],
        ["Reservada", "APAGAR", "apagar", "apagar"],
        ["Reservada", "MOSTRAR", "mostrar", "mostrar"],
        ["Reservada", "ALERTA", "alerta", "alerta"],
        ["Reservada", "ESPERAR", "esperar", "esperar"],
        ["Reservada", "SI", "si", "si"],
        ["Reservada", "SINO", "sino", "sino"],
        ["Identificador", "ID", r"[A-Za-z_][A-Za-z0-9_]*", "sensor_temp, A1"],
        ["Numérico", "NUMERO", r"\d+(\.\d+)?", "2, 650, 3.14"],
        ["Cadena", "CADENA", '"..." o \'...\'', '"Alerta"'],
        ["Comparación", "OP_COMP", "== != <= >= < >", ">="],
        ["Asignación", "ASIGNAR", "=", "="],
        ["Aritmético", "OP_ARIT", "+ - * / %", "*"],
        ["Delimitador", "LPAREN / RPAREN", "( )", "("],
        ["Delimitador", "LLAVE_I / LLAVE_D", "{ }", "{"],
        ["Delimitador", "PUNTOCOMA", ";", ";"],
        ["Delimitador", "COMA", ",", ","],
        ["Ignorado", "COMENTARIO_LINEA", "// ... o # ...", "// comentario"],
        ["Ignorado", "COMENTARIO_BLOQUE", "/* ... */", "/* bloque */"],
        ["Ignorado", "ESPACIOS / SALTO_LINEA", r"[ \t\r]+ y \n", "—"],
        ["Error", "MISMATCH", "Cualquier otro carácter", "@, $"],
    ],
    widths=[2.4, 3.6, 5.2, 5.4],
)
h2("3.2. Patrones y funcionamiento")
p(
    "El lexer define una lista ordenada de reglas y construye una expresión regular "
    "con grupos nombrados. Recorre el código con re.finditer; cada coincidencia se "
    "convierte en un Token con tipo, valor, línea y columna. Los comentarios y los "
    "espacios se descartan sin producir tokens. Si un identificador coincide con una "
    "palabra reservada, se reclasifica con su token correspondiente. Cualquier "
    "carácter que ninguna regla reconozca produce un LexerError con la posición exacta."
)
p(
    "El orden de las reglas es importante: primero se reconocen los comentarios y las "
    "cadenas, luego los números y los operadores de dos caracteres (==, !=, <=, >=), y "
    "al final los identificadores y los delimitadores. Así se evita que, por ejemplo, "
    "'>=' se divida en '>' y '='."
)

h1("4. Gramática implementada")
p(
    "La gramática se expresa en notación BNF/EBNF. El símbolo inicial es programa. "
    "Los terminales son los tokens del lexer; los no terminales se escriben en "
    "minúscula. Las llaves { } de la notación indican repetición y los corchetes [ ] "
    "indican elementos opcionales."
)
code(
    r"""programa        -> instruccion*

instruccion     -> declaracion_pin
                |  asignacion
                |  lectura
                |  mostrar
                |  alerta
                |  accion
                |  esperar
                |  condicional

declaracion_pin -> "pin" ID "=" (NUMERO | ID) ";"

asignacion      -> ID "=" expresion ";"
lectura         -> ID "=" ("leer" | "leer_analogo" | "leer_digital")
                        "(" (ID | NUMERO) ")" ";"

mostrar         -> "mostrar" "(" expresion ")" ";"
alerta          -> "alerta" "(" expresion ")" ";"
accion          -> ("encender" | "apagar") "(" (ID | NUMERO) ")" ";"
esperar         -> "esperar" "(" expresion ")" ";"

condicional     -> "si" "(" condicion ")" bloque
                        ["sino" bloque]
bloque          -> "{" instruccion* "}"
condicion       -> expresion OP_COMP expresion

expresion       -> termino (("+" | "-") termino)*
termino         -> factor (("*" | "/" | "%") factor)*
factor          -> NUMERO
                |  CADENA
                |  ID
                |  "(" expresion ")"
                |  ("+" | "-") factor"""
)
p(
    "La distinción entre asignacion y lectura se resuelve con un token de "
    "anticipación: después de ID '=' se comprueba si el siguiente token es una función "
    "de lectura. El parser es descendente recursivo y usa un único token de "
    "anticipación; cada no terminal tiene un método asociado. Las producciones de "
    "expresión implementan la precedencia habitual: primero paréntesis y signos "
    "unarios, luego multiplicación, división y módulo, y finalmente suma y resta."
)
p(
    "La condición exige exactamente una comparación entre dos expresiones. Esto evita "
    "que se acepten condiciones incompletas como si (temperatura) o comparaciones sin "
    "operando derecho."
)

h1("5. Parser, árbol sintáctico y AST")
p(
    "El parser valida la secuencia de tokens y construye dos representaciones en una "
    "sola pasada. El árbol sintáctico concreto conserva las producciones y los tokens "
    "terminales; sirve como evidencia de que el programa cumple la gramática. El AST "
    "elimina delimitadores y agrupa la información esencial en diccionarios con campos "
    "como tipo, var, valor, condicion, bloque_si y bloque_sino."
)
p(
    "Las expresiones se representan con la clase Expresion. Cada nodo guarda su tipo "
    "(literal, variable, binaria, unaria o agrupada), el operador y sus operandos. "
    "El método texto() reconstruye la expresión respetando la precedencia y el método "
    "a_dict() produce la versión simplificada para el AST. El generador de C++ sigue "
    "consumiendo el AST, por lo que la mejora del parser no rompe la compilación "
    "existente."
)

h2("5.1. Programa de evidencia")
p("El siguiente programa se usa para mostrar las tres salidas del compilador:")
code(CODIGO_EVIDENCIA)

h2("5.2. Secuencia de tokens")
p(
    f"El lexer reconoce {len(TOKENS_EVIDENCIA)} tokens. La tabla muestra el tipo, el "
    "valor y la posición de cada uno:"
)
table(["#", "Tipo", "Valor", "Línea", "Columna"], FILAS_TOKENS, widths=[1.2, 3.4, 6.0, 2.0, 2.2])

h2("5.3. Árbol sintáctico concreto")
p(
    "Cada nodo etiquetado con un nombre de producción corresponde a una regla de la "
    "gramática; las hojas son tokens terminales. El árbol se imprime con la opción "
    "--arbol:"
)
code(TEXTO_ARBOL)

h2("5.4. AST simplificado")
p(
    "El AST resultante se obtiene con --ast. Obsérvese que las llaves y los puntos y "
    "coma ya no aparecen: solo quedan las instrucciones, la condición y los bloques "
    "anidados:"
)
code(TEXTO_AST)

pagebreak()
h1("6. Pruebas de funcionamiento y errores")
h2("6.1. Programas válidos")
p(
    "Los dos programas exigidos se encuentran en pruebas/validos. Ambos se procesan "
    "sin errores y producen tokens, árbol sintáctico, AST y código C++."
)
table(
    ["Archivo", "Tokens", "Nodos AST", "Tipos de instrucción", "C++ generado"],
    FILAS_VALIDOS,
    widths=[5.0, 1.6, 1.8, 6.1, 2.1],
)

h2("6.2. Casos de error")
p(
    "Los cuatro casos de error se encuentran en pruebas/errores. Dos son errores "
    "léxicos y dos son errores sintácticos. La tabla recoge el resultado real de "
    "ejecutar el compilador sobre cada archivo:"
)
table(
    ["Tipo", "Archivo", "Excepción", "Mensaje"],
    FILAS_ERRORES,
    widths=[2.0, 5.6, 2.2, 6.8],
)

h2("6.3. Explicación de los resultados")
bullets([
    "Error léxico 1: el símbolo @ no pertenece al alfabeto de SensorLang. El lexer lo detecta como MISMATCH y reporta línea 4, columna 1.",
    "Error léxico 2: el símbolo $ aparece después de mostrar(valor). El lexer lo rechaza en la línea 4, columna 16.",
    "Error sintáctico 1: falta el paréntesis de cierre de la condición. El parser esperaba ')' y encontró '{' en la línea 2.",
    "Error sintáctico 2: falta el punto y coma después de pin led = 2. El parser esperaba ';' y encontró la palabra reservada encender en la línea 3.",
    "Los programas válidos sí generan el AST y el árbol; los inválidos se detienen con un mensaje que indica línea y columna, sin producir código C++.",
])
p(
    "La suite automatizada incluye 13 pruebas específicas de esta entrega "
    "(tests/test_entrega2.py) y 31 pruebas en total al ejecutar "
    "python3 -m unittest discover tests. Todas pasan en el entorno de desarrollo."
)

h1("7. Organización del código")
table(
    ["Archivo", "Responsabilidad"],
    [
        ["sensorlang/lexer.py", "Tokens, patrones regulares, comentarios y errores léxicos."],
        ["sensorlang/parser.py", "Parser recursivo, árbol sintáctico (NodoArbol), expresiones y AST."],
        ["sensorlang/generador.py", "Traducción del AST a C++ para ESP32; no se modificó su contrato."],
        ["sensorlang/__main__.py", "CLI con las opciones --tokens, --arbol, --ast y --todo."],
        ["sensorlang/web_server.py", "API /api/compilar; ahora devuelve también tokens y árbol."],
        ["pruebas/validos/", "Dos programas válidos de prueba."],
        ["pruebas/errores/", "Dos errores léxicos y dos errores sintácticos."],
        ["tests/test_entrega2.py", "Pruebas de lexer, parser, árbol, AST y expresiones."],
        ["docs/entrega2.md", "Versión Markdown de este informe."],
    ],
    widths=[5.0, 11.6],
)
p("Instalación y ejecución:")
code(
    """# Requisito: Python 3.10 o superior (solo biblioteca estándar)
python3 -m sensorlang pruebas/validos/control_invernadero.sl --todo

# Compilar el sketch C++ para ESP32
python3 -m sensorlang ejemplos/alerta_temperatura.sl

# Ejecutar las pruebas de la segunda entrega
python3 -m unittest tests.test_entrega2 -v

# Ejecutar toda la suite
python3 -m unittest discover tests"""
)
p(
    "La opción --todo muestra tokens, árbol y AST. Sin opciones de inspección, el "
    "comando conserva el comportamiento anterior: genera salida_compilador/"
    "salida_compilador.ino."
)

h1("8. Dificultades encontradas y ajustes realizados")
bullets([
    "El parser inicial capturaba los tokens de una expresión como texto plano; por eso aceptaba expresiones inválidas como '5 + ;'. Se reemplazó por un parser de expresiones con precedencia y asociatividad.",
    "El lexer ignoraba los saltos de línea, así que el punto y coma opcional volvía ambiguo el final de una instrucción. Se hizo obligatorio el ';' y se actualizaron los ejemplos y las pruebas.",
    "Fue necesario distinguir una lectura de sensor de una asignación normal después de ID '='. Se resolvió con un token de anticipación sobre las palabras leer, leer_analogo y leer_digital.",
    "Construir el árbol y el AST en una sola pasada exigió separar la representación concreta (NodoArbol) de la simplificada (diccionarios). Así el generador existente siguió funcionando sin cambios.",
    "El seguimiento de línea y columna en comentarios de bloque y cadenas multilínea requirió actualizar la línea base del lexer después de cada coincidencia.",
    "Mantener compatibilidad con el servidor web y con las pruebas anteriores obligó a conservar los nombres de los campos del AST y a añadir los nuevos campos de forma opcional.",
    "Quedan pendientes para la siguiente entrega el análisis semántico, la tabla de símbolos y la representación intermedia; el subconjunto actual no incluye funciones, ciclos ni arreglos.",
])

h1("9. Conclusiones")
p(
    "El subconjunto implementado cubre el recorrido completo solicitado: el lexer "
    "produce tokens con posición, el parser valida la gramática y rechaza programas "
    "incorrectos, y se generan dos representaciones complementarias. El árbol "
    "sintáctico evidencia las reglas aplicadas y el AST conserva la jerarquía "
    "necesaria para la generación de código. La incorporación de pruebas válidas y de "
    "error permite verificar el comportamiento de forma reproducible."
)


# =========================================================================
# Render Markdown
# =========================================================================
def _escapar_md(texto: str) -> str:
    return texto.replace("|", "\\|")


def render_markdown() -> str:
    lineas: List[str] = []
    for bloque in CONTENIDO:
        tipo = bloque[0]
        if tipo == "title":
            lineas.extend([f"# {bloque[1]}", ""])
        elif tipo == "subtitle":
            lineas.extend([f"## {bloque[1]}", ""])
        elif tipo == "meta":
            lineas.append("| Campo | Valor |")
            lineas.append("| --- | --- |")
            for clave, valor in bloque[1]:
                lineas.append(f"| {clave} | {_escapar_md(valor)} |")
            lineas.append("")
        elif tipo == "h1":
            lineas.extend([f"## {bloque[1]}", ""])
        elif tipo == "h2":
            lineas.extend([f"### {bloque[1]}", ""])
        elif tipo == "p":
            lineas.extend([bloque[1], ""])
        elif tipo == "bullets":
            lineas.extend([f"- {item}" for item in bloque[1]])
            lineas.append("")
        elif tipo == "code":
            lineas.extend(["```text", bloque[1], "```", ""])
        elif tipo == "table":
            headers, rows = bloque[1], bloque[2]
            lineas.append("| " + " | ".join(headers) + " |")
            lineas.append("| " + " | ".join(["---"] * len(headers)) + " |")
            for fila in rows:
                lineas.append("| " + " | ".join(_escapar_md(str(c)) for c in fila) + " |")
            lineas.append("")
        elif tipo == "note":
            lineas.extend([f"> {bloque[1]}", ""])
        elif tipo == "pagebreak":
            lineas.extend(["---", ""])
    return "\n".join(lineas).rstrip() + "\n"


# =========================================================================
# Render DOCX
# =========================================================================
def _sombreado_celda(celda, color_hex: str):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    tcPr.append(shd)


def _sombreado_parrafo(parrafo, color_hex: str):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    pPr = parrafo._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    pPr.append(shd)


def _borde_parrafo(parrafo, color_hex: str = "D0D7E2"):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    pPr = parrafo._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    for lado in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{lado}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "4")
        el.set(qn("w:color"), color_hex)
        bdr.append(el)
    pPr.append(bdr)


def _agregar_numero_pagina(parrafo):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    run = parrafo.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def render_docx(ruta: str):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()

    # Configuración de página y estilos base.
    seccion = doc.sections[0]
    seccion.page_width = Cm(21.0)
    seccion.page_height = Cm(29.7)
    seccion.top_margin = Cm(2.0)
    seccion.bottom_margin = Cm(2.0)
    seccion.left_margin = Cm(2.2)
    seccion.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.12

    for nombre, tam, color in (("Heading 1", 16, "1F3864"), ("Heading 2", 12.5, "2E74B5")):
        estilo = doc.styles[nombre]
        estilo.font.name = "Calibri"
        estilo.font.size = Pt(tam)
        estilo.font.bold = True
        estilo.font.color.rgb = RGBColor.from_string(color)
        estilo.paragraph_format.space_before = Pt(12)
        estilo.paragraph_format.space_after = Pt(5)
        estilo.paragraph_format.keep_with_next = True

    # Encabezado y pie.
    encabezado = seccion.header.paragraphs[0]
    encabezado.text = "SensorLang — Segunda entrega | Compiladores e Intérpretes"
    encabezado.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in encabezado.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(0x70, 0x7A, 0x8A)

    pie = seccion.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_pie = pie.add_run("Página ")
    run_pie.font.size = Pt(8)
    _agregar_numero_pagina(pie)

    def agregar_codigo(texto: str):
        parrafo = doc.add_paragraph()
        parrafo.paragraph_format.space_before = Pt(2)
        parrafo.paragraph_format.space_after = Pt(6)
        parrafo.paragraph_format.line_spacing = 1.0
        _sombreado_parrafo(parrafo, "F4F6F8")
        _borde_parrafo(parrafo)
        lineas = texto.split("\n")
        for i, linea in enumerate(lineas):
            # Los espacios múltiples se convierten en no separables para que
            # LibreOffice/Word no los colapse al exportar el PDF.
            linea_visual = re.sub(r" {2,}", lambda m: "\u00a0" * len(m.group()), linea)
            linea_visual = re.sub(r"^ +", lambda m: "\u00a0" * len(m.group()), linea_visual)
            run = parrafo.add_run(linea_visual)
            run.font.name = "Consolas"
            run.font.size = Pt(8)
            run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            # Word colapsa espacios consecutivos si no se marca el texto.
            for nodo_texto in run._element.iter(qn("w:t")):
                nodo_texto.set(qn("xml:space"), "preserve")
            if i < len(lineas) - 1:
                run.add_break()

    def agregar_tabla(headers: List[str], rows: List[List[str]], widths: List[float] | None = None):
        tabla = doc.add_table(rows=1, cols=len(headers))
        tabla.style = "Table Grid"
        tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
        tabla.autofit = widths is None
        if widths:
            for i, ancho in enumerate(widths):
                tabla.columns[i].width = Cm(ancho)

            tblPr = tabla._tbl.tblPr
            layout = tblPr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"})
            tblPr.append(layout)

        encabezados = tabla.rows[0].cells
        for i, texto in enumerate(headers):
            encabezados[i].text = ""
            parrafo = encabezados[i].paragraphs[0]
            run = parrafo.add_run(texto)
            run.bold = True
            run.font.size = Pt(8.5)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            for nodo_texto in run._element.iter(qn("w:t")):
                nodo_texto.set(qn("xml:space"), "preserve")
            _sombreado_celda(encabezados[i], "1F3864")
            if widths:
                encabezados[i].width = Cm(widths[i])
        # Repetir encabezado si la tabla cruza de página.
        trPr = tabla.rows[0]._tr.get_or_add_trPr()
        tblHeader = trPr.makeelement(qn("w:tblHeader"), {})
        trPr.append(tblHeader)

        for indice, fila in enumerate(rows):
            celdas = tabla.add_row().cells
            for i, valor in enumerate(fila):
                celdas[i].text = ""
                parrafo = celdas[i].paragraphs[0]
                run = parrafo.add_run(str(valor))
                run.font.size = Pt(8)
                for nodo_texto in run._element.iter(qn("w:t")):
                    nodo_texto.set(qn("xml:space"), "preserve")
                if widths:
                    celdas[i].width = Cm(widths[i])
                if indice % 2 == 1:
                    _sombreado_celda(celdas[i], "EEF3F9")

        # Evitar que una fila se parta entre dos páginas.
        for fila in tabla.rows:
            trPr = fila._tr.get_or_add_trPr()
            cantSplit = trPr.makeelement(qn("w:cantSplit"), {})
            trPr.append(cantSplit)

        # Mantener unida la tabla cuando sea posible.
        for fila in tabla.rows[:-1]:
            for celda in fila.cells:
                for parrafo in celda.paragraphs:
                    parrafo.paragraph_format.keep_with_next = True

        doc.add_paragraph().paragraph_format.space_after = Pt(2)

    for bloque in CONTENIDO:
        tipo = bloque[0]
        if tipo == "title":
            parrafo = doc.add_paragraph()
            parrafo.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = parrafo.add_run(bloque[1])
            run.font.name = "Calibri"
            run.font.size = Pt(30)
            run.bold = True
            run.font.color.rgb = RGBColor(0x17, 0x36, 0x5D)
            parrafo.paragraph_format.space_after = Pt(2)
        elif tipo == "subtitle":
            parrafo = doc.add_paragraph()
            run = parrafo.add_run(bloque[1])
            run.font.size = Pt(13)
            run.font.color.rgb = RGBColor(0x2E, 0x74, 0xB5)
            parrafo.paragraph_format.space_after = Pt(12)
        elif tipo == "meta":
            tabla = doc.add_table(rows=0, cols=2)
            tabla.style = "Table Grid"
            tabla.autofit = False
            for clave, valor in bloque[1]:
                celdas = tabla.add_row().cells
                celdas[0].width = Cm(4.0)
                celdas[1].width = Cm(12.6)
                celdas[0].text = ""
                r1 = celdas[0].paragraphs[0].add_run(clave)
                r1.bold = True
                r1.font.size = Pt(9)
                _sombreado_celda(celdas[0], "EEF3F9")
                celdas[1].text = ""
                r2 = celdas[1].paragraphs[0].add_run(valor)
                r2.font.size = Pt(9)
            doc.add_paragraph()
        elif tipo == "h1":
            doc.add_heading(bloque[1], level=1)
        elif tipo == "h2":
            doc.add_heading(bloque[1], level=2)
        elif tipo == "p":
            doc.add_paragraph(bloque[1])
        elif tipo == "bullets":
            for item in bloque[1]:
                doc.add_paragraph(item, style="List Bullet")
        elif tipo == "code":
            agregar_codigo(bloque[1])
        elif tipo == "table":
            anchos = bloque[3] if len(bloque) > 3 else None
            agregar_tabla(bloque[1], bloque[2], anchos)
        elif tipo == "note":
            parrafo = doc.add_paragraph()
            run = parrafo.add_run(bloque[1])
            run.italic = True
        elif tipo == "pagebreak":
            doc.add_page_break()

    doc.save(ruta)


def main():
    os.makedirs(DOCS_DIR, exist_ok=True)

    ruta_md = os.path.join(DOCS_DIR, "entrega2.md")
    with open(ruta_md, "w", encoding="utf-8") as archivo:
        archivo.write(render_markdown())
    print(f"Markdown generado: {ruta_md}")

    ruta_docx = os.path.join(DOCS_DIR, "entrega2.docx")
    render_docx(ruta_docx)
    print(f"DOCX generado: {ruta_docx}")

    ruta_pdf = os.path.join(BASE_DIR, "Entrega2_SensorLang.pdf")
    import subprocess

    resultado = subprocess.run(
        [
            "libreoffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            BASE_DIR,
            ruta_docx,
        ],
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        print(resultado.stdout)
        print(resultado.stderr)
        raise SystemExit("No se pudo convertir el DOCX a PDF con LibreOffice.")

    # LibreOffice conserva el nombre base del DOCX; se renombra al nombre final.
    generado = os.path.join(BASE_DIR, "entrega2.pdf")
    if os.path.exists(generado):
        os.replace(generado, ruta_pdf)

    print(f"PDF generado: {ruta_pdf}")


if __name__ == "__main__":
    main()
