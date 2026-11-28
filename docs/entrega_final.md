# SensorLang — Entrega final

## Compiladores e Intérpretes · Proyecto: DSL para sensores y ESP32

| Campo | Valor |
| --- | --- |
| Integrantes | Victor Manuel Cordoba Larez; Gabriel Jaime Gomez Restrepo |
| Fecha | 28 de noviembre de 2026 |

Informe técnico de la entrega final. Las etapas A–C se reutilizan del prototipo de la segunda entrega; D–F son nuevas y están implementadas en semantico.py, ir.py y optimizacion.py. Todas las evidencias proceden de ejecuciones reales del caso conductor.

```mermaid
flowchart LR
  A[".sl"] --> B["Lexer<br/>tokens"] --> C["Parser<br/>árbol + AST"]
  C --> D["Semántica<br/>tabla de símbolos"] --> E["IR<br/>tres direcciones"]
  E --> F["Optimización<br/>plegado y propagación"] --> G["C++ ESP32"]
```

![pipeline](mermaid/pipeline.png)

> Figura 1. Pipeline del compilador. Fuente: docs/mermaid/pipeline.mmd.

## 1. Lenguaje y alcance (A)

| Grupo | Forma general | Finalidad |
| --- | --- | --- |
| Pin y lectura | pin led = 2; · luz = leer_analogo(A0); | Declara GPIOs y adquiere datos. |
| Expresión y salida | promedio = (luz + gas)/2; · mostrar(promedio); | Calcula y publica telemetría. |
| Control y efecto | si (…) {…} sino {…} · encender/apagar · alerta · esperar | Controla actuadores y retardos. |

- Ajustes: ';' obligatorio, expresiones con precedencia, comparación explícita y posición línea/columna.
- Alcance acotado: sin funciones, ciclos ni arreglos (declarado y respetado en todas las etapas).

### Programa conductor — pruebas/conductor/sistema_alerta.sl

```text
// Caso conductor de la entrega final: monitor ambiental con umbral calculado
pin led = 5;
pin sensor_luz = A0;
pin sensor_gas = A3;

luz = leer_analogo(sensor_luz);
gas = leer_analogo(sensor_gas);
promedio = (luz + gas) / 2;
umbral = 400 + 200;

mostrar(promedio);

si (promedio >= umbral) {
    encender(led);
    alerta("Nivel ambiental elevado");

    si (gas > 800) {
        alerta("Gas detectado");
    }
} sino {
    apagar(led);
    mostrar(promedio - 10);
}

esperar(100 + 150);
```

---

## 2. Análisis léxico (B)

lexer.py compila una expresión regular con grupos nombrados, recorre el código con re.finditer y emite tokens con tipo, lexema, línea y columna. Comentarios y espacios se descartan; cualquier carácter no reconocido produce LexerError.

| Categoría | Patrón / lexema | Token |
| --- | --- | --- |
| Reservadas | pin, leer_analogo, encender, si, sino, … | PIN_DECL, LEER_ANALOGO, SI, … |
| Datos | [A-Za-z_][A-Za-z0-9_]* · \d+(.\d+)? · "…" | ID, NUMERO, CADENA |
| Operadores | == != <= >= < > · + - * / % · = | OP_COMP, OP_ARIT, ASIGNAR |
| Delimitadores | ( ) { } ; , | LPAREN, RPAREN, LLAVE_I/D, PUNTOCOMA, COMA |
| Error | cualquier otro carácter | MISMATCH → LexerError |

### Secuencia de tokens (103 en total)

```text
$ python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --tokens

#   TIPO              VALOR                   LÍN   COL  
---------------------------------------------------------
1   PIN_DECL          pin                     2     1    
2   ID                led                     2     5    
3   ASIGNAR           =                       2     9    
4   NUMERO            5                       2     11   
5   PUNTOCOMA         ;                       2     12   
6   PIN_DECL          pin                     3     1    
7   ID                sensor_luz              3     5    
8   ASIGNAR           =                       3     16   
9   ID                A0                      3     18   
10  PUNTOCOMA         ;                       3     20   
```

### Error léxico

```text
$ python3 -m sensorlang pruebas/errores/error_lexico_caracter.sl
Error léxico: Error léxico [Línea 4, Columna 16]: Carácter inesperado '$'
```

## 3. Análisis sintáctico y AST (C)

parser.py es descendente recursivo y construye en una pasada el árbol concreto (NodoArbol) y el AST simplificado, con precedencia de expresiones y un token de anticipación.

```text
programa   -> instruccion*
instruccion-> declaracion_pin | asignacion | lectura | mostrar | alerta | accion
           |  esperar | condicional
declaracion-> 'pin' ID '=' (NUMERO|ID) ';'
lectura    -> ID '=' ('leer'|'leer_analogo'|'leer_digital') '(' (ID|NUMERO) ')' ';'
si         -> 'si' '(' expresion OP_COMP expresion ')' bloque ['sino' bloque]
expresion  -> termino (('+'|'-') termino)*
termino    -> factor (('*'|'/'|'%') factor)*
factor     -> NUMERO | CADENA | ID | '(' expresion ')' | ('+'|'-') factor
```

### Árbol sintáctico concreto — docs/mermaid/arbol_sintactico.mmd

```mermaid
flowchart TD
  N0["programa"]
  N1["instruccion ×3 → declaracion_pin"]
  N0 --> N1
  N2["instruccion"]
  N1 --> N2
  N3["declaracion_pin"]
  N2 --> N3
  N4["PIN_DECL: pin"]
  N3 --> N4
  N5["ID: led"]
  N3 --> N5
  N6["ASIGNAR: ="]
  N3 --> N6
  N7["NUMERO: 5"]
  N3 --> N7
  N8["PUNTOCOMA: ;"]
  N3 --> N8
  N9["instruccion ×5 → lectura, asignacion, mostrar"]
  N0 --> N9
  N10["instruccion → condicional"]
  N0 --> N10
  N11["instruccion"]
  N10 --> N11
  N12["condicional"]
  N11 --> N12
  N13["SI: si"]
  N12 --> N13
  N14["LPAREN: ("]
  N12 --> N14
  N15["condicion"]
  N12 --> N15
  N16["RPAREN: )"]
  N12 --> N16
  N17["bloque"]
  N12 --> N17
  N18["sino"]
  N12 --> N18
  N19["instruccion → esperar"]
  N0 --> N19
```

![arbol_sintactico](mermaid/arbol_sintactico.png)

### AST simplificado — docs/mermaid/ast.mmd

```mermaid
flowchart TD
  A0["AST · programa"]
  A1["declaracion_pin: led = 5"]
  A0 --> A1
  A2["declaracion_pin: sensor_luz = A0"]
  A0 --> A2
  A3["declaracion_pin: sensor_gas = A3"]
  A0 --> A3
  A4["lectura: luz = analogo(sensor_luz)"]
  A0 --> A4
  A5["lectura: gas = analogo(sensor_gas)"]
  A0 --> A5
  A6["asignacion: promedio = (luz + gas) / 2"]
  A0 --> A6
  A7["asignacion: umbral = 400 + 200"]
  A0 --> A7
  A8["mostrar: promedio"]
  A0 --> A8
  A9["si: promedio >= umbral"]
  A0 --> A9
  A9_si["bloque si: accion, alerta, si"]
  A9 --> A9_si
  A9_sino["bloque sino: accion, mostrar"]
  A9 --> A9_sino
  A10["esperar: 100 + 150"]
  A0 --> A10
```

![ast](mermaid/ast.png)

### Error sintáctico

```text
$ python3 -m sensorlang pruebas/errores/error_sintactico_parentesis.sl
Error sintáctico: Error sintáctico [Línea 2, Columna 23]: Se esperaba ')' al finalizar la condición del 'si' (cerca de '{')
```

## 4. Análisis semántico y tabla de símbolos (D)

semantico.py valida el AST sin modificarlo y genera una tabla de símbolos de ámbito global con categoría, tipo, declaración y usos. Implementado y ejecutado, no simulado.

| # | Regla aplicada |
| --- | --- |
| R1 | Un pin o variable no se declara dos veces. |
| R2 | Todo pin usado en encender/apagar o leer_* debe existir. |
| R3 | Un pin analógico (A0–A7) no es salida digital ni lectura digital. |
| R4 | Una variable debe estar definida por asignación o lectura previa. |
| R5 | Aritmética y comparaciones exigen operandos numéricos. |
| R6 | El divisor o módulo derecho no puede ser cero literal. |

### Tabla de símbolos del caso conductor

| Nombre | Categoría | Tipo | Ámbito | Decl. | Usos |
| --- | --- | --- | --- | --- | --- |
| led | pin | digital | global | 2 | 14, 21 |
| sensor_luz | pin | analogico | global | 3 | 6 |
| sensor_gas | pin | analogico | global | 4 | 7 |
| luz | variable | numero | global | 6 (implícita) | 8 |
| gas | variable | numero | global | 7 (implícita) | 8, 17 |
| promedio | variable | numero | global | 8 (implícita) | 11, 13, 22 |
| umbral | variable | numero | global | 9 (implícita) | 13 |

Las variables se declaran implícitamente en su primera asignación o lectura: el lenguaje no tiene palabra reservada 'var'. La columna Decl. lo indica entre paréntesis.

### Validación correcta

```text
$ python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --semantica
Sketch C++ generado en: /home/victormcl/Documents/Universidad/Compiladores_2026_02/sensorlang/salida_compilador/salida_compilador.ino
```

### Error semántico

```text
$ python3 -m sensorlang pruebas/errores/error_semantico_pin_y_variable.sl --semantica
  Error semántico [Línea 5]: el pin 'bomba' no fue declarado
  Error semántico [Línea 6]: la variable 'valor' se usa antes de ser definida
Validación semántica: FALLIDA. No se continúa con las etapas posteriores.
```

> Dos errores reales: se enciende el pin 'bomba', nunca declarado, y se muestra 'valor', variable aún no definida.

---

## 5. Representación intermedia (E)

ir.py produce código de tres direcciones: cada operación tiene un destino y como máximo dos operandos. Las expresiones usan temporales t1, t2, …; los condicionales usan etiquetas L0–L3 y saltos ifFalse/goto. Las lecturas resuelven el alias declarado a su GPIO real (sensor_luz → A0).

| Forma IR | Uso |
| --- | --- |
| x = a · t = a op b · t = op a | Copias, operaciones binarias y unarias. |
| t = leer_analogo(A0) | Adquisición de sensores. |
| mostrar t · alerta t · esperar t | Efectos del programa. |
| L0: · ifFalse t goto L1 · goto L2 | Entrada, bifurcación y salto incondicional. |

### IR generada (evidencia textual abreviada)

```text
L0:
  t1 = leer_analogo(A0)
  t3 = luz + gas
  t4 = t3 / 2
  umbral = t5
  t6 = promedio >= umbral
  ifFalse t6 goto L1
  ifFalse t7 goto L3
  goto L2
L1:
L2:
```

### Flujo de control de la IR

```mermaid
flowchart LR
  I0["L0 · declaraciones, lecturas y cálculo"]
  I1["promedio = (luz + gas)/2<br/>umbral = 600<br/>mostrar(promedio)"]
  I0 --> I1
  D1{"promedio >= umbral"}
  I1 --> D1
  T1["bloque si: encender(led)<br/>alerta(Nivel ambiental elevado)"]
  F1["L1 · sino: apagar(led)<br/>mostrar(promedio - 10)"]
  D1 -- true --> T1
  D1 -- false --> F1
  D2{"gas > 800"}
  T1 --> D2
  E2["alerta(Gas detectado)"]
  L3["L3 · fin del si anidado"]
  D2 -- true --> E2
  D2 -- false --> L3
  E2 --> L3
  L2["L2 · esperar 250"]
  F1 --> L2
  L3 --> L2
```

![flujo_ir](mermaid/flujo_ir.png)

> Figura 4. Fuente: docs/mermaid/flujo_ir.mmd. L1 = inicio del sino externo; L3 = fin del si anidado.

---

## 6. Optimización y resultado (F)

optimizacion.py aplica plegado de constantes, propagación de temporales y eliminación de código muerto. Solo propaga temporales tN: cada expresión crea un temporal nuevo, por lo que ninguno se reasigna y la transformación es segura incluso con saltos.

| # | Regla | Antes | Después |
| --- | --- | --- | --- |
| 1 | Plegado de constantes |   t5 = 400 + 200 |   t5 = 600 |
| 2 | Propagación de constantes |   umbral = t5 |   umbral = 600 |
| 3 | Plegado de constantes |   t9 = 100 + 150 |   t9 = 250 |
| 4 | Propagación de constantes |   esperar t9 |   esperar 250 |
| 5 | Eliminación de código muerto |   t5 = 600 | (instrucción eliminada) |
| 6 | Eliminación de código muerto |   t9 = 250 | (instrucción eliminada) |

### Verificación de equivalencia (simulador de IR)

| Esc. | Entradas | promedio | Eventos simulados | Equiv. |
| --- | --- | --- | --- | --- |
| 1 | A0=300, A3=900 | 600.0 | 600.0 \| Nivel ambiental elevado \| Gas detectado \| 250 | SÍ |
| 2 | A0=100, A3=100 | 100.0 | 100.0 \| 90.0 \| 250 | SÍ |

### Transformaciones aplicadas (Mermaid)

```mermaid
flowchart LR
  U0["t5 = 400 + 200"] -->|Plegado| U1["t5 = 600"]
  U1 -->|Propagación| U2["umbral = 600"]
  U2 -->|Código muerto| U3["t5 eliminada"]
  E0["t9 = 100 + 150"] -->|Plegado| E1["t9 = 250"]
  E1 -->|Propagación| E2["esperar 250"]
  E2 -->|Código muerto| E3["t9 eliminada"]
```

![optimizacion](mermaid/optimizacion.png)

> Figura 5. Fuente: docs/mermaid/optimizacion.mmd. Seis cambios registrados por optimizar().

```text
$ python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --optimizar \
      --entrada A0=300 --entrada A3=900
Equivalencia: SÍ (pasos: 25 → 23)
```

### Resultado esperado en el ESP32

Con A0=300 y A3=900 el promedio es 600: se enciende el LED, se emite 'Nivel ambiental elevado' y, como gas=900 > 800, también 'Gas detectado'; se espera 250 ms. Con A0=100 y A3=100 el promedio es 100: se apaga el LED, se muestra 90 y se espera 250 ms. La IR se simuló en Python y el sketch C++ se generó realmente; no se flasheó hardware.

---

## 7. Análisis de resultados

| Etapa | Estado | Evidencia |
| --- | --- | --- |
| A · Lenguaje | Implementado | Sección 1 y caso conductor. |
| B · Léxico | Ejecutado | Sección 2: tokens y error léxico. |
| C · Sintaxis/AST | Ejecutado | Sección 3: árbol, AST y error sintáctico. |
| D · Semántica | Ejecutado | Sección 4: reglas, símbolos y error. |
| E · IR | Ejecutado | Sección 5: tres direcciones con saltos. |
| F · Optimización | Ejecutado | Sección 6: 6 cambios y equivalencia. |
| Hardware real | No realizado | Sin ESP32 conectado; se documenta el C++ generado. |
| Video | Pendiente | Guion propuesto abajo. |

- Funcionó: reutilizar el AST permitió añadir D–F sin romper el generador; las 31 pruebas anteriores siguen pasando.
- Limitaciones: sin funciones/ciclos/arreglos, ámbito global, declaraciones implícitas y optimización local.
- Total de pruebas: 44 (31 anteriores + 13 nuevas), todas correctas.

## 8. Demostración audiovisual

Enlace: pendiente de publicar. Grabación de pantalla con narración, 5–8 min, siguiendo el mismo caso conductor y señalando qué partes son funcionales y cuáles se simulan.

| Tiempo | Contenido |
| --- | --- |
| 0:00–1:00 | Lenguaje y programa conductor. |
| 1:00–2:00 | Tokens y error léxico. |
| 2:00–3:15 | Árbol, AST y error sintáctico. |
| 3:15–4:30 | Tabla de símbolos y error semántico. |
| 4:30–5:45 | IR con temporales, etiquetas y saltos. |
| 5:45–7:15 | Optimización antes/después y equivalencia. |
| 7:15–8:00 | Funcional vs. simulado y limitaciones. |

### Reproducción

```text
python3 -m sensorlang pruebas/conductor/sistema_alerta.sl --todo \
    --entrada A0=300 --entrada A3=900
python3 -m unittest discover tests
python3 docs/generar_informe_final.py
```
