"""
LR(0) automaton visualization: Graphviz DOT string generation and
Tkinter canvas drawing.  No external graph-layout libraries are used.
"""

import math
import tkinter as tk


# ──────────────────────────────────────────────────────────────────────────────
# DOT export
# ──────────────────────────────────────────────────────────────────────────────

def generate_dot_lr0(states):
    """Return a Graphviz DOT string for the LR(0) automaton."""
    lines = [
        "digraph LR0 {",
        "  rankdir=LR;",
        '  node [shape=box fontname="Courier" fontsize=9];',
        '  edge [fontname="Courier" fontsize=8];',
    ]

    for state in sorted(states, key=lambda s: s.id):
        items_str = "\\n".join(str(item) for item in sorted(state.items, key=str))
        label = f"I{state.id}\\n{items_str}"
        fill = ' style=filled fillcolor=lightblue' if state.id == 0 else ""
        lines.append(f'  I{state.id} [label="{label}"{fill}];')

    for state in sorted(states, key=lambda s: s.id):
        for sym, tgt in sorted(state.transitions.items()):
            lines.append(f'  I{state.id} -> I{tgt.id} [label="{sym}"];')

    lines.append("}")
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────────────
# Tkinter canvas drawing
# ──────────────────────────────────────────────────────────────────────────────

_COLS     = 4      # states per row
_BOX_W    = 230    # box width in pixels
_H_GAP    = 90     # horizontal gap between boxes
_V_GAP    = 70     # vertical gap between rows
_PAD_X    = 20     # left/top margin
_PAD_Y    = 20
_LINE_H   = 14     # pixels per item line
_TITLE_H  = 24     # height reserved for "Estado N" title
_DIVIDER  = 4      # extra px below divider line

_FONT_TITLE = ("Courier", 9, "bold")
_FONT_ITEM  = ("Courier", 8)
_FONT_EDGE  = ("Courier", 7)
_FONT_EMPTY = ("Courier", 12)


def draw_lr0_on_canvas(canvas: tk.Canvas, states):
    """
    Draw the LR(0) automaton on *canvas*.

    States are laid out in a grid (_COLS per row).  Each state is
    rendered as a rectangle containing its LR(0) items.  Transitions
    are drawn as curved arrows between boxes.
    """
    canvas.delete("all")

    if not states:
        canvas.create_text(
            300, 200, text="Sin estados LR(0)", font=_FONT_EMPTY, fill="#999",
        )
        return

    states_sorted = sorted(states, key=lambda s: s.id)

    # ── Compute box heights (variable, depends on item count) ────────────
    def box_height(state):
        return _TITLE_H + _DIVIDER + max(1, len(state.items)) * _LINE_H + 8

    heights = {s.id: box_height(s) for s in states_sorted}

    # ── Compute per-row max height, then assign y positions ─────────────
    row_count = (len(states_sorted) + _COLS - 1) // _COLS
    row_max_h = [0] * row_count
    for i, state in enumerate(states_sorted):
        row = i // _COLS
        row_max_h[row] = max(row_max_h[row], heights[state.id])

    row_y = [_PAD_Y]
    for r in range(1, row_count):
        row_y.append(row_y[-1] + row_max_h[r - 1] + _V_GAP)

    # ── Assign (x, y) top-left corner for each state ────────────────────
    pos: dict[int, tuple] = {}
    for i, state in enumerate(states_sorted):
        col = i % _COLS
        row = i // _COLS
        x = _PAD_X + col * (_BOX_W + _H_GAP)
        y = row_y[row]
        pos[state.id] = (x, y)

    # Update scroll region
    max_x = _PAD_X + _COLS * (_BOX_W + _H_GAP)
    max_y = row_y[-1] + row_max_h[-1] + _PAD_Y
    canvas.config(scrollregion=(0, 0, max_x, max_y))

    # ── Draw transitions ────────────────────────────────────────────────
    for state in states_sorted:
        for sym, tgt in state.transitions.items():
            sx, sy = pos[state.id]
            dx, dy = pos[tgt.id]
            _draw_box_arrow(
                canvas,
                sx, sy, _BOX_W, heights[state.id],
                dx, dy, _BOX_W, heights[tgt.id],
                sym,
            )

    # ── Draw state boxes ────────────────────────────────────────────────
    for state in states_sorted:
        x, y = pos[state.id]
        h = heights[state.id]
        fill = "#d6eaf8" if state.id == 0 else "#fdfefe"

        canvas.create_rectangle(
            x, y, x + _BOX_W, y + h,
            fill=fill, outline="#2c3e50", width=2,
        )

        # Title
        canvas.create_text(
            x + _BOX_W // 2, y + _TITLE_H // 2,
            text=f"Estado {state.id}",
            font=_FONT_TITLE, fill="#1a5276",
        )

        # Divider line
        canvas.create_line(x + 1, y + _TITLE_H, x + _BOX_W - 1, y + _TITLE_H,
                           fill="#2c3e50")

        # Items
        for j, item in enumerate(sorted(state.items, key=str)):
            canvas.create_text(
                x + 6,
                y + _TITLE_H + _DIVIDER + j * _LINE_H + _LINE_H // 2,
                text=str(item),
                font=_FONT_ITEM, fill="#212529", anchor="w",
            )


# ──────────────────────────────────────────────────────────────────────────────
# Arrow helpers
# ──────────────────────────────────────────────────────────────────────────────

def _box_center(x, y, w, h):
    return x + w / 2, y + h / 2


def _rect_edge(cx, cy, hw, hh, ux, uy):
    """
    Return the point where the ray from (cx, cy) in direction (ux, uy)
    exits the axis-aligned rectangle with half-extents (hw, hh).
    """
    if abs(ux) < 1e-9:
        return cx, cy + math.copysign(hh, uy)
    if abs(uy) < 1e-9:
        return cx + math.copysign(hw, ux), cy
    tx = hw / abs(ux)
    ty = hh / abs(uy)
    t = min(tx, ty)
    return cx + ux * t, cy + uy * t


def _draw_box_arrow(canvas, sx, sy, sw, sh, dx, dy, dw, dh, label):
    """Draw a labelled arrow from the edge of the source box to the target box."""
    scx, scy = _box_center(sx, sy, sw, sh)
    dcx, dcy = _box_center(dx, dy, dw, dh)

    ddx = dcx - scx
    ddy = dcy - scy
    d = math.hypot(ddx, ddy)
    if d < 1:
        return
    ux, uy = ddx / d, ddy / d

    # Exit/entry points on box edges
    ex, ey   = _rect_edge(scx, scy, sw / 2, sh / 2, ux, uy)
    enx, eny = _rect_edge(dcx, dcy, dw / 2, dh / 2, -ux, -uy)

    # Small perpendicular nudge so parallel edges don't overlap
    px, py = -uy * 6, ux * 6
    mx = (ex + enx) / 2 + px
    my = (ey + eny) / 2 + py

    canvas.create_line(
        ex + px, ey + py,
        mx, my,
        enx + px, eny + py,
        arrow=tk.LAST, fill="#555", width=1.5, smooth=True,
    )
    canvas.create_text(
        mx + px * 1.4, my + py * 1.4,
        text=label, font=_FONT_EDGE, fill="#c0392b",
    )
