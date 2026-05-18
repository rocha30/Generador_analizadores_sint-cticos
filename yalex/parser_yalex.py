class TokenDefinition:
    def __init__(self, name, regex):
        self.name = name
        self.regex = regex

    def __repr__(self):
        return f'TokenDefinition({self.name!r}, {self.regex!r})'


class LexerRule:
    def __init__(self, regex, token_name):
        self.regex = regex
        self.token_name = token_name

    def __repr__(self):
        return f'LexerRule({self.regex!r}, {self.token_name!r})'


class YALexParser:
    def __init__(self):
        self.definitions = {}   # name -> regex string
        self.token_defs = []    # list of TokenDefinition
        self.rules = []         # list of LexerRule

    def parse_file(self, filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            source = f.read()
        return self.parse(source)

    def parse(self, source):
        source = self._remove_comments(source)
        self._parse_source(source)
        return self

    # ------------------------------------------------------------------ #
    # Comment removal  (* ... *)  with nesting support                    #
    # ------------------------------------------------------------------ #
    def _remove_comments(self, source):
        result = []
        i = 0
        n = len(source)
        while i < n:
            if i + 1 < n and source[i] == '(' and source[i + 1] == '*':
                depth = 1
                i += 2
                while i < n and depth > 0:
                    if i + 1 < n and source[i] == '(' and source[i + 1] == '*':
                        depth += 1
                        i += 2
                    elif i + 1 < n and source[i] == '*' and source[i + 1] == ')':
                        depth -= 1
                        i += 2
                    else:
                        # Preserve newlines so line counting stays consistent
                        if source[i] == '\n':
                            result.append('\n')
                        i += 1
            else:
                result.append(source[i])
                i += 1
        return ''.join(result)

    # ------------------------------------------------------------------ #
    # Top-level source parse                                              #
    # ------------------------------------------------------------------ #
    def _parse_source(self, source):
        n = len(source)
        i = 0
        while i < n:
            # Skip whitespace
            while i < n and source[i].isspace():
                i += 1
            if i >= n:
                break

            # 'let' definition
            if source[i:i + 4] in ('let ', 'let\t'):
                i, name, regex = self._parse_let(source, i + 3)
                if name:
                    self.definitions[name] = regex
                    self.token_defs.append(TokenDefinition(name, regex))
            # 'rule' section
            elif source[i:i + 5] in ('rule ', 'rule\t'):
                self._parse_rule_section(source[i:])
                break
            else:
                # Skip unrecognised line
                while i < n and source[i] != '\n':
                    i += 1

    def _parse_let(self, source, i):
        n = len(source)
        # skip whitespace
        while i < n and source[i].isspace():
            i += 1
        # read name
        j = i
        while j < n and (source[j].isalnum() or source[j] == '_'):
            j += 1
        name = source[i:j]
        i = j
        # skip to '='
        while i < n and source[i] != '=':
            i += 1
        i += 1  # skip '='
        # skip trailing space on same line (not newline)
        while i < n and source[i] in ' \t':
            i += 1
        # read regex until end of line
        j = i
        while j < n and source[j] != '\n':
            j += 1
        regex = source[i:j].strip()
        return j, name, regex

    # ------------------------------------------------------------------ #
    # Rule section parser                                                 #
    # ------------------------------------------------------------------ #
    def _parse_rule_section(self, text):
        eq_idx = text.find('=')
        if eq_idx == -1:
            return
        text = text[eq_idx + 1:]

        i = 0
        n = len(text)
        while i < n:
            # Skip whitespace and rule-separator '|'
            while i < n and (text[i].isspace() or text[i] == '|'):
                i += 1
            if i >= n:
                break

            # Find the opening '{' of the action at depth 0
            brace_start = self._find_action_brace(text, i)
            if brace_start == -1:
                break

            regex = text[i:brace_start].strip()

            # Find matching '}'
            brace_end = self._find_closing_brace(text, brace_start + 1)
            if brace_end == -1:
                break

            action = text[brace_start + 1:brace_end].strip()

            if regex:
                token_name = self._extract_token_name(action)
                self.rules.append(LexerRule(regex, token_name))

            i = brace_end + 1

    def _find_action_brace(self, text, start):
        """Find first '{' at depth 0 (outside (), [], and char literals)."""
        i = start
        n = len(text)
        depth = 0
        while i < n:
            c = text[i]
            if c == "'":
                i += 1
                if i < n and text[i] == '\\':
                    i += 2
                elif i < n:
                    i += 1
                if i < n and text[i] == "'":
                    i += 1
            elif c == '"':
                i += 1
                while i < n and text[i] != '"':
                    if text[i] == '\\':
                        i += 1
                    i += 1
                if i < n:
                    i += 1
            elif c in '([':
                depth += 1
                i += 1
            elif c in ')]':
                depth -= 1
                i += 1
            elif c == '{' and depth == 0:
                return i
            else:
                i += 1
        return -1

    def _find_closing_brace(self, text, start):
        """Find the '}' that closes the action block (depth tracking)."""
        i = start
        n = len(text)
        depth = 1
        while i < n and depth > 0:
            if text[i] == '{':
                depth += 1
            elif text[i] == '}':
                depth -= 1
            i += 1
        if depth == 0:
            return i - 1
        return -1

    # ------------------------------------------------------------------ #
    # Token name extraction from action string                            #
    # ------------------------------------------------------------------ #
    def _extract_token_name(self, action):
        action = action.strip()
        if not action:
            return None

        # Look for double-quoted string: return ("TOKEN", ...) or "TOKEN"
        i = 0
        while i < len(action):
            if action[i] == '"':
                j = i + 1
                while j < len(action) and action[j] != '"':
                    j += 1
                token = action[i + 1:j]
                if token:
                    return token
            i += 1

        # Look for bare uppercase / capitalised identifier
        parts = action.split()
        for part in parts:
            clean = part.strip("()'\".,;:")
            if clean and (clean.isupper() or (clean[0].isupper() and clean.isidentifier())):
                # Exclude Python keywords we might see in actions
                if clean not in ('None', 'True', 'False', 'return', 'EOF'):
                    return clean

        # Return the first word stripped of punctuation as fallback
        if parts:
            candidate = parts[0].strip("()'\".,;:")
            if candidate.isidentifier():
                return candidate.upper()

        return None
