"""
DFA visualization: Graphviz DOT string generation and Tkinter canvas drawing.
No external automata or graph-layout libraries are used.
"""

import math
import tkinter as tk


# ──────────────────────────────────────────────────────────────────────────────
# DOT export
# ──────────────────────────────────────────────────────────────────────────────

def generate_dot_afd(dfa):
    """Return a Graphviz DOT string for *dfa* (DFA object from afn2afd.py)."""
    lines = [
        "digraph DFA {",
        "  rankdir=LR;",
        '  node [fontname="Courier" fontsize=10];',
        '  edge [fontname="Courier" fontsize=8];',
        "  __start [shape=none label=\"\"];",
        f"  __start -> {dfa.start_state.id};",
    ]

    for state in sorted(dfa.states, key=lambda s: s.id):
        shape = "doublecircle" if state.is_final else "circle"
        if state.is_final and state.token_name:
            label = f"{state.id}\\n[{state.token_name}]"
        else:
            label = str(state.id)
        extras = ""
        if state.id == dfa.start_state.id:
            extras = ' style=filled fillcolor=lightblue'
        lines.append(f'  {state.id} [shape={shape} label="{label}"{extras}];')

    # Group transition labels by (src_id, dst_id)
    edge_labels: dict = {}
    for state in dfa.states:
        for sym, tgt in state.transitions.items():
            key = (state.id, tgt.id)
            edge_labels.setdefault(key, []).append(_esc(sym))

    for (src, dst), syms in sorted(edge_labels.items()):
        label = ", ".join(sorted(syms))
        lines.append(f'  {src} -> {dst} [label="{label}"];')

    lines.append("}")
    return "\n".join(lines)


def _esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


# ──────────────────────────────────────────────────────────────────────────────
# Tkinter canvas drawing
# ──────────────────────────────────────────────────────────────────────────────

_R = 26                         # state circle radius
_FONT_STATE = ("Courier", 9, "bold")
_FONT_TOKEN = ("Courier", 6)
_FONT_EDGE  = ("Courier", 7)
_FONT_EMPTY = ("Courier", 12)


def draw_afd_on_canvas(canvas: tk.Canvas, dfa, width: int = 900, height: int = 600):
    """
    Draw *dfa* on *canvas* using a circular layout.

    - States are circles; final states have a double ring.
    - Transitions are curved arrows with grouped labels.
    - Self-loops arc above the state.
    - The start state has an incoming 'inicio' arrow.
    """
    canvas.delete("all")

    if dfa is None or not dfa.states:
        canvas.create_text(
            width // 2, height // 2,
            text="Sin DFA cargado", font=_FONT_EMPTY, fill="#999",
        )
        return

    states = sorted(dfa.states, key=lambda s: s.id)
    n = len(states)

    # Radius of the layout circle — scales with state count so circles don't overlap
    r_layout = max(
        min(width, height) * 0.40,
        n * (_R * 2 + 14) / (2 * math.pi),
    )
    cx = r_layout + _R + 50
    cy = r_layout + _R + 50

    # State positions (evenly spaced on a circle, starting at top)
    pos: dict[int, tuple] = {}
    for i, state in enumerate(states):
        angle = 2 * math.pi * i / n - math.pi / 2
        pos[state.id] = (
            cx + r_layout * math.cos(angle),
            cy + r_layout * math.sin(angle),
        )

    # Update scroll region to encompass the whole drawing
    cw = int(cx * 2 + _R + 50)
    ch = int(cy * 2 + _R + 50)
    canvas.config(scrollregion=(0, 0, cw, ch))

    # ── Collect and group transition labels ──────────────────────────────
    edge_map: dict = {}
    for state in states:
        for sym, tgt in state.transitions.items():
            edge_map.setdefault((state.id, tgt.id), []).append(sym)

    # ── Draw edges ───────────────────────────────────────────────────────
    drawn: set = set()
    for (src_id, dst_id), syms in edge_map.items():
        label = ",".join(sorted(syms))
        sx, sy = pos[src_id]
        dx, dy = pos[dst_id]
        is_self = src_id == dst_id
        # Offset bidirectional arrows so they don't overlap
        has_reverse = (dst_id, src_id) in edge_map and (dst_id, src_id) not in drawn
        offset = 16 if (has_reverse and not is_self) else 0
        _draw_arrow(canvas, sx, sy, dx, dy, label, offset=offset, self_loop=is_self)
        drawn.add((src_id, dst_id))

    # ── Start arrow ──────────────────────────────────────────────────────
    start = dfa.start_state
    sx, sy = pos[start.id]
    idx = next(i for i, s in enumerate(states) if s.id == start.id)
    angle = 2 * math.pi * idx / n - math.pi / 2
    ax = sx - (_R + 55) * math.cos(angle)
    ay = sy - (_R + 55) * math.sin(angle)
    ex = sx - _R * math.cos(angle)
    ey = sy - _R * math.sin(angle)
    canvas.create_line(ax, ay, ex, ey, arrow=tk.LAST, fill="#2c3e50", width=2)
    canvas.create_text(
        ax - math.cos(angle) * 20, ay - math.sin(angle) * 20,
        text="inicio", font=_FONT_EDGE, fill="#2c3e50",
    )

    # ── Draw state circles ───────────────────────────────────────────────
    for state in states:
        x, y = pos[state.id]
        if state.is_final:
            fill, outline = "#d5f5e3", "#1d8348"
        elif state.id == start.id:
            fill, outline = "#d6eaf8", "#1a5276"
        else:
            fill, outline = "#fdfefe", "#5d6d7e"

        if state.is_final:
            canvas.create_oval(
                x - _R - 5, y - _R - 5, x + _R + 5, y + _R + 5,
                outline=outline, width=2,
            )

        canvas.create_oval(
            x - _R, y - _R, x + _R, y + _R,
            fill=fill, outline=outline, width=2,
        )

        label_y = y - 6 if (state.is_final and state.token_name) else y
        canvas.create_text(x, label_y, text=str(state.id),
                           font=_FONT_STATE, fill="#212529")

        if state.is_final and state.token_name:
            canvas.create_text(x, y + 9, text=state.token_name,
                               font=_FONT_TOKEN, fill=outline)


def _draw_arrow(canvas, sx, sy, dx, dy, label, offset=0, self_loop=False):
    """Draw a curved arrow from (sx, sy) to (dx, dy) with *label*."""
    if self_loop:
        lx1, lx2 = sx - 18, sx + 18
        ly_top = sy - _R - 44
        ly_bot = sy - _R + 4
        canvas.create_arc(
            lx1, ly_top, lx2, ly_bot,
            start=20, extent=310, style=tk.ARC,
            outline="#666", width=1.5,
        )
        canvas.create_text(sx, ly_top - 8, text=label, font=_FONT_EDGE, fill="#333")
        return

    ddx, ddy = dx - sx, dy - sy
    d = math.hypot(ddx, ddy)
    if d < 1:
        return
    ux, uy = ddx / d, ddy / d
    px, py = -uy, ux   # perpendicular unit vector

    # Arrow endpoints on circle boundaries, shifted by offset
    x1 = sx + ux * _R + px * offset
    y1 = sy + uy * _R + py * offset
    x2 = dx - ux * _R + px * offset
    y2 = dy - uy * _R + py * offset

    # Bend the arrow outward from the chord midpoint
    curv = 18 + abs(offset)
    mx = (x1 + x2) / 2 + px * curv
    my = (y1 + y2) / 2 + py * curv

    canvas.create_line(
        x1, y1, mx, my, x2, y2,
        arrow=tk.LAST, fill="#555", width=1.5, smooth=True,
    )
    canvas.create_text(
        mx + px * 9, my + py * 9,
        text=label, font=_FONT_EDGE, fill="#333",
    )
