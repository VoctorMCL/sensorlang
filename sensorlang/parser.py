"""
Analizador Sintáctico (Parser) para SensorLang.

Implementa un analizador descendente recursivo que:
- Valida la gramática libre de contexto del subconjunto de SensorLang.
- Construye el árbol sintáctico concreto (parse tree), evidenciando las reglas
  gramaticales aplicadas.
- Construye un AST simplificado, con los elementos esenciales del programa.

La API pública conserva la compatibilidad con versiones anteriores:
    parsear(tokens) -> List[dict]                  # solo AST
    parsear_con_arbol(tokens) -> (List[dict], NodoArbol)
"""

from typing import List, Dict, Any, Optional

from .lexer import Token


class ParserError(Exception):
    """Excepción generada ante violaciones sintácticas en el código fuente."""

    def __init__(self, mensaje: str, token: Optional[Token] = None):
        if token:
            super().__init__(
                f"Error sintáctico [Línea {token.linea}, Columna {token.columna}]: "
                f"{mensaje} (cerca de '{token.value}')"
            )
        else:
            super().__init__(f"Error sintáctico: {mensaje}")
        self.token = token


# =========================================================================
# Árbol sintáctico concreto (parse tree)
# =========================================================================
class NodoArbol:
    """Nodo del árbol sintáctico generado por el parser.

    - ``regla``: nombre de la producción gramatical o del token terminal.
    - ``hijos``: nodos descendientes.
    - ``token``: token asociado cuando el nodo es terminal.
    - ``valor``: valor textual/operador que se quiere resaltar en la impresión.
    """

    def __init__(
        self,
        regla: str,
        hijos: Optional[List["NodoArbol"]] = None,
        token: Optional[Token] = None,
        valor: Optional[str] = None,
    ):
        self.regla = regla
        self.hijos = hijos or []
        self.token = token
        self.valor = valor

    def a_dict(self) -> Dict[str, Any]:
        """Serializa el árbol a estructuras JSON-compatibles."""
        data: Dict[str, Any] = {"regla": self.regla}
        if self.valor is not None:
            data["valor"] = self.valor
        if self.token is not None:
            data["linea"] = self.token.linea
            data["columna"] = self.token.columna
        if self.hijos:
            data["hijos"] = [h.a_dict() for h in self.hijos]
        return data

    def __repr__(self) -> str:
        return f"NodoArbol({self.regla!r}, hijos={len(self.hijos)})"


def formatear_arbol(nodo: NodoArbol, prefijo: str = "", es_ultimo: bool = True, raiz: bool = True) -> str:
    """Devuelve una representación legible del árbol con conectores de caja."""
    if raiz:
        linea = nodo.regla
        nuevo_prefijo = ""
    else:
        conector = "└── " if es_ultimo else "├── "
        linea = prefijo + conector + nodo.regla
        nuevo_prefijo = prefijo + ("    " if es_ultimo else "│   ")

    if nodo.valor is not None:
        linea += f"  «{nodo.valor}»"

    lineas = [linea]
    for i, hijo in enumerate(nodo.hijos):
        lineas.append(
            formatear_arbol(hijo, nuevo_prefijo, i == len(nodo.hijos) - 1, raiz=False)
        )
    return "\n".join(lineas)


# =========================================================================
# Expresiones
# =========================================================================
class Expresion:
    """Representación intermedia de una expresión aritmética/literal.

    ``tipo`` puede ser: literal, variable, binaria, unaria o agrupada.
    """

    PRECEDENCIA = {"+": 1, "-": 1, "*": 2, "/": 2, "%": 2}

    def __init__(
        self,
        tipo: str,
        valor: Optional[str] = None,
        izq: Optional["Expresion"] = None,
        der: Optional["Expresion"] = None,
        token: Optional[Token] = None,
    ):
        self.tipo = tipo
        self.valor = valor
        self.izq = izq
        self.der = der
        self.token = token

    def texto(self, precedencia_padre: int = 0) -> str:
        """Reconstruye la expresión respetando la precedencia de operadores."""
        if self.tipo in ("literal", "variable"):
            return self.valor or ""

        if self.tipo == "agrupada":
            return f"({self.izq.texto(0)})"  # type: ignore[union-attr]

        if self.tipo == "unaria":
            return f"{self.valor}{self.izq.texto(3)}"  # type: ignore[union-attr]

        if self.tipo == "binaria":
            prec = self.PRECEDENCIA.get(self.valor or "", 1)
            izquierda = self.izq.texto(prec)  # type: ignore[union-attr]
            derecha = self.der.texto(prec + 1)  # type: ignore[union-attr]
            texto = f"{izquierda} {self.valor} {derecha}"
            return f"({texto})" if prec < precedencia_padre else texto

        return self.valor or ""

    def a_dict(self) -> Dict[str, Any]:
        """AST simplificado de la expresión."""
        if self.tipo in ("literal", "variable"):
            return {"tipo": self.tipo, "valor": self.valor}
        if self.tipo == "agrupada":
            return {"tipo": "agrupada", "expr": self.izq.a_dict()}  # type: ignore[union-attr]
        if self.tipo == "unaria":
            return {
                "tipo": "unaria",
                "op": self.valor,
                "expr": self.izq.a_dict(),  # type: ignore[union-attr]
            }
        return {
            "tipo": "binaria",
            "op": self.valor,
            "izq": self.izq.a_dict(),  # type: ignore[union-attr]
            "der": self.der.a_dict(),  # type: ignore[union-attr]
        }

    def a_arbol(self) -> NodoArbol:
        """Nodo del árbol sintáctico que evidencia la producción gramatical."""
        if self.tipo in ("literal", "variable"):
            tipo_token = self.token.type if self.token else "ID"
            return NodoArbol(
                "factor",
                [NodoArbol(tipo_token, token=self.token, valor=self.valor)],
                valor=self.valor,
            )

        if self.tipo == "agrupada":
            return NodoArbol(
                "factor",
                [
                    NodoArbol("LPAREN", valor="("),
                    self.izq.a_arbol(),  # type: ignore[union-attr]
                    NodoArbol("RPAREN", valor=")"),
                ],
                valor="agrupada",
            )

        if self.tipo == "unaria":
            return NodoArbol(
                "factor",
                [
                    NodoArbol("OP_ARIT", valor=self.valor or ""),
                    self.izq.a_arbol(),  # type: ignore[union-attr]
                ],
                valor="unaria",
            )

        regla = "expresion" if self.valor in ("+", "-") else "termino"
        return NodoArbol(
            regla,
            [
                self.izq.a_arbol(),  # type: ignore[union-attr]
                NodoArbol("OP_ARIT", valor=self.valor or ""),
                self.der.a_arbol(),  # type: ignore[union-attr]
            ],
            valor=self.valor,
        )


def _hoja(token: Token) -> NodoArbol:
    return NodoArbol(token.type, token=token, valor=token.value)


# =========================================================================
# Parser
# =========================================================================
class Parser:
    """Analizador sintáctico descendente recursivo con un token de anticipación."""

    def __init__(self, tokens: List[Token]):
        self.tokens = list(tokens)
        self.pos = 0
        self.arbol: Optional[NodoArbol] = None

    # ------------------------- utilidades de flujo -------------------------
    @property
    def token_actual(self) -> Optional[Token]:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def avanzar(self) -> Optional[Token]:
        actual = self.token_actual
        if actual is not None:
            self.pos += 1
        return actual

    def coincide(self, *tipos: str) -> bool:
        actual = self.token_actual
        return bool(actual and actual.type in tipos)

    def valor_actual(self) -> Optional[str]:
        actual = self.token_actual
        return actual.value if actual else None

    def consumir(self, tipo_esperado: str, mensaje_error: str = "") -> Token:
        actual = self.token_actual
        if actual is None:
            esperado = mensaje_error or f"Se esperaba '{tipo_esperado}'"
            raise ParserError(f"{esperado}, pero se llegó al final del archivo", None)
        if actual.type != tipo_esperado:
            msg = mensaje_error or f"Se esperaba '{tipo_esperado}' pero se encontró '{actual.value}'"
            raise ParserError(msg, actual)
        return self.avanzar()  # type: ignore[return-value]

    # ------------------------------ programa -------------------------------
    def parsear(self) -> List[Dict[str, Any]]:
        """Recorre todos los tokens y retorna la lista de nodos AST principales."""
        ast: List[Dict[str, Any]] = []
        hijos_arbol: List[NodoArbol] = []

        while self.token_actual is not None:
            instruccion, nodo = self.instruccion()
            ast.append(instruccion)
            hijos_arbol.append(nodo)

        self.arbol = NodoArbol("programa", hijos_arbol)
        return ast

    def instruccion(self):
        """Despacha la instrucción según el token de anticipación."""
        actual = self.token_actual
        if actual is None:
            raise ParserError("Se esperaba una instrucción, pero se llegó al final del archivo", None)

        if actual.type == "PIN_DECL":
            ast, nodo = self.declaracion_pin()
        elif actual.type == "ID":
            ast, nodo = self.asignacion_o_lectura()
        elif actual.type == "MOSTRAR":
            ast, nodo = self.mostrar()
        elif actual.type == "ALERTA":
            ast, nodo = self.alerta()
        elif actual.type in ("ENCENDER", "APAGAR"):
            ast, nodo = self.accion()
        elif actual.type == "ESPERAR":
            ast, nodo = self.esperar()
        elif actual.type == "SI":
            ast, nodo = self.condicional()
        else:
            raise ParserError("Instrucción no reconocida o fuera de contexto", actual)

        return ast, NodoArbol("instruccion", [nodo])

    # --------------------------- instrucciones -----------------------------
    def declaracion_pin(self):
        """Producción: 'pin' ID '=' (NUMERO | ID) ';'."""
        tok_pin = self.consumir("PIN_DECL")
        tok_nombre = self.consumir("ID", "Se esperaba el identificador de la variable del pin")
        tok_igual = self.consumir("ASIGNAR", "Se esperaba '=' en la asignación del pin")

        if not self.coincide("NUMERO", "ID"):
            raise ParserError(
                "Se esperaba un número de pin o alias válido (ej. 2, A0, A1)",
                self.token_actual,
            )
        tok_val = self.avanzar()  # type: ignore[assignment]
        tok_fin = self.consumir("PUNTOCOMA", "Se esperaba ';' al final de la declaración de pin")

        ast = {
            "tipo": "declaracion_pin",
            "var": tok_nombre.value,
            "pin": tok_val.value,
            "linea": tok_pin.linea,
        }
        nodo = NodoArbol(
            "declaracion_pin",
            [_hoja(tok_pin), _hoja(tok_nombre), _hoja(tok_igual), _hoja(tok_val), _hoja(tok_fin)],
        )
        return ast, nodo

    def asignacion_o_lectura(self):
        """Producción: ID '=' (lectura | expresion) ';'."""
        tok_nombre = self.consumir("ID")
        tok_igual = self.consumir("ASIGNAR", "Se esperaba '=' después del identificador")

        # Caso especial: lectura de sensor.
        if self.coincide("LEER", "LEER_ANALOGO", "LEER_DIGITAL"):
            tok_leer = self.avanzar()  # type: ignore[assignment]
            modo = "digital" if tok_leer.type == "LEER_DIGITAL" else "analogo"
            tok_lp = self.consumir("LPAREN", "Se esperaba '(' tras la función de lectura")

            if not self.coincide("ID", "NUMERO"):
                raise ParserError(
                    "Se esperaba el pin o variable del sensor en la función de lectura",
                    self.token_actual,
                )
            tok_sensor = self.avanzar()  # type: ignore[assignment]
            tok_rp = self.consumir("RPAREN", "Se esperaba ')' para cerrar la función de lectura")
            tok_fin = self.consumir("PUNTOCOMA", "Se esperaba ';' al final de la lectura")

            ast = {
                "tipo": "lectura",
                "var": tok_nombre.value,
                "sensor": tok_sensor.value,
                "modo": modo,
                "linea": tok_nombre.linea,
            }
            nodo = NodoArbol(
                "lectura",
                [
                    _hoja(tok_nombre),
                    _hoja(tok_igual),
                    _hoja(tok_leer),
                    _hoja(tok_lp),
                    _hoja(tok_sensor),
                    _hoja(tok_rp),
                    _hoja(tok_fin),
                ],
            )
            return ast, nodo

        # Caso general: asignación de una expresión.
        expr = self.expresion()
        tok_fin = self.consumir("PUNTOCOMA", "Se esperaba ';' al final de la asignación")

        ast = {
            "tipo": "asignacion",
            "var": tok_nombre.value,
            "valor": expr.texto(),
            "expr": expr.a_dict(),
            "linea": tok_nombre.linea,
        }
        nodo = NodoArbol(
            "asignacion",
            [_hoja(tok_nombre), _hoja(tok_igual), expr.a_arbol(), _hoja(tok_fin)],
        )
        return ast, nodo

    def mostrar(self):
        """Producción: 'mostrar' '(' expresion ')' ';'."""
        tok_mostrar = self.consumir("MOSTRAR")
        tok_lp = self.consumir("LPAREN", "Se esperaba '(' después de 'mostrar'")
        expr = self.expresion()
        tok_rp = self.consumir("RPAREN", "Se esperaba ')' tras el argumento de 'mostrar'")
        tok_fin = self.consumir("PUNTOCOMA", "Se esperaba ';' al final de 'mostrar'")

        ast = {
            "tipo": "mostrar",
            "var": expr.texto(),
            "expr": expr.a_dict(),
            "linea": tok_mostrar.linea,
        }
        nodo = NodoArbol(
            "mostrar",
            [_hoja(tok_mostrar), _hoja(tok_lp), expr.a_arbol(), _hoja(tok_rp), _hoja(tok_fin)],
        )
        return ast, nodo

    def alerta(self):
        """Producción: 'alerta' '(' expresion ')' ';'."""
        tok_alerta = self.consumir("ALERTA")
        tok_lp = self.consumir("LPAREN", "Se esperaba '(' después de 'alerta'")
        expr = self.expresion()
        tok_rp = self.consumir("RPAREN", "Se esperaba ')' tras el argumento de 'alerta'")
        tok_fin = self.consumir("PUNTOCOMA", "Se esperaba ';' al final de 'alerta'")

        ast = {
            "tipo": "alerta",
            "mensaje": expr.texto(),
            "expr": expr.a_dict(),
            "linea": tok_alerta.linea,
        }
        nodo = NodoArbol(
            "alerta",
            [_hoja(tok_alerta), _hoja(tok_lp), expr.a_arbol(), _hoja(tok_rp), _hoja(tok_fin)],
        )
        return ast, nodo

    def accion(self):
        """Producción: ('encender' | 'apagar') '(' (ID | NUMERO) ')' ';'."""
        tok_cmd = self.avanzar()  # type: ignore[assignment]
        comando = "encender" if tok_cmd.type == "ENCENDER" else "apagar"
        tok_lp = self.consumir("LPAREN", f"Se esperaba '(' después de '{comando}'")

        if not self.coincide("ID", "NUMERO"):
            raise ParserError(
                f"Se esperaba el identificador del pin en '{comando}()'",
                self.token_actual,
            )
        tok_pin = self.avanzar()  # type: ignore[assignment]
        tok_rp = self.consumir("RPAREN", "Se esperaba ')'")
        tok_fin = self.consumir("PUNTOCOMA", f"Se esperaba ';' al final de '{comando}'")

        ast = {
            "tipo": "accion",
            "comando": comando,
            "pin": tok_pin.value,
            "linea": tok_cmd.linea,
        }
        nodo = NodoArbol(
            "accion",
            [_hoja(tok_cmd), _hoja(tok_lp), _hoja(tok_pin), _hoja(tok_rp), _hoja(tok_fin)],
        )
        return ast, nodo

    def esperar(self):
        """Producción: 'esperar' '(' expresion ')' ';'."""
        tok_esp = self.consumir("ESPERAR")
        tok_lp = self.consumir("LPAREN", "Se esperaba '(' después de 'esperar'")
        expr = self.expresion()
        tok_rp = self.consumir("RPAREN", "Se esperaba ')'")
        tok_fin = self.consumir("PUNTOCOMA", "Se esperaba ';' al final de 'esperar'")

        ast = {
            "tipo": "esperar",
            "tiempo": expr.texto(),
            "expr": expr.a_dict(),
            "linea": tok_esp.linea,
        }
        nodo = NodoArbol(
            "esperar",
            [_hoja(tok_esp), _hoja(tok_lp), expr.a_arbol(), _hoja(tok_rp), _hoja(tok_fin)],
        )
        return ast, nodo

    def condicional(self):
        """Producción: 'si' '(' condicion ')' bloque ('sino' bloque)?"""
        tok_si = self.consumir("SI")
        tok_lp = self.consumir("LPAREN", "Se esperaba '(' después de 'si'")
        izq, tok_op, der = self.condicion()
        tok_rp = self.consumir("RPAREN", "Se esperaba ')' al finalizar la condición del 'si'")

        bloque_si, nodo_bloque_si = self.bloque()
        bloque_sino: List[Dict[str, Any]] = []
        nodo_sino: Optional[NodoArbol] = None
        tok_sino: Optional[Token] = None

        if self.coincide("SINO"):
            tok_sino = self.consumir("SINO")
            bloque_sino, nodo_bloque_sino = self.bloque()
            nodo_sino = NodoArbol("sino", [_hoja(tok_sino), nodo_bloque_sino])

        ast = {
            "tipo": "si",
            "var": izq.texto(),
            "op": tok_op.value,
            "limite": der.texto(),
            "condicion": f"{izq.texto()} {tok_op.value} {der.texto()}",
            "izq": izq.a_dict(),
            "der": der.a_dict(),
            "bloque_si": bloque_si,
            "bloque_sino": bloque_sino,
            "linea": tok_si.linea,
        }

        nodo_condicion = NodoArbol(
            "condicion",
            [izq.a_arbol(), _hoja(tok_op), der.a_arbol()],
        )
        hijos: List[NodoArbol] = [
            _hoja(tok_si),
            _hoja(tok_lp),
            nodo_condicion,
            _hoja(tok_rp),
            nodo_bloque_si,
        ]
        if nodo_sino is not None:
            hijos.append(nodo_sino)

        return ast, NodoArbol("condicional", hijos)

    def bloque(self):
        """Producción: '{' instruccion* '}'."""
        tok_llave_i = self.consumir("LLAVE_I", "Se esperaba '{' para iniciar el bloque")
        instrucciones: List[Dict[str, Any]] = []
        hijos: List[NodoArbol] = [_hoja(tok_llave_i)]

        while self.token_actual is not None and not self.coincide("LLAVE_D"):
            ast_inst, nodo_inst = self.instruccion()
            instrucciones.append(ast_inst)
            hijos.append(nodo_inst)

        tok_llave_d = self.consumir("LLAVE_D", "Se esperaba '}' para cerrar el bloque")
        hijos.append(_hoja(tok_llave_d))
        return instrucciones, NodoArbol("bloque", hijos)

    # ----------------------------- expresiones -----------------------------
    def expresion(self) -> Expresion:
        """Producción: termino (('+' | '-') termino)*."""
        izq = self.termino()
        while self.coincide("OP_ARIT") and self.valor_actual() in ("+", "-"):
            tok_op = self.avanzar()  # type: ignore[assignment]
            der = self.termino()
            izq = Expresion("binaria", tok_op.value, izq, der, token=tok_op)
        return izq

    def termino(self) -> Expresion:
        """Producción: factor (('*' | '/' | '%') factor)*."""
        izq = self.factor()
        while self.coincide("OP_ARIT") and self.valor_actual() in ("*", "/", "%"):
            tok_op = self.avanzar()  # type: ignore[assignment]
            der = self.factor()
            izq = Expresion("binaria", tok_op.value, izq, der, token=tok_op)
        return izq

    def factor(self) -> Expresion:
        """Producción: NUMERO | CADENA | ID | '(' expresion ')' | ('+'|'-') factor."""
        if self.coincide("NUMERO", "CADENA", "ID"):
            tok = self.avanzar()  # type: ignore[assignment]
            tipo = "variable" if tok.type == "ID" else "literal"
            return Expresion(tipo, tok.value, token=tok)

        if self.coincide("OP_ARIT") and self.valor_actual() in ("+", "-"):
            tok_op = self.avanzar()  # type: ignore[assignment]
            hijo = self.factor()
            return Expresion("unaria", tok_op.value, hijo, token=tok_op)

        if self.coincide("LPAREN"):
            self.consumir("LPAREN")
            expr = self.expresion()
            self.consumir("RPAREN", "Se esperaba ')' para cerrar la expresión agrupada")
            return Expresion("agrupada", "()", expr, token=None)

        raise ParserError(
            "Se esperaba un número, una cadena, una variable o una expresión entre paréntesis",
            self.token_actual,
        )

    def condicion(self):
        """Producción: expresion OP_COMP expresion."""
        izq = self.expresion()
        if not self.coincide("OP_COMP"):
            raise ParserError(
                "Se esperaba un operador de comparación (==, !=, <, >, <=, >=)",
                self.token_actual,
            )
        tok_op = self.avanzar()  # type: ignore[assignment]
        der = self.expresion()
        return izq, tok_op, der


# =========================================================================
# API pública
# =========================================================================
def parsear(tokens) -> List[Dict[str, Any]]:
    """Función de entrada principal que construye y evalúa el AST."""
    parser = Parser(list(tokens))
    return parser.parsear()


def parsear_con_arbol(tokens):
    """Retorna simultáneamente el AST y el árbol sintáctico concreto."""
    parser = Parser(list(tokens))
    ast = parser.parsear()
    return ast, parser.arbol


def arbol_a_dict(arbol: Optional[NodoArbol]):
    """Serializa un árbol sintáctico a un diccionario JSON-compatible."""
    return arbol.a_dict() if arbol is not None else None
