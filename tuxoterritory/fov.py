"""Field-of-view (recursive shadowcasting) and Bresenham line-of-sight."""
from __future__ import annotations

import math
from typing import Callable

# 8 octant multipliers for shadowcasting
_MULT = [
    [1, 0, 0, -1, -1, 0, 0, 1],
    [0, 1, -1, 0, 0, -1, 1, 0],
    [0, 1, 1, 0, 0, -1, -1, 0],
    [1, 0, 0, 1, -1, 0, 0, -1],
]


def compute_fov(
    width: int,
    height: int,
    ox: int,
    oy: int,
    radius: int,
    is_opaque_fn: Callable[[int, int], bool],
) -> set[tuple[int, int]]:
    """Return set of visible (x, y) tiles from (ox, oy) within radius."""
    visible: set[tuple[int, int]] = set()
    if 0 <= ox < width and 0 <= oy < height:
        visible.add((ox, oy))

    r2 = radius * radius

    def cast_light(
        row: int,
        start_slope: float,
        end_slope: float,
        xx: int,
        xy: int,
        yx: int,
        yy: int,
    ) -> None:
        if start_slope < end_slope:
            return
        next_start = start_slope
        for j in range(row, radius + 1):
            dx = -j - 1
            dy = -j
            blocked = False
            while dx <= 0:
                dx += 1
                mx = ox + dx * xx + dy * xy
                my = oy + dx * yx + dy * yy
                l_slope = (dx - 0.5) / (dy + 0.5)
                r_slope = (dx + 0.5) / (dy - 0.5)
                if start_slope < r_slope:
                    continue
                if end_slope > l_slope:
                    break
                if dx * dx + dy * dy <= r2 and 0 <= mx < width and 0 <= my < height:
                    visible.add((mx, my))
                opaque = not (0 <= mx < width and 0 <= my < height) or is_opaque_fn(mx, my)
                if blocked:
                    if opaque:
                        next_start = r_slope
                    else:
                        blocked = False
                        start_slope = next_start
                else:
                    if opaque and j < radius:
                        blocked = True
                        cast_light(j + 1, start_slope, l_slope, xx, xy, yx, yy)
                        next_start = r_slope
            if blocked:
                break

    for octant in range(8):
        cast_light(
            1,
            1.0,
            0.0,
            _MULT[0][octant],
            _MULT[1][octant],
            _MULT[2][octant],
            _MULT[3][octant],
        )
    return visible


def bresenham_line(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Return list of grid points from (x0, y0) to (x1, y1) inclusive."""
    points: list[tuple[int, int]] = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = x0, y0
    while True:
        points.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy
    return points


def has_line_of_sight(
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    blocks_fn: Callable[[int, int], bool],
) -> bool:
    """Return True if no tile strictly between (x0, y0) and (x1, y1) blocks."""
    line = bresenham_line(x0, y0, x1, y1)
    for tx, ty in line[1:-1]:
        if blocks_fn(tx, ty):
            return False
    return True


def tile_distance(x0: int, y0: int, x1: int, y1: int) -> float:
    return math.hypot(x1 - x0, y1 - y0)
