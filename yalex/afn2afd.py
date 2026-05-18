"""
NFA → DFA conversion via the Subset Construction algorithm.
No regex library is used.
"""


# ------------------------------------------------------------------ #
# Data structures                                                      #
# ------------------------------------------------------------------ #

class DFAState:
    def __init__(self, state_id, nfa_states):
        self.id = state_id
        self.nfa_states = nfa_states    # frozenset of NFA state ids
        self.transitions = {}           # char -> DFAState
        self.is_final = False
        self.token_name = None

    def __repr__(self):
        return f'DFAState({self.id}, final={self.is_final}, token={self.token_name})'


class DFA:
    def __init__(self, states, start_state):
        self.states = states            # list[DFAState]
        self.start_state = start_state

    def __repr__(self):
        return f'DFA(states={len(self.states)}, start={self.start_state.id})'


# ------------------------------------------------------------------ #
# Subset Construction                                                  #
# ------------------------------------------------------------------ #

class SubsetConstruction:

    def __init__(self, nfa):
        self.nfa = nfa
        self._id_map = nfa.all_states_dict()    # {nfa_state_id: State}

    def convert(self):
        start_closure = self._epsilon_closure({self.nfa.start_state.id})

        dfa_id = 0
        start_dfa = DFAState(dfa_id, start_closure)
        self._assign_final(start_dfa)
        dfa_id += 1

        dfa_map = {start_closure: start_dfa}  # frozenset -> DFAState
        queue = [start_closure]

        while queue:
            nfa_set = queue.pop(0)
            current = dfa_map[nfa_set]

            # Collect all symbols reachable from this NFA state set
            symbols = set()
            for sid in nfa_set:
                state = self._id_map.get(sid)
                if state:
                    symbols.update(state.transitions.keys())

            for sym in symbols:
                moved = self._move(nfa_set, sym)
                if not moved:
                    continue
                closed = self._epsilon_closure(moved)
                if not closed:
                    continue

                if closed not in dfa_map:
                    new_dfa = DFAState(dfa_id, closed)
                    self._assign_final(new_dfa)
                    dfa_id += 1
                    dfa_map[closed] = new_dfa
                    queue.append(closed)

                current.transitions[sym] = dfa_map[closed]

        all_states = list(dfa_map.values())
        return DFA(all_states, start_dfa)

    # ---------------------------------------------------------------- #

    def _epsilon_closure(self, state_ids):
        """Return frozenset of all NFA state ids reachable via epsilon."""
        closure = set(state_ids)
        stack = list(state_ids)
        while stack:
            sid = stack.pop()
            state = self._id_map.get(sid)
            if state is None:
                continue
            for t in state.epsilon:
                if t.id not in closure:
                    closure.add(t.id)
                    stack.append(t.id)
        return frozenset(closure)

    def _move(self, state_ids, symbol):
        """Return set of NFA state ids reachable via `symbol` from state_ids."""
        result = set()
        for sid in state_ids:
            state = self._id_map.get(sid)
            if state and symbol in state.transitions:
                for t in state.transitions[symbol]:
                    result.add(t.id)
        return result

    def _assign_final(self, dfa_state):
        """Mark dfa_state as final and assign token name (highest priority rule)."""
        candidates = []
        for sid in dfa_state.nfa_states:
            state = self._id_map.get(sid)
            if state and state.is_final and state.token_priority >= 0:
                candidates.append((state.token_priority, state.token_name))

        if candidates:
            candidates.sort(key=lambda x: x[0])
            dfa_state.is_final = True
            dfa_state.token_name = candidates[0][1]
