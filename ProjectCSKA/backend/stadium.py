"""
VEB Arena seat grid generator.
Stadium is modeled as an elliptical donut (~29k seats).
Each seat has: grid coordinates (gx, gy), pixel position on preview canvas, sector label.
"""

import numpy as np
import json
from dataclasses import dataclass, asdict
from typing import List, Tuple

# Grid dimensions
GRID_W = 280
GRID_H = 180

# Outer ellipse radii (half-axes)
OUTER_A = 138   # half-width
OUTER_B = 88    # half-height

# Inner ellipse radii (field area to exclude)
INNER_A = 82
INNER_B = 52

# Preview canvas pixel size per seat
SEAT_PX = 4

@dataclass
class Seat:
    id: int
    gx: int          # grid column
    gy: int          # grid row
    cx: float        # normalized center x [0,1]
    cy: float        # normalized center y [0,1]
    sector: str      # C/S/K/A
    active: bool = True
    r: int = 220
    g: int = 220
    b: int = 220


def _sector_label(gx: int, gy: int) -> str:
    """
    4 sectors matching the CSKA acronym layout:
      A — top (north)   K — right (east)
      S — bottom (south) C — left (west)
    """
    cx = GRID_W / 2
    cy = GRID_H / 2
    dx = gx - cx
    dy = gy - cy
    angle = np.degrees(np.arctan2(dy, dx))  # -180..180, 0=right, -90=top

    if -135 <= angle < -45:
        return "A"   # top
    elif -45 <= angle < 45:
        return "K"   # right
    elif 45 <= angle < 135:
        return "S"   # bottom
    else:
        return "C"   # left  (135..180 and -180..-135)


def build_stadium() -> List[Seat]:
    """Build the full seat list for VEB Arena approximation."""
    seats = []
    seat_id = 0
    cx = GRID_W / 2
    cy = GRID_H / 2

    for gy in range(GRID_H):
        for gx in range(GRID_W):
            dx = (gx - cx) / OUTER_A
            dy = (gy - cy) / OUTER_B
            dist_outer = dx * dx + dy * dy

            dx_i = (gx - cx) / INNER_A
            dy_i = (gy - cy) / INNER_B
            dist_inner = dx_i * dx_i + dy_i * dy_i

            # Seat is in the "donut" zone
            if dist_outer <= 1.0 and dist_inner > 1.0:
                seat = Seat(
                    id=seat_id,
                    gx=gx,
                    gy=gy,
                    cx=gx / GRID_W,
                    cy=gy / GRID_H,
                    sector=_sector_label(gx, gy),
                )
                seats.append(seat)
                seat_id += 1

    return seats


def seats_to_grid(seats: List[Seat]) -> np.ndarray:
    """Return a (H, W, 3) RGB array for preview rendering."""
    grid = np.zeros((GRID_H, GRID_W, 3), dtype=np.uint8)
    for s in seats:
        if s.active:
            grid[s.gy, s.gx] = [s.r, s.g, s.b]
    return grid


def save_stadium_json(seats: List[Seat], path: str):
    data = [asdict(s) for s in seats]
    with open(path, "w") as f:
        json.dump(data, f)


def load_stadium_json(path: str) -> List[Seat]:
    with open(path) as f:
        data = json.load(f)
    return [Seat(**d) for d in data]


def get_sector_bounds() -> dict:
    """Return {sector: (x_min, y_min, x_max, y_max)} in grid coords."""
    cx, cy = GRID_W / 2, GRID_H / 2
    sectors = {}
    for gy in range(GRID_H):
        for gx in range(GRID_W):
            dx = (gx - cx) / OUTER_A
            dy = (gy - cy) / OUTER_B
            if dx*dx + dy*dy > 1.0:
                continue
            dx_i = (gx - cx) / INNER_A
            dy_i = (gy - cy) / INNER_B
            if dx_i*dx_i + dy_i*dy_i <= 1.0:
                continue
            s = _sector_label(gx, gy)
            if s not in sectors:
                sectors[s] = [gx, gy, gx, gy]
            else:
                sectors[s][0] = min(sectors[s][0], gx)
                sectors[s][1] = min(sectors[s][1], gy)
                sectors[s][2] = max(sectors[s][2], gx)
                sectors[s][3] = max(sectors[s][3], gy)
    return sectors


if __name__ == "__main__":
    seats = build_stadium()
    print(f"Total seats: {len(seats)}")
    save_stadium_json(seats, "../assets/stadium.json")
    print("Saved to assets/stadium.json")
