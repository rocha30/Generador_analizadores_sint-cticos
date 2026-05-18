class Production:
    def __init__(self, left, right):
        self.left = left        # str: non-terminal symbol on the left
        self.right = list(right)  # list[str]: symbols on the right (empty = epsilon)

    def __eq__(self, other):
        return (isinstance(other, Production)
                and self.left == other.left
                and self.right == other.right)

    def __hash__(self):
        return hash((self.left, tuple(self.right)))

    def __repr__(self):
        rhs = ' '.join(self.right) if self.right else 'ε'
        return f"{self.left} -> {rhs}"


class Grammar:
    def __init__(self):
        self.terminals = set()       # set[str]
        self.non_terminals = set()   # set[str]
        self.productions = []        # list[Production]
        self.start_symbol = None     # str: first LHS seen in the grammar
        self.ignored = set()         # set[str]: token types to ignore (e.g. whitespace)
