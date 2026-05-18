"""
LR(0) ACTION / GOTO table construction.

ACTION table  — indexed by (state_id, terminal):
    ('shift',  next_state_id)   — consume lookahead, push next_state
    ('reduce', production)      — pop |rhs| states, push GOTO result
    ('accept',)                 — parsing complete

GOTO table    — indexed by (state_id, non_terminal):
    next_state_id               — used after a reduce

LR(0) reduce rule: when an item is complete (dot at end), reduce on
ALL terminals (and '$'). This can produce shift/reduce or reduce/reduce
conflicts for ambiguous / non-LR(0) grammars.  Conflicts are recorded
and shift is preferred over reduce (standard resolution).
"""


class ParsingTable:
    def __init__(self):
        self.action = {}    # {(state_id, terminal): ('shift'|'reduce'|'accept', ...)}
        self.goto = {}      # {(state_id, non_terminal): state_id}
        self.conflicts = [] # [(key, existing_action, new_action, conflict_type)]

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def build(self, states, aug_prod, grammar):
        """
        Populate ACTION and GOTO from the canonical LR(0) automaton.

        Parameters:
            states   — list[LR0State] from build_lr0_automaton()
            aug_prod — augmented production  S' -> S
            grammar  — Grammar object
        """
        all_terminals = grammar.terminals | {'$'}

        for state in states:
            for item in state.items:
                sym = item.dot_symbol

                if sym is not None:
                    # --- Shift (terminal) or Goto (non-terminal) ---
                    if sym in grammar.terminals and sym in state.transitions:
                        self._add_action(
                            (state.id, sym),
                            ('shift', state.transitions[sym].id),
                        )
                    elif sym in grammar.non_terminals and sym in state.transitions:
                        self.goto[(state.id, sym)] = state.transitions[sym].id

                else:
                    # --- Complete item: reduce or accept ---
                    if item.production == aug_prod:
                        # S' -> S •  means accept on '$'
                        self._add_action((state.id, '$'), ('accept',))
                    else:
                        # LR(0): reduce on every terminal (including '$')
                        for terminal in all_terminals:
                            self._add_action(
                                (state.id, terminal),
                                ('reduce', item.production),
                            )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _add_action(self, key, new_action):
        if key not in self.action:
            self.action[key] = new_action
            return

        existing = self.action[key]
        if existing == new_action:
            return

        # Conflict detected
        if existing[0] == 'shift' and new_action[0] == 'reduce':
            ctype = 'shift/reduce'
        elif existing[0] == 'reduce' and new_action[0] == 'shift':
            ctype = 'shift/reduce'
        else:
            ctype = 'reduce/reduce'

        # Prefer shift over reduce (common default resolution)
        if new_action[0] == 'shift':
            self.action[key] = new_action
            self.conflicts.append((key, new_action, existing, ctype))  # kept, ignored
        else:
            self.conflicts.append((key, existing, new_action, ctype))  # kept, ignored

    # ------------------------------------------------------------------
    # Display helper
    # ------------------------------------------------------------------

    def print_table(self, grammar):
        terminals = sorted(grammar.terminals | {'$'})
        non_terminals = sorted(grammar.non_terminals)
        states = sorted(set(s for s, _ in list(self.action.keys()) + list(self.goto.keys())))

        # Header
        col_w = 20
        header = f"{'State':>6} | " + " | ".join(f"{t:^{col_w}}" for t in terminals)
        if non_terminals:
            header += " || " + " | ".join(f"{nt:^{col_w}}" for nt in non_terminals)
        print("=== Parsing Table ===")
        print(header)
        print('-' * len(header))

        for s in states:
            row = f"{s:>6} | "
            cells = []
            for t in terminals:
                act = self.action.get((s, t))
                if act is None:
                    cells.append(f"{'':^{col_w}}")
                elif act[0] == 'shift':
                    cells.append(f"{'s' + str(act[1]):^{col_w}}")
                elif act[0] == 'reduce':
                    cells.append(f"{'r:' + str(act[1]):^{col_w}}")
                elif act[0] == 'accept':
                    cells.append(f"{'acc':^{col_w}}")
            row += " | ".join(cells)
            if non_terminals:
                goto_cells = []
                for nt in non_terminals:
                    g = self.goto.get((s, nt))
                    goto_cells.append(f"{str(g) if g is not None else '':^{col_w}}")
                row += " || " + " | ".join(goto_cells)
            print(row)

        if self.conflicts:
            print(f"\nWARNING: {len(self.conflicts)} conflict(s):")
            for key, a, b, ctype in self.conflicts:
                print(f"  {ctype} in state {key[0]} on '{key[1]}'")
                print(f"    kept:     {a}")
                print(f"    ignored:  {b}")
