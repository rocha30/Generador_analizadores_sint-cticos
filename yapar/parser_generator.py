"""
ParserGenerator — orchestrates the full pipeline and emits generated/parser.py.

Pipeline:
    .yalp file
        → YAParParser         (parse grammar spec)
        → FirstFollow         (compute FIRST / FOLLOW sets)
        → build_lr0_automaton (build canonical LR(0) states)
        → ParsingTable        (fill ACTION / GOTO tables)
        → _generate_code      (emit self-contained parser.py)
"""

import os

from yapar.parser_yapar import YAParParser
from yapar.firts_follow import FirstFollow
from yapar.lr0 import build_lr0_automaton, print_automaton
from yapar.parsing_table import ParsingTable


class ParserGenerator:
    def generate_from_file(self, yalp_path, output_path=None, verbose=False):
        """
        Full pipeline from .yalp spec to generated/parser.py.

        Parameters:
            yalp_path   — path to the .yalp grammar file
            output_path — destination for parser.py (default: generated/parser.py)
            verbose     — if True, print FIRST/FOLLOW, automaton, and table

        Returns:
            (grammar, states, table)
        """
        if output_path is None:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            output_path = os.path.join(root, 'generated', 'parser.py')

        # --- Step 1: Parse grammar spec ---
        grammar = YAParParser().parse_file(yalp_path)
        print(f"Grammar loaded: {len(grammar.productions)} production(s), "
              f"start symbol = '{grammar.start_symbol}'")

        # --- Step 2: FIRST / FOLLOW ---
        ff = FirstFollow(grammar)
        if verbose:
            ff.print_sets()

        # --- Step 3: LR(0) automaton ---
        start_state, states, aug_prod = build_lr0_automaton(grammar)
        print(f"LR(0) automaton: {len(states)} state(s)")
        if verbose:
            print_automaton(states, aug_prod)

        # --- Step 4: Parsing table ---
        table = ParsingTable()
        table.build(states, aug_prod, grammar)
        if verbose:
            table.print_table(grammar)

        if table.conflicts:
            print(f"Warning: {len(table.conflicts)} conflict(s) detected "
                  f"(grammar is not LR(0)):")
            for key, kept, ignored, ctype in table.conflicts:
                print(f"  {ctype} in state {key[0]} on '{key[1]}' "
                      f"- kept {kept[0]}, ignored {ignored[0]}")
        else:
            print("No conflicts - grammar is LR(0).")

        # --- Step 5: Code generation ---
        code = self._generate_code(grammar, table)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Parser generated: {output_path}")

        return grammar, states, table

    # ------------------------------------------------------------------
    # Code generation
    # ------------------------------------------------------------------

    def _generate_code(self, grammar, table):
        """
        Emit a self-contained parser.py with:
            - Token class (matches generated/lexer.py)
            - PRODUCTIONS, ACTION, GOTO tables (embedded as dicts/lists)
            - Parser class with shift-reduce algorithm
            - Module-level parse() convenience function
        """
        parts = []

        # ---- Header ----
        parts.append(_HEADER)

        # ---- Token class ----
        parts.append(_TOKEN_CLASS)

        # ---- Productions list ----
        parts.append("# Productions: (lhs, rhs_tuple)\n")
        parts.append("PRODUCTIONS = [\n")
        for prod in grammar.productions:
            parts.append(f"    ({prod.left!r}, {tuple(prod.right)!r}),\n")
        parts.append("]\n\n")

        # ---- ACTION table ----
        parts.append("# ACTION table: {(state_id, terminal): entry}\n")
        parts.append("# entry: ('shift', next_state) | ('reduce', prod_index) | ('accept',)\n")
        parts.append("ACTION = {\n")
        for (state_id, terminal), action in sorted(table.action.items()):
            if action[0] == 'shift':
                entry = f"('shift', {action[1]!r})"
            elif action[0] == 'reduce':
                prod = action[1]
                try:
                    idx = grammar.productions.index(prod)
                except ValueError:
                    idx = -1
                entry = f"('reduce', {idx!r})"
            else:  # accept
                entry = "('accept',)"
            parts.append(f"    ({state_id!r}, {terminal!r}): {entry},\n")
        parts.append("}\n\n")

        # ---- GOTO table ----
        parts.append("# GOTO table: {(state_id, non_terminal): next_state_id}\n")
        parts.append("GOTO = {\n")
        for (state_id, nt), next_state in sorted(table.goto.items()):
            parts.append(f"    ({state_id!r}, {nt!r}): {next_state!r},\n")
        parts.append("}\n\n")

        # ---- Parser class + parse() function ----
        parts.append(_PARSER_CLASS)

        return ''.join(parts)


# ------------------------------------------------------------------
# Static code fragments (written verbatim into the generated file)
# ------------------------------------------------------------------

_HEADER = '''\
"""
Auto-generated parser — do not edit manually.
Generated by ParserGenerator from a .yalp specification.
"""

'''

_TOKEN_CLASS = '''\
class Token:
    def __init__(self, type, value, line, column):
        self.type = type
        self.value = value
        self.line = line
        self.column = column

    def __repr__(self):
        return f\'Token({self.type!r}, {self.value!r}, {self.line}, {self.column})\'

    def __eq__(self, other):
        if not isinstance(other, Token):
            return False
        return (self.type == other.type and self.value == other.value
                and self.line == other.line and self.column == other.column)


'''

_PARSER_CLASS = '''\
class ParseError(Exception):
    pass


class Parser:
    """LR(0) shift-reduce parser driven by ACTION/GOTO tables."""

    def __init__(self):
        self.actions_log = []   # list of action description strings

    def parse(self, tokens):
        """
        Parse a sequence of Token objects.

        Parameters:
            tokens — list[Token] produced by the lexer (must end with
                     Token("EOF", ...) or Token("$", ...))

        Returns:
            True on successful parse.

        Raises:
            ParseError on syntax error.
        """
        self.actions_log = []

        # Normalise: replace EOF with the end-marker '$'
        toks = []
        for t in tokens:
            if t.type == "EOF":
                toks.append(Token("$", "", t.line, t.column))
            else:
                toks.append(t)
        if not toks or toks[-1].type != "$":
            toks.append(Token("$", "", 0, 0))

        stack = [0]   # state stack
        idx = 0       # lookahead index into toks

        while True:
            state = stack[-1]
            lookahead = toks[idx]
            la_type = lookahead.type
            key = (state, la_type)

            if key not in ACTION:
                msg = (
                    f"Syntax error at line {lookahead.line}, "
                    f"col {lookahead.column}: "
                    f"unexpected token {lookahead.type!r} ({lookahead.value!r})"
                )
                self.actions_log.append(f"ERROR: {msg}")
                raise ParseError(msg)

            act = ACTION[key]

            if act[0] == "shift":
                next_state = act[1]
                self.actions_log.append(
                    f"SHIFT  {lookahead.type!r}  -> state {next_state}"
                )
                stack.append(next_state)
                idx += 1

            elif act[0] == "reduce":
                prod_idx = act[1]
                lhs, rhs = PRODUCTIONS[prod_idx]
                rhs_str = " ".join(rhs) if rhs else "ε"
                self.actions_log.append(
                    f"REDUCE using production {lhs} -> {rhs_str}"
                )
                # Pop |rhs| states from stack
                for _ in rhs:
                    stack.pop()
                # Push GOTO state
                goto_key = (stack[-1], lhs)
                if goto_key not in GOTO:
                    raise ParseError(
                        f"GOTO error: no entry for state {stack[-1]} "
                        f"on non-terminal {lhs!r}"
                    )
                stack.append(GOTO[goto_key])

            elif act[0] == "accept":
                self.actions_log.append("ACCEPT")
                return True

    def print_actions(self):
        """Print the sequence of parser actions to stdout."""
        for line in self.actions_log:
            print(line)


def parse(tokens):
    """
    Convenience function: parse *tokens* and print the action trace.

    Returns True on success, raises ParseError on failure.
    """
    p = Parser()
    result = p.parse(tokens)
    p.print_actions()
    return result
'''
