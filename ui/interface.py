"""
GUI for the Lexer/Parser Generator.
Tkinter-based interface for loading .yal, .yalp, and .txt files
and visualizing tokens, parsing actions, DFA, LR(0), and tables.

Launch with:
    python main.py --gui
or directly:
    python ui/interface.py
"""

import os
import sys
import io
import importlib.util
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# ── Ensure project root is importable ────────────────────────────────────────
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from visualizer.afd_graph import draw_afd_on_canvas, generate_dot_afd
from visualizer.lr0_graph import draw_lr0_on_canvas, generate_dot_lr0


# ──────────────────────────────────────────────────────────────────────────────
# Main application window
# ──────────────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Generador de Analizadores Sintácticos — LR(0)")
        self.geometry("1280x820")
        self.minsize(900, 600)
        self.configure(bg="#ecf0f1")

        # ── Internal state ────────────────────────────────────────────────
        self.yal_path  = tk.StringVar(value="")
        self.yalp_path = tk.StringVar(value="")
        self.txt_path  = tk.StringVar(value="")

        self._dfa        = None
        self._lr0_states = None
        self._grammar    = None
        self._table      = None

        self._build_ui()

    # ──────────────────────────────────────────────────────────────────────
    # UI construction
    # ──────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        self._build_header()
        self._build_file_bar()
        self._build_run_bar()
        self._build_notebook()

    def _build_header(self):
        hdr = tk.Frame(self, bg="#2c3e50")
        hdr.pack(fill=tk.X)
        tk.Label(
            hdr,
            text="Generador de Analizadores Sintácticos — LR(0)",
            bg="#2c3e50", fg="white",
            font=("Helvetica", 14, "bold"),
            pady=9,
        ).pack()

    def _build_file_bar(self):
        bar = tk.LabelFrame(
            self,
            text="  Archivos de Entrada  ",
            bg="#ecf0f1",
            font=("Helvetica", 9, "bold"),
            padx=6, pady=6,
        )
        bar.pack(fill=tk.X, padx=8, pady=(6, 0))

        specs = [
            ("Lexer (.yal)",       self.yal_path,  [("YALex",  "*.yal"),  ("Todos", "*.*")]),
            ("Gramática (.yalp)",  self.yalp_path, [("YALpar", "*.yalp"), ("Todos", "*.*")]),
            ("Entrada (.txt)",     self.txt_path,  [("Texto",  "*.txt"),  ("Todos", "*.*")]),
        ]
        for col, (label, var, ftypes) in enumerate(specs):
            bar.columnconfigure(col, weight=1)
            cell = tk.Frame(bar, bg="#ecf0f1")
            cell.grid(row=0, column=col, padx=4, sticky="ew")
            tk.Button(
                cell,
                text=f"Cargar {label}",
                command=lambda v=var, ft=ftypes: self._pick_file(v, ft),
                bg="#2980b9", fg="white", activebackground="#1a6fa8",
                relief=tk.FLAT, padx=8, pady=4,
                font=("Helvetica", 9), cursor="hand2",
            ).pack(side=tk.LEFT)
            tk.Label(
                cell,
                textvariable=var,
                bg="#ecf0f1", fg="#555",
                font=("Helvetica", 8),
                wraplength=300, anchor="w",
            ).pack(side=tk.LEFT, padx=6)

    def _build_run_bar(self):
        bar = tk.Frame(self, bg="#ecf0f1", pady=4)
        bar.pack(fill=tk.X, padx=8)
        tk.Button(
            bar,
            text="▶  EJECUTAR",
            command=self._run,
            bg="#27ae60", fg="white", activebackground="#1d8348",
            font=("Helvetica", 11, "bold"),
            relief=tk.FLAT, padx=16, pady=6,
            cursor="hand2",
        ).pack(side=tk.LEFT)
        self._status_var = tk.StringVar(value="Esperando archivos…")
        tk.Label(
            bar,
            textvariable=self._status_var,
            bg="#ecf0f1", fg="#555",
            font=("Helvetica", 9),
        ).pack(side=tk.LEFT, padx=10)

    def _build_notebook(self):
        style = ttk.Style()
        style.configure("TNotebook.Tab", font=("Helvetica", 9), padding=[8, 4])

        self._nb = ttk.Notebook(self)
        self._nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 8))

        self._tok_text   = self._add_text_tab("Tokens")
        self._act_text   = self._add_text_tab("Acciones Parser")
        self._err_text   = self._add_text_tab("Errores")
        self._afd_canvas = self._add_canvas_tab("AFD")
        self._lr0_canvas = self._add_canvas_tab("LR(0)")
        self._tbl_text   = self._add_text_tab("Tablas")
        self._dot_text   = self._add_text_tab("DOT Export")
        self._log_text   = self._add_text_tab("Log")

    def _add_text_tab(self, name: str) -> scrolledtext.ScrolledText:
        frame = tk.Frame(self._nb)
        self._nb.add(frame, text=name)
        txt = scrolledtext.ScrolledText(
            frame,
            font=("Courier", 10),
            wrap=tk.NONE,
            state=tk.DISABLED,
            bg="#fafafa",
        )
        txt.pack(fill=tk.BOTH, expand=True)
        return txt

    def _add_canvas_tab(self, name: str) -> tk.Canvas:
        frame = tk.Frame(self._nb)
        self._nb.add(frame, text=name)
        hbar = tk.Scrollbar(frame, orient=tk.HORIZONTAL)
        vbar = tk.Scrollbar(frame, orient=tk.VERTICAL)
        canvas = tk.Canvas(
            frame,
            bg="white",
            xscrollcommand=hbar.set,
            yscrollcommand=vbar.set,
        )
        hbar.config(command=canvas.xview)
        vbar.config(command=canvas.yview)
        hbar.pack(side=tk.BOTTOM, fill=tk.X)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(fill=tk.BOTH, expand=True)
        # Mouse-wheel scrolling
        canvas.bind("<MouseWheel>",
                    lambda e, c=canvas: c.yview_scroll(-1 * (e.delta // 120), "units"))
        return canvas

    # ──────────────────────────────────────────────────────────────────────
    # File loading
    # ──────────────────────────────────────────────────────────────────────

    def _pick_file(self, var: tk.StringVar, filetypes):
        path = filedialog.askopenfilename(filetypes=filetypes)
        if path:
            var.set(path)

    # ──────────────────────────────────────────────────────────────────────
    # Main pipeline
    # ──────────────────────────────────────────────────────────────────────

    def _run(self):
        yal  = self.yal_path.get().strip()
        yalp = self.yalp_path.get().strip()
        txt  = self.txt_path.get().strip()

        if not yal and not yalp:
            messagebox.showwarning(
                "Sin archivos",
                "Carga al menos un archivo .yal o .yalp antes de ejecutar.",
            )
            return

        self._clear_all()
        errors: list = []
        log_buf = io.StringIO()
        tokens = []

        # Capture generator stdout into the Log tab
        old_stdout = sys.stdout
        sys.stdout = log_buf
        try:
            # 1. Generate lexer ──────────────────────────────────────────
            if yal:
                self._set_status("Generando lexer…")
                try:
                    from yalex.lexer_generator import LexerGenerator
                    self._dfa = LexerGenerator().generate_from_file(yal)
                except Exception as exc:
                    errors.append(f"[Error LexerGenerator] {exc}")
                    self._dfa = None

            # 2. Generate parser ─────────────────────────────────────────
            if yalp:
                self._set_status("Generando parser…")
                try:
                    from yapar.parser_generator import ParserGenerator
                    self._grammar, self._lr0_states, self._table = (
                        ParserGenerator().generate_from_file(yalp)
                    )
                except Exception as exc:
                    errors.append(f"[Error ParserGenerator] {exc}")
                    self._grammar = self._lr0_states = self._table = None

        finally:
            sys.stdout = old_stdout

        # 3. Tokenize input ──────────────────────────────────────────────
        if yal and txt:
            self._set_status("Tokenizando…")
            lex_path = os.path.join(_ROOT, "generated", "lexer.py")
            if os.path.exists(lex_path):
                try:
                    lex_mod = _load_module("gen_lexer", lex_path)
                    with open(txt, encoding="utf-8") as fh:
                        src = fh.read()
                    lexer = lex_mod.Lexer(src)
                    try:
                        tokens = lexer.tokenize()
                        self._display_tokens(tokens)
                    except lex_mod.LexerError as exc:
                        errors.append(f"[Error Léxico] {exc}")
                        tokens = []
                except Exception as exc:
                    errors.append(f"[Error al tokenizar] {exc}")
            else:
                errors.append("[Error] No se encontró generated/lexer.py — genera primero el lexer.")

        # 4. Parse ───────────────────────────────────────────────────────
        if yalp and tokens:
            self._set_status("Analizando sintácticamente…")
            par_path = os.path.join(_ROOT, "generated", "parser.py")
            if os.path.exists(par_path):
                try:
                    par_mod = _load_module("gen_parser", par_path)
                    p = par_mod.Parser()
                    try:
                        p.parse(tokens)
                    except par_mod.ParseError as exc:
                        errors.append(f"[Error Sintáctico] {exc}")
                    finally:
                        self._display_actions(p.actions_log)
                except Exception as exc:
                    errors.append(f"[Error al parsear] {exc}")
            else:
                errors.append("[Error] No se encontró generated/parser.py — genera primero el parser.")

        # 5. Display static outputs ──────────────────────────────────────
        self._display_errors(errors)
        self._display_log(log_buf.getvalue())
        self._display_tables()
        self._export_dot()

        # 6. Draw automata after the canvas has been laid out ────────────
        self.after(60, self._draw_automata)

        status = "Completado."
        if errors:
            status += f"  ⚠ {len(errors)} error(s)."
        self._set_status(status)

    # ──────────────────────────────────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────────────────────────────────

    def _clear_all(self):
        for w in (self._tok_text, self._act_text, self._err_text,
                  self._tbl_text, self._dot_text, self._log_text):
            self._write(w, "")
        self._afd_canvas.delete("all")
        self._lr0_canvas.delete("all")
        self._dfa = self._lr0_states = self._grammar = self._table = None

    def _set_status(self, msg: str):
        self._status_var.set(msg)
        self.update_idletasks()

    def _write(self, widget: scrolledtext.ScrolledText, content: str):
        widget.config(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert(tk.END, content)
        widget.config(state=tk.DISABLED)

    def _display_tokens(self, tokens):
        header = f"{'TIPO':<18} {'VALOR':<22} {'LÍN':>5} {'COL':>5}"
        sep    = "─" * len(header)
        lines  = [header, sep]
        for tok in tokens:
            lines.append(
                f"{tok.type:<18} {repr(tok.value):<22} {tok.line:>5} {tok.column:>5}"
            )
        self._write(self._tok_text, "\n".join(lines))

    def _display_actions(self, log: list):
        self._write(self._act_text, "\n".join(log) if log else "(Sin acciones registradas)")

    def _display_errors(self, errors: list):
        self._write(
            self._err_text,
            "\n".join(errors) if errors else "(Sin errores)",
        )

    def _display_log(self, log: str):
        self._write(self._log_text, log.strip() if log.strip() else "(Sin log)")

    def _display_tables(self):
        if self._grammar is None or self._table is None:
            return
        buf = io.StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            self._table.print_table(self._grammar)
        finally:
            sys.stdout = old
        self._write(self._tbl_text, buf.getvalue())

    def _export_dot(self):
        parts = []
        if self._dfa:
            parts.append("/* ═══════════════════ DFA ═══════════════════ */\n")
            parts.append(generate_dot_afd(self._dfa))
        if self._lr0_states:
            parts.append("\n\n/* ═══════════════════ LR(0) ════════════════ */\n")
            parts.append(generate_dot_lr0(self._lr0_states))
        self._write(
            self._dot_text,
            "\n".join(parts) if parts else "(Sin datos para exportar)",
        )

    def _draw_automata(self):
        if self._dfa:
            c = self._afd_canvas
            c.update_idletasks()
            draw_afd_on_canvas(
                c, self._dfa,
                width=max(c.winfo_width(), 900),
                height=max(c.winfo_height(), 600),
            )

        if self._lr0_states:
            c = self._lr0_canvas
            c.update_idletasks()
            draw_lr0_on_canvas(c, self._lr0_states)


# ──────────────────────────────────────────────────────────────────────────────
# Utility
# ──────────────────────────────────────────────────────────────────────────────

def _load_module(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
