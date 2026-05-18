"""
Entry point for the lexer/parser generator tool.

Usage:
    python main.py <file.yal>            # generate lexer
    python main.py <file.yal> --test     # generate + run quick test
"""

import sys
import os


def usage():
    print("Usage: python main.py <file.yal> [--test]")
    sys.exit(1)


def generate_lexer(yal_path):
    from yalex.lexer_generator import LexerGenerator
    gen = LexerGenerator()
    gen.generate_from_file(yal_path)


def run_test(yal_path):
    generate_lexer(yal_path)

    generated_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'generated', 'lexer.py'
    )
    if not os.path.exists(generated_path):
        print("Generated lexer not found.")
        return

    # Import and exercise the generated lexer
    import importlib.util
    spec = importlib.util.spec_from_file_location("lexer", generated_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    Lexer = mod.Lexer
    sample = input("\nEnter test input (blank for default): ").strip()
    if not sample:
        sample = "123 abc + -  hello_world 456"

    print(f"\nTokenising: {sample!r}\n")
    lex = Lexer(sample)
    for tok in lex.tokenize():
        print(f"  {tok}")


def main():
    if len(sys.argv) < 2:
        usage()

    yal_path = sys.argv[1]
    if not os.path.exists(yal_path):
        print(f"File not found: {yal_path}")
        sys.exit(1)

    test_mode = '--test' in sys.argv

    if test_mode:
        run_test(yal_path)
    else:
        generate_lexer(yal_path)


if __name__ == '__main__':
    main()
