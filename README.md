# Generador de Analizadores Sintácticos LR(0)

Herramienta de construcción de analizadores léxicos y sintácticos a partir de especificaciones formales (`.yal` / `.yalp`), con visualización gráfica del AFD y del autómata LR(0).

---

## Tabla de contenidos

1. [Descripción general](#descripción-general)
2. [Arquitectura del sistema](#arquitectura-del-sistema)
3. [Requisitos](#requisitos)
4. [Instalación](#instalación)
5. [Uso — Interfaz gráfica](#uso--interfaz-gráfica)
6. [Uso — Línea de comandos](#uso--línea-de-comandos)
7. [Formato de archivos de entrada](#formato-de-archivos-de-entrada)
8. [Casos de prueba](#casos-de-prueba)
9. [Detección de errores](#detección-de-errores)
10. [Estructura del proyecto](#estructura-del-proyecto)
11. [Pipeline interno](#pipeline-interno)

---

## Descripción general

El sistema toma como entrada:

- Un archivo **`.yal`** con la especificación léxica (expresiones regulares → tokens).
- Un archivo **`.yalp`** con la gramática libre de contexto en notación BNF.
- Un archivo **`.txt`** con el código fuente a analizar.

Y produce:

- **Analizador léxico** generado (`generated/lexer.py`) basado en un AFD minimizado.
- **Analizador sintáctico** generado (`generated/parser.py`) basado en tablas LR(0) ACTION/GOTO.
- **Visualización** del AFD y del autómata LR(0) en una interfaz gráfica Tkinter.
- **Trazas de análisis** (SHIFT / REDUCE / ACCEPT) con reporte de errores en línea y columna exactas.

No se utilizan librerías externas de expresiones regulares ni generadores de parsers — todo se construye desde cero.

---

## Arquitectura del sistema

```
Archivo .yal                          Archivo .yalp
    │                                      │
    ▼                                      ▼
YALexParser                          YAParParser
    │                                      │
    ▼                                      ▼
Thompson NFA                         Gramática + FIRST/FOLLOW
    │                                      │
    ▼                                      ▼
Subset Construction (NFA → DFA)      Autómata LR(0)
    │                                      │
    ▼                                      ▼
Minimización Hopcroft                Tabla ACTION / GOTO
    │                                      │
    ▼                                      ▼
generated/lexer.py              generated/parser.py
         │                               │
         └──────────────┬────────────────┘
                        ▼
                  Archivo .txt
                        │
                        ▼
               Tokens + Traza de parsing
                        │
                        ▼
                 Interfaz Gráfica (Tkinter)
                 Visualización AFD + LR(0)
```

---

## Requisitos

- **Python 3.8+** (probado en Python 3.10.11)
- **Tkinter** (incluido en la distribución estándar de Python)
- Sin dependencias externas — solo stdlib

---

## Instalación

```bash
git clone <url-del-repositorio>
cd Generador_analizadores_sint-cticos
```

No se requiere instalar paquetes adicionales.

---

## Uso — Interfaz gráfica

### Iniciar la GUI

```bash
python main.py --gui
```

O simplemente sin argumentos:

```bash
python main.py
```

### Flujo de uso en la GUI

1. Hacer clic en **Cargar Lexer (.yal)** y seleccionar el archivo de especificación léxica.
2. Hacer clic en **Cargar Gramática (.yalp)** y seleccionar la gramática.
3. *(Opcional)* Hacer clic en **Cargar Entrada (.txt)** para analizar un programa.
4. Presionar **▶ EJECUTAR**.

### Pestañas de salida

| Pestaña | Contenido |
|---------|-----------|
| **Tokens** | Tabla con TYPE, VALOR, LÍNEA y COLUMNA de cada token reconocido |
| **Acciones Parser** | Traza completa de acciones SHIFT / REDUCE / ACCEPT |
| **Errores** | Errores léxicos y sintácticos con posición exacta |
| **AFD** | Visualización del autómata finito determinista minimizado |
| **LR(0)** | Estados y transiciones del autómata LR(0) canónico |
| **Tablas** | Tabla ACTION/GOTO completa con indicación de conflictos |
| **DOT Export** | Código Graphviz DOT para renderizar los autómatas externamente |
| **Log** | Salida interna del generador (número de estados, conflictos, etc.) |

Los canvas de AFD y LR(0) soportan **scroll** con la rueda del ratón y las barras de desplazamiento.

---

## Uso — Línea de comandos

```bash
# Generar solo el lexer
python main.py archivo.yal

# Generar solo el parser
python main.py archivo.yalp

# Generar ambos
python main.py archivo.yal archivo.yalp

# Generar ambos y ejecutar prueba interactiva
python main.py archivo.yal archivo.yalp --test

# Generar parser con traza detallada (FIRST/FOLLOW + tabla)
python main.py archivo.yalp --verbose
```

---

## Formato de archivos de entrada

### Archivo `.yal` — Especificación léxica

```
(* Comentarios entre paréntesis con asterisco *)

(* Definiciones reutilizables *)
let digit  = ['0'-'9']
let letter = ['a'-'z' 'A'-'Z' '_']
let alnum  = letter | digit
let ws     = [' ' '\t' '\n' '\r']

(* Reglas de tokens — en orden de prioridad *)
rule tokens =
    digit+         { return ("NUM", lexeme) }
  | letter alnum*  { return ("ID",  lexeme) }
  | '+'            { return ("PLUS", lexeme) }
  | ws+            { (* omitir espacios *) }
```

**Operadores de expresiones regulares soportados:**

| Operador | Significado |
|----------|-------------|
| `x y` | Concatenación |
| `x \| y` | Alternativa (unión) |
| `x*` | Cero o más repeticiones |
| `x+` | Una o más repeticiones |
| `x?` | Cero o una (opcional) |
| `[a-z]` | Clase de caracteres con rangos |
| `'c'` | Carácter literal |
| `"str"` | Cadena literal |
| `(...)` | Agrupación |

### Archivo `.yalp` — Gramática

```
(* Declarar los tokens que produce el lexer *)
%token NUM ID PLUS MINUS SEMI

(* Tokens ignorados (ej. whitespace ya filtrado) *)
IGNORE ws

%%

(* Producciones en BNF — primer símbolo = símbolo inicial *)
Program  -> StmtList

StmtList -> StmtList Stmt
StmtList -> Stmt

Stmt     -> Expr SEMI

Expr     -> Expr PLUS NUM
Expr     -> NUM
```

---

## Casos de prueba

Los casos de prueba se encuentran en la carpeta `tests/`:

### Casos correctos

| Carpeta | Descripción | Tokens | Estados LR(0) |
|---------|-------------|--------|---------------|
| `tests/simple/` | Lista de enteros | `NUM` | 5 |
| `tests/medium/` | Asignaciones con suma | `NUM ID EQ PLUS SEMI` | 16 |
| `tests/complex/` | Aritmética completa con paréntesis y precedencia | 10 tokens | 26 |

**Ejemplo complejo (`tests/complex/input.txt`):**
```
x = 5 + 3 * 2;
y = (10 - 4) / 2;
z = x * y + 1;
result = (x + y) * (z - 1);
```

### Casos de error

En `tests/errors/` cada subcarpeta incluye `grammar.yal`, `grammar.yalp` e `input.txt`.
Se carga el mismo `.yal`/`.yalp` y se cambia solo el `input.txt`:

| Carpeta | Tipo de error | Entrada problemática | Mensaje |
|---------|--------------|----------------------|---------|
| `lex_caracter_invalido/` | Léxico | `y = 10 @ 2;` | `Unexpected character '@' at line 2, col 8` |
| `lex_simbolo_desconocido/` | Léxico | `impuesto = neto # 12;` | `Unexpected character '#' at line 4, col 17` |
| `syn_falta_semicolon/` | Sintáctico | `c = a + b` *(sin `;`)* | `unexpected token 'ID' at line 4, col 1` |
| `syn_expresion_vacia/` | Sintáctico | `y = ;` | `unexpected token 'SEMI' at line 2, col 5` |
| `syn_operando_faltante/` | Sintáctico | `b = 10 * ;` | `unexpected token 'SEMI' at line 2, col 10` |
| `syn_parentesis_sin_cerrar/` | Sintáctico | `x = (5 + 3;` | `unexpected token 'SEMI' at line 1, col 11` |

---

## Estructura del proyecto

```
Generador_analizadores_sint-cticos/
│
├── main.py                    # Punto de entrada (CLI + GUI)
│
├── yalex/                     # Integrante 1 — Generador de Lexer
│   ├── parser_yalex.py        # Parser de archivos .yal
│   ├── regex2afn.py           # Construcción de Thompson (regex → AFN)
│   ├── afn2afd.py             # Construcción de subconjuntos (AFN → AFD)
│   ├── minimizer.py           # Minimización de Hopcroft
│   └── lexer_generator.py     # Pipeline completo → generated/lexer.py
│
├── yapar/                     # Integrante 2 — Generador de Parser
│   ├── parser_yapar.py        # Parser de archivos .yalp
│   ├── grammar.py             # Estructuras Grammar y Production
│   ├── firts_follow.py        # Cálculo de conjuntos FIRST y FOLLOW
│   ├── lr0.py                 # Autómata LR(0) canónico
│   ├── parsing_table.py       # Tabla ACTION/GOTO
│   └── parser_generator.py    # Pipeline completo → generated/parser.py
│
├── visualizer/                # Integrante 3 — Visualización
│   ├── afd_graph.py           # DOT export + dibujo en canvas (AFD)
│   └── lr0_graph.py           # DOT export + dibujo en canvas (LR(0))
│
├── ui/                        # Integrante 3 — Interfaz gráfica
│   └── interface.py           # Aplicación Tkinter completa
│
├── generated/                 # Salida del generador (no editar manualmente)
│   ├── lexer.py               # Lexer generado (AFD embebido)
│   └── parser.py              # Parser generado (tablas ACTION/GOTO embebidas)
│
└── tests/
    ├── simple/                # Caso simple: lista de enteros
    ├── medium/                # Caso medio: asignaciones con suma
    ├── complex/               # Caso complejo: aritmética completa
    └── errors/                # Casos que demuestran detección de errores
        ├── lex_caracter_invalido/
        ├── lex_simbolo_desconocido/
        ├── syn_falta_semicolon/
        ├── syn_expresion_vacia/
        ├── syn_operando_faltante/
        └── syn_parentesis_sin_cerrar/
```

---

## Pipeline interno

### Generación del Lexer

1. **`YALexParser`** — lee el `.yal`, extrae definiciones `let` y reglas con acciones.
2. **Thompson** (`regex2afn.py`) — convierte cada expresión regular en un AFN usando la construcción de Thompson. No usa `re` ni ninguna librería de regex.
3. **Subset Construction** (`afn2afd.py`) — convierte el AFN combinado en un AFD determinista.
4. **Hopcroft** (`minimizer.py`) — minimiza el AFD agrupando estados equivalentes por particiones.
5. **Codegen** — serializa las tablas de transición y estados finales en `generated/lexer.py`. El lexer usa el algoritmo de **maximal munch** (coincidencia más larga posible).

### Generación del Parser

1. **`YAParParser`** — lee el `.yalp`, extrae tokens declarados (`%token`) y producciones BNF.
2. **FIRST / FOLLOW** (`firts_follow.py`) — calcula los conjuntos FIRST y FOLLOW por punto fijo iterativo.
3. **LR(0)** (`lr0.py`) — construye la colección canónica de estados LR(0) usando `closure` y `goto`. La producción aumentada es `S' → S`.
4. **Tabla** (`parsing_table.py`) — llena ACTION (shift / reduce / accept) y GOTO. Los conflictos shift/reduce se resuelven prefiriendo el shift (resolución estándar).
5. **Codegen** — serializa las tablas en `generated/parser.py`. El parser implementa el algoritmo shift-reduce estándar con registro de acciones.

### Restricciones de diseño

- **Sin dependencias externas** — solo la biblioteca estándar de Python (`os`, `sys`, `importlib`, `tkinter`).
- **Sin librerías de autómatas** — todo el dibujo de grafos se realiza manualmente con primitivas de `tkinter.Canvas`.
- **Sin librerías de regex** — la construcción de Thompson y el AFD se implementan desde cero.
- **Token compartido** — la clase `Token(type, value, line, column)` es idéntica en el lexer y el parser generados.
