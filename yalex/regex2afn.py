"""
Thompson's NFA construction from YALex regex strings.
No regex library is used.
"""


# ------------------------------------------------------------------ #
# Data structures                                                      #
# ------------------------------------------------------------------ #

class State:
    _id_counter = 0

    def __init__(self):
        State._id_counter += 1
        self.id = State._id_counter
        self.transitions = {}   # char -> list[State]
        self.epsilon = []       # list[State] (epsilon transitions)
        self.is_final = False
        self.token_name = None
        self.token_priority = -1

    def __repr__(self):
        return f'State({self.id}, final={self.is_final})'


class NFA:
    def __init__(self, start_state, final_state):
        self.start_state = start_state
        self.final_state = final_state   # None for combined NFA
        self.states = self._collect_states()

    def _collect_states(self):
        visited = {}
        stack = [self.start_state]
        while stack:
            s = stack.pop()
            if s.id in visited:
                continue
            visited[s.id] = s
            for targets in s.transitions.values():
                for t in targets:
                    if t.id not in visited:
                        stack.append(t)
            for t in s.epsilon:
                if t.id not in visited:
                    stack.append(t)
        return list(visited.values())

    def all_states_dict(self):
        """Return {id: State} for every reachable state."""
        return {s.id: s for s in self._collect_states()}


# ------------------------------------------------------------------ #
# Regex parser (recursive descent, no re module)                      #
# ------------------------------------------------------------------ #

class RegexParser:
    """Parse a YALex regex string into an AST.

    AST node forms:
      ('char', c)
      ('charclass', set_of_chars)
      ('concat', left, right)
      ('union', left, right)
      ('star', child)
      ('plus', child)
      ('optional', child)
      ('epsilon',)
      ('eof',)
    """

    def __init__(self, text, definitions=None):
        self.text = text
        self.pos = 0
        self.definitions = definitions or {}

    def parse(self):
        ast = self._parse_union()
        return ast

    # ---------- grammar ------------------------------------------- #

    def _parse_union(self):
        left = self._parse_concat()
        while self._peek() == '|':
            self.pos += 1
            right = self._parse_concat()
            left = ('union', left, right)
        return left

    def _parse_concat(self):
        atoms = []
        while True:
            self._skip_ws()
            c = self._peek()
            if c is None or c in '|)':
                break
            atom = self._parse_repeat()
            if atom is None:
                break
            atoms.append(atom)
        if not atoms:
            return ('epsilon',)
        result = atoms[0]
        for a in atoms[1:]:
            result = ('concat', result, a)
        return result

    def _parse_repeat(self):
        atom = self._parse_atom()
        if atom is None:
            return None
        self._skip_ws()
        c = self._peek()
        if c == '*':
            self.pos += 1
            return ('star', atom)
        if c == '+':
            self.pos += 1
            return ('plus', atom)
        if c == '?':
            self.pos += 1
            return ('optional', atom)
        return atom

    def _parse_atom(self):
        self._skip_ws()
        c = self._peek()
        if c is None or c in '|)':
            return None

        if c == "'":
            return ('char', self._read_char_literal())

        if c == '"':
            return self._read_string_literal()

        if c == '[':
            chars = self._read_char_class()
            return ('charclass', chars)

        if c == '(':
            self.pos += 1
            inner = self._parse_union()
            if self._peek() == ')':
                self.pos += 1
            return inner

        if c.isalpha() or c == '_':
            return self._read_name()

        # Ignore unrecognised punctuation
        self.pos += 1
        return None

    # ---------- literals ------------------------------------------ #

    def _read_char_literal(self):
        self.pos += 1   # skip opening '
        char = self._read_one_char()
        if self._peek() == "'":
            self.pos += 1
        return char

    def _read_one_char(self):
        if self.pos >= len(self.text):
            return ''
        c = self.text[self.pos]
        if c == '\\':
            self.pos += 1
            if self.pos >= len(self.text):
                return '\\'
            esc = self.text[self.pos]
            self.pos += 1
            return {
                'n': '\n', 't': '\t', 'r': '\r',
                '\\': '\\', "'": "'", '"': '"', '0': '\x00',
                's': ' ',
            }.get(esc, esc)
        self.pos += 1
        return c

    def _read_string_literal(self):
        self.pos += 1   # skip opening "
        chars = []
        while self.pos < len(self.text) and self.text[self.pos] != '"':
            chars.append(self._read_one_char())
        if self._peek() == '"':
            self.pos += 1
        if not chars:
            return ('epsilon',)
        result = ('char', chars[0])
        for ch in chars[1:]:
            result = ('concat', result, ('char', ch))
        return result

    def _read_char_class(self):
        self.pos += 1   # skip '['
        chars = set()
        negate = False

        if self._peek() == '^':
            negate = True
            self.pos += 1

        while self.pos < len(self.text) and self.text[self.pos] != ']':
            self._skip_ws()
            if self.pos < len(self.text) and self.text[self.pos] == ']':
                break

            if self._peek() == "'":
                c1 = self._read_char_literal()
                self._skip_ws()
                if self._peek() == '-':
                    self.pos += 1
                    self._skip_ws()
                    if self._peek() == "'":
                        c2 = self._read_char_literal()
                        lo, hi = ord(c1), ord(c2)
                        if lo > hi:
                            lo, hi = hi, lo
                        for code in range(lo, hi + 1):
                            chars.add(chr(code))
                    else:
                        chars.add(c1)
                        chars.add('-')
                else:
                    chars.add(c1)
            else:
                self.pos += 1   # skip unknown inside []

        if self._peek() == ']':
            self.pos += 1

        if negate:
            all_printable = set(chr(i) for i in range(1, 128))
            chars = all_printable - chars

        return chars

    def _read_name(self):
        j = self.pos
        while j < len(self.text) and (self.text[j].isalnum() or self.text[j] == '_'):
            j += 1
        name = self.text[self.pos:j]
        self.pos = j

        if name == 'eof':
            return ('eof',)

        if name in self.definitions:
            sub = RegexParser(self.definitions[name], self.definitions)
            return sub.parse()

        # Unknown name → epsilon (graceful degradation)
        return ('epsilon',)

    # ---------- helpers ------------------------------------------- #

    def _peek(self):
        if self.pos < len(self.text):
            return self.text[self.pos]
        return None

    def _skip_ws(self):
        while self.pos < len(self.text) and self.text[self.pos] in ' \t':
            self.pos += 1


# ------------------------------------------------------------------ #
# Thompson NFA builder                                                 #
# ------------------------------------------------------------------ #

class ThompsonBuilder:

    def build(self, ast):
        kind = ast[0]

        if kind == 'char':
            return self._char_nfa(ast[1])

        if kind == 'charclass':
            return self._charclass_nfa(ast[1])

        if kind == 'concat':
            left = self.build(ast[1])
            right = self.build(ast[2])
            return self._concat(left, right)

        if kind == 'union':
            left = self.build(ast[1])
            right = self.build(ast[2])
            return self._union(left, right)

        if kind == 'star':
            inner = self.build(ast[1])
            return self._star(inner)

        if kind == 'plus':
            inner = self.build(ast[1])
            return self._plus(inner)

        if kind == 'optional':
            inner = self.build(ast[1])
            return self._optional(inner)

        if kind == 'eof':
            return self._char_nfa('\x00')   # sentinel for EOF

        # epsilon / unknown
        return self._epsilon_nfa()

    # ---------- Thompson primitives ------------------------------- #

    def _char_nfa(self, c):
        s = State()
        f = State()
        f.is_final = True
        s.transitions[c] = [f]
        nfa = NFA(s, f)
        return nfa

    def _charclass_nfa(self, chars):
        s = State()
        f = State()
        f.is_final = True
        for c in chars:
            s.transitions[c] = [f]
        nfa = NFA(s, f)
        return nfa

    def _epsilon_nfa(self):
        s = State()
        f = State()
        f.is_final = True
        s.epsilon.append(f)
        nfa = NFA(s, f)
        return nfa

    def _concat(self, a, b):
        a.final_state.is_final = False
        a.final_state.epsilon.append(b.start_state)
        nfa = NFA(a.start_state, b.final_state)
        return nfa

    def _union(self, a, b):
        s = State()
        f = State()
        f.is_final = True
        a.final_state.is_final = False
        b.final_state.is_final = False
        s.epsilon.append(a.start_state)
        s.epsilon.append(b.start_state)
        a.final_state.epsilon.append(f)
        b.final_state.epsilon.append(f)
        nfa = NFA(s, f)
        return nfa

    def _star(self, a):
        s = State()
        f = State()
        f.is_final = True
        a.final_state.is_final = False
        s.epsilon.append(a.start_state)
        s.epsilon.append(f)
        a.final_state.epsilon.append(a.start_state)
        a.final_state.epsilon.append(f)
        nfa = NFA(s, f)
        return nfa

    def _plus(self, a):
        f = State()
        f.is_final = True
        a.final_state.is_final = False
        a.final_state.epsilon.append(a.start_state)   # loop
        a.final_state.epsilon.append(f)               # accept
        nfa = NFA(a.start_state, f)
        return nfa

    def _optional(self, a):
        s = State()
        f = State()
        f.is_final = True
        a.final_state.is_final = False
        s.epsilon.append(a.start_state)
        s.epsilon.append(f)
        a.final_state.epsilon.append(f)
        nfa = NFA(s, f)
        return nfa


# ------------------------------------------------------------------ #
# Public helper                                                        #
# ------------------------------------------------------------------ #

def expand_definitions(regex, definitions, _expanding=None):
    """Recursively expand named references in a regex string."""
    if _expanding is None:
        _expanding = set()

    result = []
    i = 0
    n = len(regex)
    while i < n:
        c = regex[i]
        if c == "'":
            # copy char literal verbatim
            result.append(c)
            i += 1
            if i < n and regex[i] == '\\':
                result.append(regex[i])
                i += 1
            if i < n:
                result.append(regex[i])
                i += 1
            if i < n and regex[i] == "'":
                result.append(regex[i])
                i += 1
        elif c == '"':
            # copy string literal verbatim
            result.append(c)
            i += 1
            while i < n and regex[i] != '"':
                if regex[i] == '\\':
                    result.append(regex[i])
                    i += 1
                if i < n:
                    result.append(regex[i])
                    i += 1
            if i < n:
                result.append(regex[i])
                i += 1
        elif c == '[':
            # copy char class verbatim
            depth = 1
            result.append(c)
            i += 1
            while i < n and depth > 0:
                if regex[i] == '[':
                    depth += 1
                elif regex[i] == ']':
                    depth -= 1
                result.append(regex[i])
                i += 1
        elif c.isalpha() or c == '_':
            j = i
            while j < n and (regex[j].isalnum() or regex[j] == '_'):
                j += 1
            name = regex[i:j]
            if name in definitions and name not in _expanding:
                expanded = expand_definitions(
                    definitions[name], definitions, _expanding | {name}
                )
                result.append('(' + expanded + ')')
                i = j
            else:
                result.append(name)
                i = j
        else:
            result.append(c)
            i += 1

    return ''.join(result)


def build_combined_nfa(rules, definitions):
    """Build a single NFA for all lexer rules (Thompson + union at top)."""
    start = State()
    builder = ThompsonBuilder()

    for priority, rule in enumerate(rules):
        expanded = expand_definitions(rule.regex, definitions)
        parser = RegexParser(expanded, definitions)
        ast = parser.parse()
        nfa = builder.build(ast)

        # Tag the accepting state with token metadata
        nfa.final_state.token_name = rule.token_name
        nfa.final_state.token_priority = priority

        start.epsilon.append(nfa.start_state)

    combined = NFA(start, None)
    return combined
