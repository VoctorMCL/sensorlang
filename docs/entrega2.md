# SensorLang

## Segunda entrega del proyecto: análisis léxico, sintáctico, árbol sintáctico y AST

| Campo | Valor |
| --- | --- |
| Asignatura | Compiladores e Intérpretes |
| Lenguaje | SensorLang |
| Integrantes | Integrante 1, Integrante 2, Integrante 3 (completar nombres) |
| Fecha | 30 de octubre de 2026 |
| Modalidad | Trabajo en equipo — 20% de la calificación definitiva |

## 1. Propósito y alcance

Esta entrega implementa una primera versión funcional del mini compilador de SensorLang. El flujo implementado es: código fuente, analizador léxico, secuencia de tokens, analizador sintáctico, árbol sintáctico concreto y AST simplificado. El AST conserva los elementos esenciales del programa y es consumido por el generador de C++ para ESP32 que ya formaba parte del proyecto.

El subconjunto implementado es deliberadamente acotado: declaración de pines, lecturas analógicas y digitales, asignaciones con expresiones aritméticas, telemetría, alertas, control de actuadores, retardos y condicionales con bloque sino. No se incluyen todavía análisis semántico, tabla de símbolos, funciones definidas por el usuario, ciclos ni arreglos; esos elementos quedan para la siguiente fase del proyecto.

La implementación no usa Lark. Se optó por un analizador descendente recursivo propio, escrito en Python, que permite mostrar con claridad las producciones gramaticales y construir simultáneamente el árbol sintáctico y el AST. El lenguaje solo requiere la biblioteca estándar de Python.

---

## 2. Descripción del lenguaje

SensorLang es un lenguaje específico de dominio para adquirir datos de sensores y controlar actuadores en una placa ESP32. La sintaxis prioriza instrucciones cortas y legibles: los pines se declaran una vez, las lecturas se asignan a variables y las condiciones usan comparaciones aritméticas.

| Instrucción | Forma general | Finalidad |
| --- | --- | --- |
| Declaración de pin | pin led = 2; | Asocia un nombre a un GPIO o alias analógico. |
| Lectura de sensor | temp = leer_analogo(A1); | Lee un canal analógico o digital. |
| Asignación | promedio = (a + b) / 2; | Guarda el resultado de una expresión. |
| Telemetría | mostrar(temp); | Publica un valor en el dashboard. |
| Alerta | alerta("Temperatura alta"); | Registra un mensaje de advertencia. |
| Actuador | encender(led); / apagar(led); | Cambia el estado de un pin digital. |
| Retardo | esperar(500); | Pausa la ejecución en milisegundos. |
| Condicional | si (temp > 650) { ... } sino { ... } | Ejecuta bloques según una comparación. |

Ajustes realizados respecto de la primera entrega:

- Se exige el punto y coma al final de cada instrucción para eliminar ambigüedades.
- Las expresiones ahora tienen gramática propia, precedencia y asociatividad; antes se aceptaban secuencias arbitrarias de tokens.
- Las condiciones deben contener un operador de comparación explícito.
- Se añadió el árbol sintáctico concreto, además del AST que ya existía.
- Los errores léxicos y sintácticos reportan línea y columna.
- Se incorporaron dos programas válidos y cuatro casos de error reproducibles.

## 3. Análisis léxico

### 3.1. Diccionario de tokens

| Categoría | Token | Patrón / lexema | Ejemplo |
| --- | --- | --- | --- |
| Reservada | PIN_DECL | pin | pin |
| Reservada | LEER | leer | leer |
| Reservada | LEER_ANALOGO | leer_analogo | leer_analogo |
| Reservada | LEER_DIGITAL | leer_digital | leer_digital |
| Reservada | ENCENDER | encender | encender |
| Reservada | APAGAR | apagar | apagar |
| Reservada | MOSTRAR | mostrar | mostrar |
| Reservada | ALERTA | alerta | alerta |
| Reservada | ESPERAR | esperar | esperar |
| Reservada | SI | si | si |
| Reservada | SINO | sino | sino |
| Identificador | ID | [A-Za-z_][A-Za-z0-9_]* | sensor_temp, A1 |
| Numérico | NUMERO | \d+(\.\d+)? | 2, 650, 3.14 |
| Cadena | CADENA | "..." o '...' | "Alerta" |
| Comparación | OP_COMP | == != <= >= < > | >= |
| Asignación | ASIGNAR | = | = |
| Aritmético | OP_ARIT | + - * / % | * |
| Delimitador | LPAREN / RPAREN | ( ) | ( |
| Delimitador | LLAVE_I / LLAVE_D | { } | { |
| Delimitador | PUNTOCOMA | ; | ; |
| Delimitador | COMA | , | , |
| Ignorado | COMENTARIO_LINEA | // ... o # ... | // comentario |
| Ignorado | COMENTARIO_BLOQUE | /* ... */ | /* bloque */ |
| Ignorado | ESPACIOS / SALTO_LINEA | [ \t\r]+ y \n | — |
| Error | MISMATCH | Cualquier otro carácter | @, $ |

### 3.2. Patrones y funcionamiento

El lexer define una lista ordenada de reglas y construye una expresión regular con grupos nombrados. Recorre el código con re.finditer; cada coincidencia se convierte en un Token con tipo, valor, línea y columna. Los comentarios y los espacios se descartan sin producir tokens. Si un identificador coincide con una palabra reservada, se reclasifica con su token correspondiente. Cualquier carácter que ninguna regla reconozca produce un LexerError con la posición exacta.

El orden de las reglas es importante: primero se reconocen los comentarios y las cadenas, luego los números y los operadores de dos caracteres (==, !=, <=, >=), y al final los identificadores y los delimitadores. Así se evita que, por ejemplo, '>=' se divida en '>' y '='.

## 4. Gramática implementada

La gramática se expresa en notación BNF/EBNF. El símbolo inicial es programa. Los terminales son los tokens del lexer; los no terminales se escriben en minúscula. Las llaves { } de la notación indican repetición y los corchetes [ ] indican elementos opcionales.

```text
programa        -> instruccion*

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
                |  ("+" | "-") factor
```

La distinción entre asignacion y lectura se resuelve con un token de anticipación: después de ID '=' se comprueba si el siguiente token es una función de lectura. El parser es descendente recursivo y usa un único token de anticipación; cada no terminal tiene un método asociado. Las producciones de expresión implementan la precedencia habitual: primero paréntesis y signos unarios, luego multiplicación, división y módulo, y finalmente suma y resta.

La condición exige exactamente una comparación entre dos expresiones. Esto evita que se acepten condiciones incompletas como si (temperatura) o comparaciones sin operando derecho.

## 5. Parser, árbol sintáctico y AST

El parser valida la secuencia de tokens y construye dos representaciones en una sola pasada. El árbol sintáctico concreto conserva las producciones y los tokens terminales; sirve como evidencia de que el programa cumple la gramática. El AST elimina delimitadores y agrupa la información esencial en diccionarios con campos como tipo, var, valor, condicion, bloque_si y bloque_sino.

Las expresiones se representan con la clase Expresion. Cada nodo guarda su tipo (literal, variable, binaria, unaria o agrupada), el operador y sus operandos. El método texto() reconstruye la expresión respetando la precedencia y el método a_dict() produce la versión simplificada para el AST. El generador de C++ sigue consumiendo el AST, por lo que la mejora del parser no rompe la compilación existente.

### 5.1. Programa de evidencia

El siguiente programa se usa para mostrar las tres salidas del compilador:

```text
pin led = 2;
si (led > 0) {
    encender(led);
} sino {
    apagar(led);
}
```

### 5.2. Secuencia de tokens

El lexer reconoce 26 tokens. La tabla muestra el tipo, el valor y la posición de cada uno:

| # | Tipo | Valor | Línea | Columna |
| --- | --- | --- | --- | --- |
| 1 | PIN_DECL | pin | 1 | 1 |
| 2 | ID | led | 1 | 5 |
| 3 | ASIGNAR | = | 1 | 9 |
| 4 | NUMERO | 2 | 1 | 11 |
| 5 | PUNTOCOMA | ; | 1 | 12 |
| 6 | SI | si | 2 | 1 |
| 7 | LPAREN | ( | 2 | 4 |
| 8 | ID | led | 2 | 5 |
| 9 | OP_COMP | > | 2 | 9 |
| 10 | NUMERO | 0 | 2 | 11 |
| 11 | RPAREN | ) | 2 | 12 |
| 12 | LLAVE_I | { | 2 | 14 |
| 13 | ENCENDER | encender | 3 | 5 |
| 14 | LPAREN | ( | 3 | 13 |
| 15 | ID | led | 3 | 14 |
| 16 | RPAREN | ) | 3 | 17 |
| 17 | PUNTOCOMA | ; | 3 | 18 |
| 18 | LLAVE_D | } | 4 | 1 |
| 19 | SINO | sino | 4 | 3 |
| 20 | LLAVE_I | { | 4 | 8 |
| 21 | APAGAR | apagar | 5 | 5 |
| 22 | LPAREN | ( | 5 | 11 |
| 23 | ID | led | 5 | 12 |
| 24 | RPAREN | ) | 5 | 15 |
| 25 | PUNTOCOMA | ; | 5 | 16 |
| 26 | LLAVE_D | } | 6 | 1 |

### 5.3. Árbol sintáctico concreto

Cada nodo etiquetado con un nombre de producción corresponde a una regla de la gramática; las hojas son tokens terminales. El árbol se imprime con la opción --arbol:

```text
programa
├── instruccion
│   └── declaracion_pin
│       ├── PIN_DECL  «pin»
│       ├── ID  «led»
│       ├── ASIGNAR  «=»
│       ├── NUMERO  «2»
│       └── PUNTOCOMA  «;»
└── instruccion
    └── condicional
        ├── SI  «si»
        ├── LPAREN  «(»
        ├── condicion
        │   ├── factor  «led»
        │   │   └── ID  «led»
        │   ├── OP_COMP  «>»
        │   └── factor  «0»
        │       └── NUMERO  «0»
        ├── RPAREN  «)»
        ├── bloque
        │   ├── LLAVE_I  «{»
        │   ├── instruccion
        │   │   └── accion
        │   │       ├── ENCENDER  «encender»
        │   │       ├── LPAREN  «(»
        │   │       ├── ID  «led»
        │   │       ├── RPAREN  «)»
        │   │       └── PUNTOCOMA  «;»
        │   └── LLAVE_D  «}»
        └── sino
            ├── SINO  «sino»
            └── bloque
                ├── LLAVE_I  «{»
                ├── instruccion
                │   └── accion
                │       ├── APAGAR  «apagar»
                │       ├── LPAREN  «(»
                │       ├── ID  «led»
                │       ├── RPAREN  «)»
                │       └── PUNTOCOMA  «;»
                └── LLAVE_D  «}»
```

### 5.4. AST simplificado

El AST resultante se obtiene con --ast. Obsérvese que las llaves y los puntos y coma ya no aparecen: solo quedan las instrucciones, la condición y los bloques anidados:

```text
[
  {
    "tipo": "declaracion_pin",
    "var": "led",
    "pin": "2",
    "linea": 1
  },
  {
    "tipo": "si",
    "var": "led",
    "op": ">",
    "limite": "0",
    "condicion": "led > 0",
    "izq": {
      "tipo": "variable",
      "valor": "led"
    },
    "der": {
      "tipo": "literal",
      "valor": "0"
    },
    "bloque_si": [
      {
        "tipo": "accion",
        "comando": "encender",
        "pin": "led",
        "linea": 3
      }
    ],
    "bloque_sino": [
      {
        "tipo": "accion",
        "comando": "apagar",
        "pin": "led",
        "linea": 5
      }
    ],
    "linea": 2
  }
]
```

---

## 6. Pruebas de funcionamiento y errores

### 6.1. Programas válidos

Los dos programas exigidos se encuentran en pruebas/validos. Ambos se procesan sin errores y producen tokens, árbol sintáctico, AST y código C++.

| Archivo | Tokens | Nodos AST | Tipos de instrucción | C++ generado |
| --- | --- | --- | --- | --- |
| control_invernadero.sl | 90 | 9 | declaracion_pin, esperar, lectura, mostrar, si | Sí |
| monitor_ambiente.sl | 95 | 9 | asignacion, declaracion_pin, esperar, lectura, mostrar, si | Sí |

### 6.2. Casos de error

Los cuatro casos de error se encuentran en pruebas/errores. Dos son errores léxicos y dos son errores sintácticos. La tabla recoge el resultado real de ejecutar el compilador sobre cada archivo:

| Tipo | Archivo | Excepción | Mensaje |
| --- | --- | --- | --- |
| Léxico | error_lexico_caracter.sl | LexerError | Error léxico [Línea 4, Columna 16]: Carácter inesperado '$' |
| Léxico | error_lexico_simbolo.sl | LexerError | Error léxico [Línea 4, Columna 1]: Carácter inesperado '@' |
| Sintáctico | error_sintactico_parentesis.sl | ParserError | Error sintáctico [Línea 2, Columna 23]: Se esperaba ')' al finalizar la condición del 'si' (cerca de '{') |
| Sintáctico | error_sintactico_punto_coma.sl | ParserError | Error sintáctico [Línea 3, Columna 1]: Se esperaba ';' al final de la declaración de pin (cerca de 'encender') |

### 6.3. Explicación de los resultados

- Error léxico 1: el símbolo @ no pertenece al alfabeto de SensorLang. El lexer lo detecta como MISMATCH y reporta línea 4, columna 1.
- Error léxico 2: el símbolo $ aparece después de mostrar(valor). El lexer lo rechaza en la línea 4, columna 16.
- Error sintáctico 1: falta el paréntesis de cierre de la condición. El parser esperaba ')' y encontró '{' en la línea 2.
- Error sintáctico 2: falta el punto y coma después de pin led = 2. El parser esperaba ';' y encontró la palabra reservada encender en la línea 3.
- Los programas válidos sí generan el AST y el árbol; los inválidos se detienen con un mensaje que indica línea y columna, sin producir código C++.

La suite automatizada incluye 13 pruebas específicas de esta entrega (tests/test_entrega2.py) y 31 pruebas en total al ejecutar python3 -m unittest discover tests. Todas pasan en el entorno de desarrollo.

## 7. Organización del código

| Archivo | Responsabilidad |
| --- | --- |
| sensorlang/lexer.py | Tokens, patrones regulares, comentarios y errores léxicos. |
| sensorlang/parser.py | Parser recursivo, árbol sintáctico (NodoArbol), expresiones y AST. |
| sensorlang/generador.py | Traducción del AST a C++ para ESP32; no se modificó su contrato. |
| sensorlang/__main__.py | CLI con las opciones --tokens, --arbol, --ast y --todo. |
| sensorlang/web_server.py | API /api/compilar; ahora devuelve también tokens y árbol. |
| pruebas/validos/ | Dos programas válidos de prueba. |
| pruebas/errores/ | Dos errores léxicos y dos errores sintácticos. |
| tests/test_entrega2.py | Pruebas de lexer, parser, árbol, AST y expresiones. |
| docs/entrega2.md | Versión Markdown de este informe. |

Instalación y ejecución:

```text
# Requisito: Python 3.10 o superior (solo biblioteca estándar)
python3 -m sensorlang pruebas/validos/control_invernadero.sl --todo

# Compilar el sketch C++ para ESP32
python3 -m sensorlang ejemplos/alerta_temperatura.sl

# Ejecutar las pruebas de la segunda entrega
python3 -m unittest tests.test_entrega2 -v

# Ejecutar toda la suite
python3 -m unittest discover tests
```

La opción --todo muestra tokens, árbol y AST. Sin opciones de inspección, el comando conserva el comportamiento anterior: genera salida_compilador/salida_compilador.ino.

## 8. Dificultades encontradas y ajustes realizados

- El parser inicial capturaba los tokens de una expresión como texto plano; por eso aceptaba expresiones inválidas como '5 + ;'. Se reemplazó por un parser de expresiones con precedencia y asociatividad.
- El lexer ignoraba los saltos de línea, así que el punto y coma opcional volvía ambiguo el final de una instrucción. Se hizo obligatorio el ';' y se actualizaron los ejemplos y las pruebas.
- Fue necesario distinguir una lectura de sensor de una asignación normal después de ID '='. Se resolvió con un token de anticipación sobre las palabras leer, leer_analogo y leer_digital.
- Construir el árbol y el AST en una sola pasada exigió separar la representación concreta (NodoArbol) de la simplificada (diccionarios). Así el generador existente siguió funcionando sin cambios.
- El seguimiento de línea y columna en comentarios de bloque y cadenas multilínea requirió actualizar la línea base del lexer después de cada coincidencia.
- Mantener compatibilidad con el servidor web y con las pruebas anteriores obligó a conservar los nombres de los campos del AST y a añadir los nuevos campos de forma opcional.
- Quedan pendientes para la siguiente entrega el análisis semántico, la tabla de símbolos y la representación intermedia; el subconjunto actual no incluye funciones, ciclos ni arreglos.

## 9. Conclusiones

El subconjunto implementado cubre el recorrido completo solicitado: el lexer produce tokens con posición, el parser valida la gramática y rechaza programas incorrectos, y se generan dos representaciones complementarias. El árbol sintáctico evidencia las reglas aplicadas y el AST conserva la jerarquía necesaria para la generación de código. La incorporación de pruebas válidas y de error permite verificar el comportamiento de forma reproducible.
