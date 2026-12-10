"""Pure-Python helpers that find where the real artwork sits inside a padded GIF/PNG canvas.

Kept free of Qt so it can be unit-tested. A pixel getter returns (alpha, r, g, b).
"""
from __future__ import annotations

from typing import Callable, Iterable

Pixel = tuple[int, int, int, int]
Box = tuple[float, float, float, float]            # normalised x, y, w, h  (0..1)
FULL: Box = (0.0, 0.0, 1.0, 1.0)

ALPHA_MIN = 110         # pixels need at least this alpha...
LUMA_MIN = 60           # ...and at least this brightness to count as "artwork" (ignores soft glow / haze)
TRIM = 0.004            # ignore the outermost 0.4 % of artwork pixels (stray sparkles / particles)
PAD = 0.03              # breathing room added around the detected box


def union_box(frames: Iterable[tuple[int, int, Callable[[int, int], Pixel]]]) -> Box:
    """Box of the strong artwork pixels over several frames, normalised and padded.
    Robust against faint glow and a few stray pixels. FULL when nothing useful is found."""
    cols: list[int] = []
    rows: list[int] = []
    for w, h, get in frames:
        if not cols:
            cols, rows = [0] * w, [0] * h
        elif len(cols) != w or len(rows) != h:
            continue
        for y in range(h):
            for x in range(w):
                a, r, g, b = get(x, y)
                if a > ALPHA_MIN and max(r, g, b) > LUMA_MIN:
                    cols[x] += 1
                    rows[y] += 1
    total = sum(cols)
    if total < 8:
        return FULL

    def span(counts: list[int]) -> tuple[float, float]:
        n = len(counts)
        cut = total * TRIM
        acc, lo = 0, 0
        for i, c in enumerate(counts):
            acc += c
            if acc > cut:
                lo = i
                break
        acc, hi = 0, n - 1
        for i in range(n - 1, -1, -1):
            acc += counts[i]
            if acc > cut:
                hi = i
                break
        return lo / n, (hi + 1) / n

    x0, x1 = span(cols)
    y0, y1 = span(rows)
    x0, y0 = max(0.0, x0 - PAD), max(0.0, y0 - PAD)
    x1, y1 = min(1.0, x1 + PAD), min(1.0, y1 + PAD)
    bw, bh = x1 - x0, y1 - y0
    if bw <= 0.02 or bh <= 0.02 or (bw > 0.97 and bh > 0.97):
        return FULL
    return (x0, y0, bw, bh)


def merge_boxes(boxes: Iterable[Box]) -> Box:
    boxes = list(boxes)
    if not boxes:
        return FULL
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return (x0, y0, x1 - x0, y1 - y0)


def zoom_layout(native: tuple[float, float], box: Box, bounds: tuple[float, float],
                max_side: float = 1100.0) -> tuple[float, float]:
    """Canvas size (w, h) so that the content box exactly fits `bounds` (aspect preserved)."""
    nw, nh = native
    bw, bh = bounds
    cw, ch = nw * box[2], nh * box[3]
    if cw <= 0 or ch <= 0 or bw <= 0 or bh <= 0:
        return (0.0, 0.0)
    s = min(bw / cw, bh / ch)
    w, h = nw * s, nh * s
    big = max(w, h)
    if big > max_side:                      # keep decoded frames reasonably small
        w, h = w * max_side / big, h * max_side / big
    return (w, h)
