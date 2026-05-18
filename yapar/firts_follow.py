"""
Computation of FIRST and FOLLOW sets for a context-free grammar.

FIRST(X):
    - If X is a terminal: {X}
    - If X -> ε: {ε}
    - If X -> Y1 Y2 ... Yn: include FIRST(Y1) - {ε}; if ε in FIRST(Y1),
      also include FIRST(Y2) - {ε}; etc.  If ε in FIRST(Yi) for all i,
      include ε.

FOLLOW(A):
    - For the start symbol: include '$'
    - If B -> α A β: include FIRST(β) - {ε} in FOLLOW(A)
    - If B -> α A β and ε in FIRST(β): include FOLLOW(B) in FOLLOW(A)
    - If B -> α A: include FOLLOW(B) in FOLLOW(A)
"""

EPSILON = 'ε'


class FirstFollow:
    def __init__(self, grammar):
        self.grammar = grammar
        self.first = {}   # {symbol: set[str]}
        self.follow = {}  # {non_terminal: set[str]}
        self._compute_first()
        self._compute_follow()

    # ------------------------------------------------------------------
    # FIRST
    # ------------------------------------------------------------------

    def _compute_first(self):
        g = self.grammar

        # Terminals: FIRST(t) = {t}
        for t in g.terminals:
            self.first[t] = {t}

        # Initialize non-terminals to empty sets
        for nt in g.non_terminals:
            self.first[nt] = set()

        changed = True
        while changed:
            changed = False
            for prod in g.productions:
                lhs = prod.left
                before = len(self.first[lhs])
                self.first[lhs] |= self._first_of_sequence(prod.right)
                if len(self.first[lhs]) > before:
                    changed = True

    def _first_of_sequence(self, symbols):
        """Return FIRST of a sequence of symbols (list of str)."""
        if not symbols:
            return {EPSILON}

        result = set()
        for sym in symbols:
            sym_first = self.first.get(sym, {sym})
            result |= (sym_first - {EPSILON})
            if EPSILON not in sym_first:
                break
        else:
            # All symbols can derive ε
            result.add(EPSILON)
        return result

    def first_of_sequence(self, symbols):
        """Public: FIRST of a list of symbols."""
        return self._first_of_sequence(symbols)

    # ------------------------------------------------------------------
    # FOLLOW
    # ------------------------------------------------------------------

    def _compute_follow(self):
        g = self.grammar

        for nt in g.non_terminals:
            self.follow[nt] = set()

        # End-of-input marker for the start symbol
        self.follow[g.start_symbol].add('$')

        changed = True
        while changed:
            changed = False
            for prod in g.productions:
                lhs = prod.left
                rhs = prod.right
                for i, sym in enumerate(rhs):
                    if sym not in g.non_terminals:
                        continue
                    before = len(self.follow[sym])
                    rest = rhs[i + 1:]
                    rest_first = self._first_of_sequence(rest)
                    # Add FIRST(rest) - {ε} to FOLLOW(sym)
                    self.follow[sym] |= (rest_first - {EPSILON})
                    # If ε in FIRST(rest), add FOLLOW(lhs) to FOLLOW(sym)
                    if EPSILON in rest_first:
                        self.follow[sym] |= self.follow[lhs]
                    if len(self.follow[sym]) > before:
                        changed = True

    # ------------------------------------------------------------------
    # Display helpers
    # ------------------------------------------------------------------

    def print_sets(self):
        g = self.grammar
        print("=== FIRST sets ===")
        for nt in sorted(g.non_terminals):
            f = ', '.join(sorted(self.first.get(nt, set())))
            print(f"  FIRST({nt}) = {{ {f} }}")

        print("\n=== FOLLOW sets ===")
        for nt in sorted(g.non_terminals):
            f = ', '.join(sorted(self.follow.get(nt, set())))
            print(f"  FOLLOW({nt}) = {{ {f} }}")
