"""
DFA minimization using Hopcroft's algorithm.
No regex library is used.
"""

from yalex.afn2afd import DFAState, DFA


class Hopcroft:

    def minimize(self, dfa):
        if not dfa.states:
            return dfa

        id_to_state = {s.id: s for s in dfa.states}

        # ---- Initial partition ---------------------------------------- #
        # Group 0: non-final states
        # Group N: final states grouped by token_name
        groups = {}
        for state in dfa.states:
            if state.is_final:
                key = ('F', state.token_name)
            else:
                key = ('NF',)
            groups.setdefault(key, set()).add(state.id)

        partition = [g for g in groups.values() if g]

        # ---- Collect all alphabet symbols ----------------------------- #
        symbols = set()
        for state in dfa.states:
            symbols.update(state.transitions.keys())

        # ---- Iterative refinement ------------------------------------- #
        changed = True
        while changed:
            changed = False
            new_partition = []
            for group in partition:
                splits = self._split_group(group, partition, symbols, id_to_state)
                if len(splits) > 1:
                    changed = True
                new_partition.extend(splits)
            partition = new_partition

        # ---- Build minimized DFA -------------------------------------- #
        state_to_part = {}
        for i, group in enumerate(partition):
            for sid in group:
                state_to_part[sid] = i

        new_states = []
        part_to_new = {}

        for i, group in enumerate(partition):
            rep_id = next(iter(group))
            rep = id_to_state[rep_id]
            ns = DFAState(i, frozenset(group))
            ns.is_final = rep.is_final
            ns.token_name = rep.token_name
            new_states.append(ns)
            part_to_new[i] = ns

        # Add transitions using representative's transitions
        for i, group in enumerate(partition):
            rep_id = next(iter(group))
            rep = id_to_state[rep_id]
            new_s = part_to_new[i]
            for sym, tgt in rep.transitions.items():
                tgt_part = state_to_part[tgt.id]
                new_s.transitions[sym] = part_to_new[tgt_part]

        start_part = state_to_part[dfa.start_state.id]
        new_start = part_to_new[start_part]

        return DFA(new_states, new_start)

    # ------------------------------------------------------------------ #

    def _split_group(self, group, partition, symbols, id_to_state):
        """Split `group` if any two members differ on some symbol."""
        if len(group) <= 1:
            return [set(group)]

        # Build partition index for quick lookup
        state_to_part_idx = {}
        for idx, part in enumerate(partition):
            for sid in part:
                state_to_part_idx[sid] = idx

        def signature(sid):
            state = id_to_state[sid]
            sig = []
            for sym in sorted(symbols):
                if sym in state.transitions:
                    tgt = state.transitions[sym]
                    sig.append((sym, state_to_part_idx.get(tgt.id, -1)))
                else:
                    sig.append((sym, -1))
            return tuple(sig)

        buckets = {}
        for sid in group:
            key = signature(sid)
            buckets.setdefault(key, set()).add(sid)

        return list(buckets.values())
