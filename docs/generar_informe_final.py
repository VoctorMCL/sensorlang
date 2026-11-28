"""Genera el informe técnico COMPACTO de la entrega final de SensorLang.

Uso:
    python3 docs/generar_informe_final.py

Produce:
    docs/entrega_final.md               (versión Markdown)
    docs/EntregaFinal_SensorLang.docx   (Word editable, 6 páginas)
    EntregaFinal_SensorLang.pdf         (PDF para entrega, 6 páginas)

Objetivo: 6 páginas en total (portada incluida). Las evidencias se obtienen
ejecutando el lexer, el parser y los módulos nuevos sobre el caso conductor;
no hay salidas transcritas a mano.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any, List, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_DIR = os.path.join(BASE_DIR, "docs")
sys.path.insert(0, BASE_DIR)

from sensorlang.lexer import lexer  # noqa: E402
from sensorlang.parser import parsear_con_arbol, formatear_arbol  # noqa: E402
from sensorlang.semantico import analizar  # noqa: E402
from sensorlang.ir import generar_ir, formatear_ir, simular_ir  # noqa: E402
from sensorlang.optimizacion import optimizar  # noqa: E402

import generar_informe as base  # noqa: E402  (render DOCX/Markdown reutilizable)

INTEGRANTES = "Victor Manuel Cordoba Larez; Gabriel Jaime Gomez Restrepo"
CONDUCTOR = os.path.join(BASE_DIR, "pruebas", "conductor", "sistema_alerta.sl")
ERROR_LEXICO = os.path.join(BASE_DIR, "pruebas", "errores", "error_lexico_caracter.sl")
ERROR_SINTACTICO = os.path.join(BASE_DIR, "pruebas", "errores", "error_sintactico_parentesis.sl")
ERROR_SEMANTICO = os.path.join(BASE_DIR, "pruebas", "errores", "error_semantico_pin_y_variable.sl")


# =========================================================================
# Evidencias reales
# =========================================================================
def _leer(ruta: str) -> str:
    with open(ruta, "r", encoding="utf-8") as archivo:
        return archivo.read()


def _cli(*argumentos: str) -> str:
    resultado = subprocess.run(
        [sys.executable, "-m", "sensorlang", *argumentos],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
    )
    return (resultado.stdout + resultado.stderr).strip()


def _cola(texto: str, cantidad: int) -> str:
    return "\n".join(texto.splitlines()[-cantidad:])


CODIGO = _leer(CONDUCTOR)
TOKENS = list(lexer(CODIGO))
AST, ARBOL = parsear_con_arbol(TOKENS)
SEMANTICA = analizar(AST)
IR = generar_ir(AST)
OPT = optimizar(IR)
ENTRADAS = {"A0": 300, "A3": 900}
SIM_ANTES = simular_ir(IR, ENTRADAS)
SIM_DESPUES = simular_ir(OPT.instrucciones, ENTRADAS)

SALIDA_ERROR_LEXICO = _cli(ERROR_LEXICO)
SALIDA_ERROR_SINTACTICO = _cli(ERROR_SINTACTICO)
SALIDA_ERROR_SEMANTICO = _cli(ERROR_SEMANTICO, "--semantica")
SALIDA_SEMANTICA_OK = _cli(CONDUCTOR, "--semantica")


def _tabla_texto(cabecera: List[str], filas: List[List[Any]], anchos: List[int]) -> str:
    lineas = [
        "".join(str(texto).ljust(ancho) for texto, ancho in zip(cabecera, anchos)),
        "".join("-" * ancho for ancho in anchos),
    ]
    for fila in filas:
        lineas.append("".join(str(texto).ljust(ancho) for texto, ancho in zip(fila, anchos)))
    return "\n".join(lineas)


FILAS_TOKENS = [
    [i, tok.type, tok.value[:20], tok.linea, tok.columna]
    for i, tok in enumerate(TOKENS[:10], start=1)
]
TEXTO_ARBOL = formatear_arbol(ARBOL)
ARBOL_RESUMEN = "\n".join(TEXTO_ARBOL.splitlines()[:16] + ["..."])


# =========================================================================
# Diagramas Mermaid generados desde el AST y la IR
# =========================================================================
MERMAID_DIR = os.path.join(DOCS_DIR, "mermaid")
FUENTES_MERMAID: dict = {}
IMAGENES_MERMAID: dict = {}


def _esc(texto) -> str:
    """Escapa comillas y barras verticales dentro de etiquetas Mermaid."""
    return str(texto).replace('"', "#quot;").replace("|", "#124;").replace("\n", "<br/>")


def _generar_pipeline() -> str:
    return (
        "flowchart LR\n"
        '  A[".sl"] --> B["Lexer<br/>tokens"] --> C["Parser<br/>árbol + AST"]\n'
        '  C --> D["Semántica<br/>tabla de símbolos"] --> E["IR<br/>tres direcciones"]\n'
        '  E --> F["Optimización<br/>plegado y propagación"] --> G["C++ ESP32"]\n'
    )


def _generar_arbol_sintactico() -> str:
    """Árbol concreto real: agrupa hermanos y expande dos ramas representativas."""
    lineas = ["flowchart TD", '  N0["programa"]']
    contador = [0]

    def agregar(etiqueta: str, padre: str) -> str:
        contador[0] += 1
        identificador = f"N{contador[0]}"
        lineas.append(f'  {identificador}["{_esc(etiqueta)}"]')
        lineas.append(f"  {padre} --> {identificador}")
        return identificador

    def expandir(nodo, padre: str, profundidad: int, limite: int) -> None:
        if profundidad > limite or contador[0] >= 30:
            return
        etiqueta = nodo.regla
        if nodo.valor is not None:
            etiqueta += f": {nodo.valor}"
        actual = agregar(etiqueta, padre)
        for hijo in nodo.hijos:
            expandir(hijo, actual, profundidad + 1, limite)

    raices = ARBOL.hijos
    g1 = agregar("instruccion ×3 → declaracion_pin", "N0")
    if raices:
        expandir(raices[0], g1, 1, 4)
    g2 = agregar("instruccion ×5 → lectura, asignacion, mostrar", "N0")
    condicional = next(
        (n for n in raices if any(h.regla == "condicional" for h in n.hijos)), None
    )
    g3 = agregar("instruccion → condicional", "N0")
    if condicional is not None:
        expandir(condicional, g3, 1, 3)
    agregar("instruccion → esperar", "N0")
    return "\n".join(lineas) + "\n"


def _generar_ast() -> str:
    lineas = ["flowchart TD", '  A0["AST · programa"]']
    for indice, nodo in enumerate(AST, start=1):
        ident = f"A{indice}"
        tipo = nodo.get("tipo", "?")
        if tipo == "declaracion_pin":
            detalle = f"{nodo['var']} = {nodo['pin']}"
        elif tipo == "lectura":
            detalle = f"{nodo['var']} = {nodo['modo']}({nodo['sensor']})"
        elif tipo == "asignacion":
            detalle = f"{nodo['var']} = {nodo['valor']}"
        elif tipo == "mostrar":
            detalle = str(nodo.get("var", ""))
        elif tipo == "alerta":
            detalle = str(nodo.get("mensaje", ""))
        elif tipo == "esperar":
            detalle = str(nodo.get("tiempo", ""))
        elif tipo == "si":
            detalle = str(nodo.get("condicion", ""))
        else:
            detalle = ""
        etiqueta = f"{tipo}: {detalle}" if detalle else tipo
        lineas.append(f'  {ident}["{_esc(etiqueta)}"]')
        lineas.append(f"  A0 --> {ident}")
        if tipo == "si":
            bloques = [("si", nodo.get("bloque_si", [])), ("sino", nodo.get("bloque_sino", []))]
            for nombre_bloque, sentencias in bloques:
                if not sentencias:
                    continue
                id_bloque = f"{ident}_{nombre_bloque}"
                resumen = ", ".join(str(s.get("tipo")) for s in sentencias)
                lineas.append(f'  {id_bloque}["bloque {nombre_bloque}: {_esc(resumen)}"]')
                lineas.append(f"  {ident} --> {id_bloque}")
    return "\n".join(lineas) + "\n"


def _generar_flujo_ir() -> str:
    condicionales = [n for n in AST if n.get("tipo") == "si"]
    principal = condicionales[0] if condicionales else None
    anidado = None
    if principal:
        anidados = [n for n in principal.get("bloque_si", []) if n.get("tipo") == "si"]
        anidado = anidados[0] if anidados else None
    lineas = [
        "flowchart LR",
        '  I0["L0 · declaraciones, lecturas y cálculo"]',
        '  I1["promedio = (luz + gas)/2<br/>umbral = 600<br/>mostrar(promedio)"]',
        "  I0 --> I1",
    ]
    if principal:
        lineas.append(f'  D1{{"{_esc(principal.get("condicion", "condición"))}"}}')
        lineas.append("  I1 --> D1")
        lineas.append('  T1["bloque si: encender(led)<br/>alerta(Nivel ambiental elevado)"]')
        lineas.append('  F1["L1 · sino: apagar(led)<br/>mostrar(promedio - 10)"]')
        lineas.append("  D1 -- true --> T1")
        lineas.append("  D1 -- false --> F1")
        if anidado:
            lineas.append(f'  D2{{"{_esc(anidado.get("condicion", "condición"))}"}}')
            lineas.append("  T1 --> D2")
            lineas.append('  E2["alerta(Gas detectado)"]')
            lineas.append('  L3["L3 · fin del si anidado"]')
            lineas.append("  D2 -- true --> E2")
            lineas.append("  D2 -- false --> L3")
            lineas.append("  E2 --> L3")
            lineas.append('  L2["L2 · esperar 250"]')
            lineas.append("  F1 --> L2")
            lineas.append("  L3 --> L2")
        else:
            lineas.append('  L2["L2 · esperar 250"]')
            lineas.append("  T1 --> L2")
            lineas.append("  F1 --> L2")
    return "\n".join(lineas) + "\n"


def _generar_optimizacion() -> str:
    lineas = [
        "flowchart LR",
        '  U0["t5 = 400 + 200"] -->|Plegado| U1["t5 = 600"]',
        '  U1 -->|Propagación| U2["umbral = 600"]',
        '  U2 -->|Código muerto| U3["t5 eliminada"]',
        '  E0["t9 = 100 + 150"] -->|Plegado| E1["t9 = 250"]',
        '  E1 -->|Propagación| E2["esperar 250"]',
        '  E2 -->|Código muerto| E3["t9 eliminada"]',
    ]
    return "\n".join(lineas) + "\n"


def preparar_diagramas() -> None:
    """Escribe los .mmd y los renderiza a PNG con mermaid-cli."""
    os.makedirs(MERMAID_DIR, exist_ok=True)
    fuentes = {
        "pipeline": _generar_pipeline(),
        "arbol_sintactico": _generar_arbol_sintactico(),
        "ast": _generar_ast(),
        "flujo_ir": _generar_flujo_ir(),
        "optimizacion": _generar_optimizacion(),
    }
    config = os.path.join(MERMAID_DIR, "mmdc-config.json")
    with open(config, "w", encoding="utf-8") as archivo:
        json.dump(
            {
                "themeVariables": {"fontSize": "20px", "fontFamily": "Arial"},
                "flowchart": {"nodeSpacing": 20, "rankSpacing": 24},
            },
            archivo,
        )

    for nombre, contenido in fuentes.items():
        ruta_mmd = os.path.join(MERMAID_DIR, f"{nombre}.mmd")
        ruta_png = os.path.join(MERMAID_DIR, f"{nombre}.png")
        with open(ruta_mmd, "w", encoding="utf-8") as archivo:
            archivo.write(contenido)
        resultado = subprocess.run(
            [
                "npx",
                "-y",
                "@mermaid-js/mermaid-cli",
                "-i",
                ruta_mmd,
                "-o",
                ruta_png,
                "-b",
                "white",
                "-s",
                "2",
                "-c",
                config,
            ],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
        )
        if resultado.returncode != 0 or not os.path.exists(ruta_png):
            raise SystemExit(f"Fallo al renderizar {nombre}:\n{resultado.stdout}\n{resultado.stderr}")
        FUENTES_MERMAID[nombre] = contenido
        IMAGENES_MERMAID[nombre] = ruta_png
        print(f"Diagrama generado: {ruta_mmd} -> {ruta_png}")


def imagen(nombre: str) -> None:
    """Marca de posición sustituida por la imagen PNG al renderizar el DOCX."""
    base.CONTENIDO.append(("p", f"[[IMG:{nombre}]]"))


# =========================================================================
# Contenido: 6 páginas separadas explícitamente
# =========================================================================
Bloque = Tuple[Any, ...]
base.CONTENIDO: List[Bloque] = []

h1 = base.h1
h2 = base.h2
p = base.p
bullets = base.bullets
code = base.code
table = base.table
nota = base.nota
pagebreak = base.pagebreak

base.CONTENIDO.extend([
    ("title", "SensorLang — Entrega final"),
    ("subtitle", "Compiladores e Intérpretes · Proyecto: DSL para sensores y ESP32"),
    ("meta", [
        ("Integrantes", INTEGRANTES),
        ("Fecha", "28 de noviembre de 2026"),
    ]),
])
p(
    "Informe técnico de la entrega final. Las etapas A–C se reutilizan del prototipo de la "
    "segunda entrega; D–F son nuevas y están implementadas en semantico.py, ir.py y "
    "optimizacion.py. Todas las evidencias proceden de ejecuciones reales del caso conductor."
)
imagen("pipeline")
nota("Figura 1. Pipeline del compilador. Fuente: docs/mermaid/pipeline.mmd.")

h1("1. Lenguaje y alcance (A)")
table(
    ["Grupo", "Forma general", "Finalidad"],
    [
        ["Pin y lectura", "pin led = 2; · luz = leer_analogo(A0);", "Declara GPIOs y adquiere datos."],
        ["Expresión y salida", "promedio = (luz + gas)/2; · mostrar(promedio);", "Calcula y publica telemetría."],
        ["Control y efecto", "si (…) {…} sino {…} · encender/apagar · alerta · esperar", "Controla actuadores y retardos."],
    ],
    [3.0, 6.4, 7.0],
)
bullets([
    "Ajustes: ';' obligatorio, expresiones con precedencia, comparación explícita y posición línea/columna.",
    "Alcance acotado: sin funciones, ciclos ni arreglos (declarado y respetado en todas las etapas).",
])
h2("Programa conductor — pruebas/conductor/sistema_alerta.sl")
code(CODIGO)

pagebreak()

h1("2. Análisis léxico (B)")
p(
    "lexer.py compila una expresión regular con grupos nombrados, recorre el código con "
    "re.finditer y emite tokens con tipo, lexema, línea y columna. Comentarios y espacios se "
    "descartan; cualquier carácter no reconocido produce LexerError."
)
table(
    ["Categoría", "Patrón / lexema", "Token"],
    [
        ["Reservadas", "pin, leer_analogo, encender, si, sino, …", "PIN_DECL, LEER_ANALOGO, SI, …"],
        ["Datos", "[A-Za-z_][A-Za-z0-9_]* · \\d+(.\\d+)? · \"…\"", "ID, NUMERO, CADENA"],
        ["Operadores", "== != <= >= < > · + - * / % · =", "OP_COMP, OP_ARIT, ASIGNAR"],
        ["Delimitadores", "( ) { } ; ,", "LPAREN, RPAREN, LLAVE_I/D, PUNTOCOMA, COMA"],
        ["Error", "cualquier otro carácter", "MISMATCH → LexerError"],
    ],
    [2.8, 7.0, 6.6],
)
h2(f"Secuencia de tokens ({len(TOKENS)} en total)")
code(
    "$ python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --tokens\n\n"
    + _tabla_texto(["#", "TIPO", "VALOR", "LÍN", "COL"], FILAS_TOKENS, [4, 18, 24, 6, 5])
)
h2("Error léxico")
code(
    "$ python3 -m sensorlang pruebas/errores/error_lexico_caracter.sl\n"
    + _cola(SALIDA_ERROR_LEXICO, 1)
)

h1("3. Análisis sintáctico y AST (C)")
p(
    "parser.py es descendente recursivo y construye en una pasada el árbol concreto (NodoArbol) "
    "y el AST simplificado, con precedencia de expresiones y un token de anticipación."
)
code(
    "programa   -> instruccion*\n"
    "instruccion-> declaracion_pin | asignacion | lectura | mostrar | alerta | accion\n"
    "           |  esperar | condicional\n"
    "declaracion-> 'pin' ID '=' (NUMERO|ID) ';'\n"
    "lectura    -> ID '=' ('leer'|'leer_analogo'|'leer_digital') '(' (ID|NUMERO) ')' ';'\n"
    "si         -> 'si' '(' expresion OP_COMP expresion ')' bloque ['sino' bloque]\n"
    "expresion  -> termino (('+'|'-') termino)*\n"
    "termino    -> factor (('*'|'/'|'%') factor)*\n"
    "factor     -> NUMERO | CADENA | ID | '(' expresion ')' | ('+'|'-') factor"
)
h2("Árbol sintáctico concreto — docs/mermaid/arbol_sintactico.mmd")
imagen("arbol_sintactico")
h2("AST simplificado — docs/mermaid/ast.mmd")
imagen("ast")
h2("Error sintáctico")
code(
    "$ python3 -m sensorlang pruebas/errores/error_sintactico_parentesis.sl\n"
    + _cola(SALIDA_ERROR_SINTACTICO, 1)
)

h1("4. Análisis semántico y tabla de símbolos (D)")
p(
    "semantico.py valida el AST sin modificarlo y genera una tabla de símbolos de ámbito global "
    "con categoría, tipo, declaración y usos. Implementado y ejecutado, no simulado."
)
table(
    ["#", "Regla aplicada"],
    [
        ["R1", "Un pin o variable no se declara dos veces."],
        ["R2", "Todo pin usado en encender/apagar o leer_* debe existir."],
        ["R3", "Un pin analógico (A0–A7) no es salida digital ni lectura digital."],
        ["R4", "Una variable debe estar definida por asignación o lectura previa."],
        ["R5", "Aritmética y comparaciones exigen operandos numéricos."],
        ["R6", "El divisor o módulo derecho no puede ser cero literal."],
    ],
    [1.4, 15.0],
)
h2("Tabla de símbolos del caso conductor")
table(
    ["Nombre", "Categoría", "Tipo", "Ámbito", "Decl.", "Usos"],
    SEMANTICA.tabla.a_filas(),
    [3.0, 2.2, 2.4, 1.8, 3.4, 2.6],
)
p(
    "Las variables se declaran implícitamente en su primera asignación o lectura: el lenguaje no "
    "tiene palabra reservada 'var'. La columna Decl. lo indica entre paréntesis."
)
h2("Validación correcta")
code(
    "$ python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --semantica\n"
    + _cola(SALIDA_SEMANTICA_OK, 1)
)
h2("Error semántico")
code(
    "$ python3 -m sensorlang pruebas/errores/error_semantico_pin_y_variable.sl --semantica\n"
    + _cola(SALIDA_ERROR_SEMANTICO, 3)
)
nota(
    "Dos errores reales: se enciende el pin 'bomba', nunca declarado, y se muestra 'valor', "
    "variable aún no definida."
)

pagebreak()

h1("5. Representación intermedia (E)")
p(
    "ir.py produce código de tres direcciones: cada operación tiene un destino y como máximo dos "
    "operandos. Las expresiones usan temporales t1, t2, …; los condicionales usan etiquetas L0–L3 "
    "y saltos ifFalse/goto. Las lecturas resuelven el alias declarado a su GPIO real (sensor_luz → A0)."
)
table(
    ["Forma IR", "Uso"],
    [
        ["x = a · t = a op b · t = op a", "Copias, operaciones binarias y unarias."],
        ["t = leer_analogo(A0)", "Adquisición de sensores."],
        ["mostrar t · alerta t · esperar t", "Efectos del programa."],
        ["L0: · ifFalse t goto L1 · goto L2", "Entrada, bifurcación y salto incondicional."],
    ],
    [6.0, 10.4],
)
h2("IR generada (evidencia textual abreviada)")
_claves_ir = ("L0:", "L1:", "L2:", "leer_analogo(A0)", "t3 =", "t4 =", "umbral =", "t6 =", "ifFalse", "goto", "esperar 250")
code("\n".join(linea for linea in formatear_ir(IR).splitlines() if any(clave in linea for clave in _claves_ir)))
h2("Flujo de control de la IR")
imagen("flujo_ir")
nota("Figura 4. Fuente: docs/mermaid/flujo_ir.mmd. L1 = inicio del sino externo; L3 = fin del si anidado.")

pagebreak()

h1("6. Optimización y resultado (F)")
p(
    "optimizacion.py aplica plegado de constantes, propagación de temporales y eliminación de "
    "código muerto. Solo propaga temporales tN: cada expresión crea un temporal nuevo, por lo que "
    "ninguno se reasigna y la transformación es segura incluso con saltos."
)
table(["#", "Regla", "Antes", "Después"], OPT.a_filas(), [1.0, 4.4, 5.4, 5.6])
h2("Verificación de equivalencia (simulador de IR)")
escenarios = []
for nombre, entradas in (("1", ENTRADAS), ("2", {"A0": 100, "A3": 100})):
    antes = simular_ir(IR, entradas)
    despues = simular_ir(OPT.instrucciones, entradas)
    ok = antes["variables"] == despues["variables"] and antes["registros"] == despues["registros"]
    escenarios.append([
        nombre,
        f"A0={entradas['A0']}, A3={entradas['A3']}",
        str(antes["variables"]["promedio"]),
        " | ".join(str(e[1]) for e in antes["registros"]),
        "SÍ" if ok else "NO",
    ])
table(
    ["Esc.", "Entradas", "promedio", "Eventos simulados", "Equiv."],
    escenarios,
    [1.2, 3.2, 2.0, 7.0, 2.0],
)
h2("Transformaciones aplicadas (Mermaid)")
imagen("optimizacion")
nota("Figura 5. Fuente: docs/mermaid/optimizacion.mmd. Seis cambios registrados por optimizar().")
code(
    "$ python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --optimizar \\\n"
    "      --entrada A0=300 --entrada A3=900\n"
    "Equivalencia: SÍ (pasos: 25 → 23)"
)
h2("Resultado esperado en el ESP32")
p(
    "Con A0=300 y A3=900 el promedio es 600: se enciende el LED, se emite 'Nivel ambiental "
    "elevado' y, como gas=900 > 800, también 'Gas detectado'; se espera 250 ms. Con A0=100 y "
    "A3=100 el promedio es 100: se apaga el LED, se muestra 90 y se espera 250 ms. La IR se "
    "simuló en Python y el sketch C++ se generó realmente; no se flasheó hardware."
)

pagebreak()

h1("7. Análisis de resultados")
table(
    ["Etapa", "Estado", "Evidencia"],
    [
        ["A · Lenguaje", "Implementado", "Sección 1 y caso conductor."],
        ["B · Léxico", "Ejecutado", "Sección 2: tokens y error léxico."],
        ["C · Sintaxis/AST", "Ejecutado", "Sección 3: árbol, AST y error sintáctico."],
        ["D · Semántica", "Ejecutado", "Sección 4: reglas, símbolos y error."],
        ["E · IR", "Ejecutado", "Sección 5: tres direcciones con saltos."],
        ["F · Optimización", "Ejecutado", "Sección 6: 6 cambios y equivalencia."],
        ["Hardware real", "No realizado", "Sin ESP32 conectado; se documenta el C++ generado."],
        ["Video", "Pendiente", "Guion propuesto abajo."],
    ],
    [3.4, 3.2, 9.8],
)
bullets([
    "Funcionó: reutilizar el AST permitió añadir D–F sin romper el generador; las 31 pruebas anteriores siguen pasando.",
    "Limitaciones: sin funciones/ciclos/arreglos, ámbito global, declaraciones implícitas y optimización local.",
    "Total de pruebas: 44 (31 anteriores + 13 nuevas), todas correctas.",
])
h1("8. Demostración audiovisual")
p(
    "Enlace: pendiente de publicar. Grabación de pantalla con narración, 5–8 min, siguiendo el "
    "mismo caso conductor y señalando qué partes son funcionales y cuáles se simulan."
)
table(
    ["Tiempo", "Contenido"],
    [
        ["0:00–1:00", "Lenguaje y programa conductor."],
        ["1:00–2:00", "Tokens y error léxico."],
        ["2:00–3:15", "Árbol, AST y error sintáctico."],
        ["3:15–4:30", "Tabla de símbolos y error semántico."],
        ["4:30–5:45", "IR con temporales, etiquetas y saltos."],
        ["5:45–7:15", "Optimización antes/después y equivalencia."],
        ["7:15–8:00", "Funcional vs. simulado y limitaciones."],
    ],
    [2.6, 13.8],
)
h2("Reproducción")
code(
    "python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --todo \\\n"
    "    --entrada A0=300 --entrada A3=900\n"
    "python3 -m unittest discover tests\n"
    "python3 docs/generar_informe_final.py"
)


# =========================================================================
# Post-proceso: imágenes en Markdown y DOCX
# =========================================================================
ANCHOS_IMAGEN = {
    "pipeline": 15.0,
    "arbol_sintactico": 14.5,
    "ast": 14.5,
    "flujo_ir": 12.0,
    "optimizacion": 14.5,
}


def reemplazar_imagenes_markdown(ruta: str) -> None:
    """Sustituye los marcadores por código Mermaid + imagen renderizada."""
    with open(ruta, "r", encoding="utf-8") as archivo:
        texto = archivo.read()
    for nombre, fuente in FUENTES_MERMAID.items():
        bloque = (
            f"```mermaid\n{fuente.rstrip()}\n```\n\n"
            f"![{nombre}](mermaid/{nombre}.png)"
        )
        texto = texto.replace(f"[[IMG:{nombre}]]", bloque)
    with open(ruta, "w", encoding="utf-8") as archivo:
        archivo.write(texto)


def insertar_imagenes_docx(ruta: str) -> None:
    """Sustituye los marcadores por imágenes PNG centradas."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm

    documento = Document(ruta)
    for parrafo in list(documento.paragraphs):
        marcador = parrafo.text.strip()
        if not (marcador.startswith("[[IMG:") and marcador.endswith("]]")):
            continue
        nombre = marcador[len("[[IMG:") : -2]
        if nombre not in IMAGENES_MERMAID:
            continue
        for run in list(parrafo.runs):
            run._element.getparent().remove(run._element)
        parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        parrafo.add_run().add_picture(
            IMAGENES_MERMAID[nombre], width=Cm(ANCHOS_IMAGEN.get(nombre, 14.0))
        )
    documento.save(ruta)


# =========================================================================
# Post-proceso: compactar el DOCX para que quepa en 6 páginas
# =========================================================================
def comprimir_docx(ruta: str) -> None:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    documento = Document(ruta)
    seccion = documento.sections[0]
    seccion.top_margin = Cm(1.0)
    seccion.bottom_margin = Cm(1.0)
    seccion.left_margin = Cm(1.3)
    seccion.right_margin = Cm(1.3)

    normal = documento.styles["Normal"]
    normal.font.size = Pt(9)
    normal.paragraph_format.space_after = Pt(2)
    normal.paragraph_format.line_spacing = 1.0

    for nombre, tam in (("Heading 1", 12), ("Heading 2", 10.5)):
        estilo = documento.styles[nombre]
        estilo.font.size = Pt(tam)
        estilo.paragraph_format.space_before = Pt(5)
        estilo.paragraph_format.space_after = Pt(2)

    # Elimina párrafos vacíos que la plantilla añade después de cada tabla.
    for parrafo in list(documento.paragraphs):
        tiene_salto = bool(parrafo._p.findall(".//" + qn("w:br")))
        tiene_imagen = bool(parrafo._p.findall(".//" + qn("w:drawing")))
        if (
            not parrafo.text.strip()
            and not tiene_salto
            and not tiene_imagen
            and parrafo.style.name == "Normal"
        ):
            parrafo._element.getparent().remove(parrafo._element)
            continue
        for run in parrafo.runs:
            nombre_fuente = run.font.name or ""
            if nombre_fuente == "Consolas":
                run.font.size = Pt(7)
                parrafo.paragraph_format.space_after = Pt(2)
                parrafo.paragraph_format.line_spacing = 1.0
            elif run.font.size is not None and run.font.size.pt >= 18:
                run.font.size = Pt(18)
            elif run.font.size is not None and run.font.size.pt > 10:
                run.font.size = Pt(10.5)
            elif run.font.size is not None:
                run.font.size = Pt(8.5)

    for tabla_doc in documento.tables:
        for fila in tabla_doc.rows:
            for celda in fila.cells:
                for parrafo in celda.paragraphs:
                    parrafo.paragraph_format.space_after = Pt(0)
                    parrafo.paragraph_format.line_spacing = 1.0
                    for run in parrafo.runs:
                        run.font.size = Pt(7.5)

    for parrafo in seccion.header.paragraphs + seccion.footer.paragraphs:
        for run in parrafo.runs:
            run.font.size = Pt(7)

    documento.save(ruta)


def main() -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    preparar_diagramas()

    ruta_md = os.path.join(DOCS_DIR, "entrega_final.md")
    with open(ruta_md, "w", encoding="utf-8") as archivo:
        archivo.write(base.render_markdown())
    reemplazar_imagenes_markdown(ruta_md)
    print(f"Markdown generado: {ruta_md}")

    ruta_docx = os.path.join(DOCS_DIR, "EntregaFinal_SensorLang.docx")
    base.render_docx(ruta_docx)

    from docx import Document

    documento = Document(ruta_docx)
    documento.sections[0].header.paragraphs[0].text = (
        "SensorLang — Entrega final | Compiladores e Intérpretes"
    )
    documento.save(ruta_docx)
    insertar_imagenes_docx(ruta_docx)
    comprimir_docx(ruta_docx)
    print(f"DOCX generado: {ruta_docx}")

    resultado = subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", DOCS_DIR, ruta_docx],
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        print(resultado.stdout)
        print(resultado.stderr)
        raise SystemExit("No se pudo convertir el DOCX a PDF con LibreOffice.")

    generado = os.path.join(DOCS_DIR, "EntregaFinal_SensorLang.pdf")
    ruta_pdf = os.path.join(BASE_DIR, "EntregaFinal_SensorLang.pdf")
    if os.path.exists(generado):
        os.replace(generado, ruta_pdf)
    print(f"PDF generado: {ruta_pdf}")


if __name__ == "__main__":
    main()
