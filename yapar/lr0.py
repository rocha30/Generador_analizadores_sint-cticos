"""
LR(0) item construction and canonical automaton builder.

An LR(0) item is a production with a dot (•) marking how far parsing
has progressed:
    E -> E • PLUS T    (dot at position 1, next expected: PLUS)
    E -> E PLUS T •    (complete item, reduce)

The canonical collection is built with:
    closure(I)  — expand items by adding kernel items for non-terminals after dot
    goto(I, X)  — move dot past X and take closure

The augmented start production  S' -> S  is used so we have a unique
accept item:  S' -> S •
"""

from yapar.grammar import Production


class LR0Item:
    __slots__ = ('production', 'dot_position')

    def __init__(self, production, dot_position):
        self.production = production
        self.dot_position = dot_position

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def dot_symbol(self):
        """Symbol immediately after the dot, or None if item is complete."""
        rhs = self.production.right
        if self.dot_position < len(rhs):
            return rhs[self.dot_position]
        return None

    @property
    def is_complete(self):
        return self.dot_position >= len(self.production.right)

    def advance(self):
        """Return a new item with the dot shifted one position right."""
        return LR0Item(self.production, self.dot_position + 1)

    # ------------------------------------------------------------------
    # Equality / hashing (needed for use in sets)
    # ------------------------------------------------------------------

    def __eq__(self, other):
        return (isinstance(other, LR0Item)
                and self.production == other.production
                and self.dot_position == other.dot_position)

    def __hash__(self):
        return hash((self.production, self.dot_position))

    def __repr__(self):
        rhs = list(self.production.right)
        rhs.insert(self.dot_position, '•')
        lhs = self.production.left
        return f"{lhs} -> {' '.join(rhs) if rhs else '•'}"


class LR0State:
    def __init__(self, state_id, items):
        self.id = state_id
        self.items = frozenset(items)   # frozenset[LR0Item]
        self.transitions = {}           # {symbol: LR0State}

    def __repr__(self):
        items_str = '\n  '.join(str(i) for i in sorted(self.items, key=str))
        return f"State {self.id}:\n  {items_str}"


# ------------------------------------------------------------------
# Closure and Goto
# ------------------------------------------------------------------

def closure(items, grammar):
    """
    Compute the ε-closure (LR(0) closure) of a collection of items.
    For every item  A -> α • B β,  add all items  B -> • γ  for each
    production B -> γ in the grammar.
    """
    result = set(items)
    queue = list(items)
    while queue:
        item = queue.pop()
        sym = item.dot_symbol
        if sym is not None and sym in grammar.non_terminals:
            for prod in grammar.productions:
                if prod.left == sym:
                    new_item = LR0Item(prod, 0)
                    if new_item not in result:
                        result.add(new_item)
                        queue.append(new_item)
    return frozenset(result)


def goto(state_items, symbol, grammar):
    """
    Compute GOTO(I, X): advance the dot past X in all matching items,
    then take the closure.
    """
    moved = {item.advance()
             for item in state_items
             if item.dot_symbol == symbol}
    if not moved:
        return frozenset()
    return closure(moved, grammar)


# ------------------------------------------------------------------
# Canonical LR(0) automaton
# ------------------------------------------------------------------

def build_lr0_automaton(grammar):
    """
    Build the canonical collection of LR(0) states.

    Returns:
        start_state (LR0State)  — the initial state
        states      (list[LR0State])
        aug_prod    (Production) — the augmented production  S' -> S
    """
    # Augmented start production: add a prime to avoid name clashes
    aug_name = grammar.start_symbol + "'"
    aug_prod = Production(aug_name, [grammar.start_symbol])

    start_item = LR0Item(aug_prod, 0)
    start_closure = closure({start_item}, grammar)

    start_state = LR0State(0, start_closure)
    states = [start_state]
    items_to_state = {start_closure: start_state}
    queue = [start_state]

    # All grammar symbols
    all_symbols = grammar.terminals | grammar.non_terminals

    while queue:
        state = queue.pop(0)
        for sym in sorted(all_symbols):          # sorted for determinism
            new_items = goto(state.items, sym, grammar)
            if not new_items:
                continue
            if new_items not in items_to_state:
                new_state = LR0State(len(states), new_items)
                states.append(new_state)
                items_to_state[new_items] = new_state
                queue.append(new_state)
            state.transitions[sym] = items_to_state[new_items]

    return start_state, states, aug_prod


# ------------------------------------------------------------------
# Display helper
# ------------------------------------------------------------------

def print_automaton(states, aug_prod):
    print(f"=== LR(0) Automaton ({len(states)} states) ===")
    print(f"Augmented production: {aug_prod}\n")
    for state in states:
        print(f"State {state.id}:")
        for item in sorted(state.items, key=str):
            print(f"  {item}")
        if state.transitions:
            for sym, target in sorted(state.transitions.items()):
                print(f"  -- {sym} --> State {target.id}")
        print()
