"""
Entry point for the lexer/parser generator tool.

Usage:
    python main.py --gui                           # launch graphical interface
    python main.py <file.yal>                      # generate lexer
    python main.py <file.yal> --test               # generate + run quick lexer test
    python main.py <file.yalp>                     # generate parser
    python main.py <file.yalp> --verbose           # generate parser with full trace
    python main.py <file.yal> <file.yalp>          # generate both
    python main.py <file.yal> <file.yalp> --test   # generate both + run end-to-end test
"""

import sys
import os


def usage():
    print(__doc__)
    sys.exit(1)


# ------------------------------------------------------------------
# Lexer generation
# ------------------------------------------------------------------

def generate_lexer(yal_path):
    from yalex.lexer_generator import LexerGenerator
    gen = LexerGenerator()
    gen.generate_from_file(yal_path)


def run_lexer_test(yal_path):
    generate_lexer(yal_path)

    generated_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'generated', 'lexer.py'
    )
    if not os.path.exists(generated_path):
        print("Generated lexer not found.")
        return

    import importlib.util
    spec = importlib.util.spec_from_file_location("lexer", generated_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    Lexer = mod.Lexer
    sample = input("\nEnter test input (blank for default): ").strip()
    if not sample:
        sample = "x = 123 + y * (456 - z);"

    print(f"\nTokenising: {sample!r}\n")
    lex = Lexer(sample)
    for tok in lex.tokenize():
        print(f"  {tok}")


# ------------------------------------------------------------------
# Parser generation
# ------------------------------------------------------------------

def generate_parser(yalp_path, verbose=False):
    from yapar.parser_generator import ParserGenerator
    gen = ParserGenerator()
    return gen.generate_from_file(yalp_path, verbose=verbose)


def run_end_to_end_test(yal_path, yalp_path):
    """Generate both lexer and parser, then run an interactive parse test."""
    generate_lexer(yal_path)
    grammar, states, table = generate_parser(yalp_path, verbose=False)

    # Load generated modules dynamically
    root = os.path.dirname(os.path.abspath(__file__))

    import importlib.util

    lexer_path = os.path.join(root, 'generated', 'lexer.py')
    spec = importlib.util.spec_from_file_location("gen_lexer", lexer_path)
    lex_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lex_mod)

    parser_path = os.path.join(root, 'generated', 'parser.py')
    spec2 = importlib.util.spec_from_file_location("gen_parser", parser_path)
    par_mod = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(par_mod)

    sample = input("\nEnter test input (blank for default): ").strip()
    if not sample:
        sample = "x = 1 + 2;"

    print(f"\nParsing: {sample!r}\n")
    lex = lex_mod.Lexer(sample)
    tokens = lex.tokenize()

    print("Tokens:")
    for tok in tokens:
        print(f"  {tok}")
    print()

    try:
        par_mod.parse(tokens)
        print("\nParse successful.")
    except par_mod.ParseError as e:
        print(f"\nParse error: {e}")


# ------------------------------------------------------------------
# Main
# ------------------------------------------------------------------

def launch_gui():
    from ui.interface import main as gui_main
    gui_main()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}

    # Launch GUI when requested or when no arguments are given
    if '--gui' in flags or not sys.argv[1:]:
        launch_gui()
        return

    if not args:
        usage()

    yal_files  = [a for a in args if a.endswith('.yal')]
    yalp_files = [a for a in args if a.endswith('.yalp')]

    verbose  = '--verbose'  in flags
    test     = '--test'     in flags

    # Validate paths
    for path in yal_files + yalp_files:
        if not os.path.exists(path):
            print(f"File not found: {path}")
            sys.exit(1)

    if not yal_files and not yalp_files:
        print("No .yal or .yalp file provided.")
        usage()

    # Dispatch
    if yal_files and yalp_files:
        if test:
            run_end_to_end_test(yal_files[0], yalp_files[0])
        else:
            generate_lexer(yal_files[0])
            generate_parser(yalp_files[0], verbose=verbose)

    elif yal_files:
        if test:
            run_lexer_test(yal_files[0])
        else:
            generate_lexer(yal_files[0])

    elif yalp_files:
        generate_parser(yalp_files[0], verbose=verbose)


if __name__ == '__main__':
    main()
