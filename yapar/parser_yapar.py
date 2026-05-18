"""
Parser for .yalp grammar specification files.

File format:
    %token TOKEN1 TOKEN2 ...       (declare terminal tokens)
    IGNORE TOKEN_NAME              (optional: tokens the lexer skips)

    %%

    NonTerminal -> Sym1 Sym2 ...
    NonTerminal -> Sym3 | Sym4 Sym5   (alternatives on same line)

Rules:
    - Lines before %% are declarations.
    - Lines after %% are grammar productions.
    - The first production's LHS becomes the start symbol.
    - Empty right-hand side (epsilon) is written as 'EPSILON' or left blank.
    - Alternatives can be written with '|' on the same line.
    - Lines starting with '#' or '(*' are comments.
"""

from yapar.grammar import Grammar, Production


class YAParParser:
    def parse_file(self, filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            source = f.read()
        return self.parse(source)

    def parse(self, source):
        grammar = Grammar()
        lines = self._strip_comments(source).splitlines()

        header_lines, prod_lines = self._split_sections(lines)
        self._parse_header(header_lines, grammar)
        self._parse_productions(prod_lines, grammar)
        self._resolve_symbols(grammar)
        return grammar

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _strip_comments(self, source):
        """Remove (* ... *) block comments and # line comments."""
        result = []
        i = 0
        while i < len(source):
            if source[i:i+2] == '(*':
                end = source.find('*)', i + 2)
                i = end + 2 if end != -1 else len(source)
            elif source[i] == '#':
                end = source.find('\n', i)
                i = end + 1 if end != -1 else len(source)
            else:
                result.append(source[i])
                i += 1
        return ''.join(result)

    def _split_sections(self, lines):
        """Split lines into header (before %%) and productions (after %%)."""
        try:
            sep = next(i for i, l in enumerate(lines) if l.strip() == '%%')
            return lines[:sep], lines[sep + 1:]
        except StopIteration:
            # No %% separator: treat everything as productions if it contains '->'
            has_arrow = any('->' in l for l in lines)
            if has_arrow:
                return [], lines
            return lines, []

    def _parse_header(self, lines, grammar):
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line.startswith('%token'):
                tokens = line[6:].split()
                grammar.terminals.update(tokens)
            elif line.upper().startswith('IGNORE'):
                parts = line.split()
                for p in parts[1:]:
                    grammar.ignored.add(p)

    def _parse_productions(self, lines, grammar):
        """Parse production rules, supporting multi-line and '|' alternatives."""
        seen_lhs_order = []

        # Join continuation lines (lines that don't start a new production)
        merged = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if '->' in stripped or (merged and stripped.startswith('|')):
                if stripped.startswith('|') and merged:
                    merged[-1] = merged[-1] + ' ' + stripped
                else:
                    merged.append(stripped)
            elif merged:
                merged[-1] = merged[-1] + ' ' + stripped
            else:
                merged.append(stripped)

        for line in merged:
            if '->' not in line:
                continue
            lhs, _, rhs_full = line.partition('->')
            lhs = lhs.strip()
            if not lhs:
                continue

            grammar.non_terminals.add(lhs)
            if lhs not in seen_lhs_order:
                seen_lhs_order.append(lhs)

            # Split alternatives by '|'
            alternatives = rhs_full.split('|')
            for alt in alternatives:
                symbols = alt.strip().split()
                # 'EPSILON' keyword or empty means ε-production
                if symbols == ['EPSILON'] or not symbols:
                    symbols = []
                prod = Production(lhs, symbols)
                if prod not in grammar.productions:
                    grammar.productions.append(prod)

        if seen_lhs_order:
            grammar.start_symbol = seen_lhs_order[0]

    def _resolve_symbols(self, grammar):
        """
        Infer terminals: any symbol in RHS that isn't a declared non-terminal
        and isn't already in terminals is treated as a terminal.
        Remove non-terminals from the terminals set (they take precedence).
        """
        for prod in grammar.productions:
            for sym in prod.right:
                if sym not in grammar.non_terminals:
                    grammar.terminals.add(sym)

        # Non-terminals declared as %token should still be non-terminals
        grammar.terminals -= grammar.non_terminals
