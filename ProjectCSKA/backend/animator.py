"""
Animation pattern generators for stadium seat displays.
Each pattern returns a list of frames, where each frame is a list of (id, r, g, b) tuples.
"""

import numpy as np
import copy
from typing import List, Tuple
from stadium import Seat, GRID_W, GRID_H

Frame = List[Tuple[int, int, int, int]]   # [(seat_id, r, g, b), ...]


def _blank_frame(seats: List[Seat]) -> Frame:
    return [(s.id, 0, 0, 0) for s in seats]


def _base_frame(seats: List[Seat]) -> Frame:
    return [(s.id, s.r, s.g, s.b) for s in seats if s.active]


# ── Wave (left → right sweep) ─────────────────────────────────────────────────
def wave_lr(seats: List[Seat], color: Tuple[int,int,int], n_frames: int = 30) -> List[Frame]:
    """A color wave sweeps left-to-right across the stadium."""
    frames = []
    wave_width = GRID_W // 6

    for f in range(n_frames):
        wave_center = (f / n_frames) * (GRID_W + wave_width) - wave_width // 2
        frame = []
        for s in seats:
            if not s.active:
                continue
            dist = abs(s.gx - wave_center)
            if dist < wave_width / 2:
                intensity = 1.0 - (dist / (wave_width / 2))
                r = int(s.r * (1 - intensity) + color[0] * intensity)
                g = int(s.g * (1 - intensity) + color[1] * intensity)
                b = int(s.b * (1 - intensity) + color[2] * intensity)
            else:
                r, g, b = s.r, s.g, s.b
            frame.append((s.id, r, g, b))
        frames.append(frame)

    return frames


# ── Flash (global blink) ──────────────────────────────────────────────────────
def flash(seats: List[Seat], color: Tuple[int,int,int], n_flashes: int = 3, fps: int = 10) -> List[Frame]:
    """Entire stadium flashes a color N times."""
    frames = []
    base = _base_frame(seats)
    flash_frame = [(s.id, *color) for s in seats if s.active]

    for _ in range(n_flashes):
        frames.extend([flash_frame, base, base])

    return frames


# ── Cascade (sector by sector reveal) ────────────────────────────────────────
SECTOR_ORDER = ["C", "S", "K", "A"]

def cascade(seats: List[Seat], color: Tuple[int,int,int], frames_per_sector: int = 4) -> List[Frame]:
    """Sectors light up one by one in clockwise order."""
    frames = []
    lit_sectors = set()

    seat_map = {s.id: s for s in seats}

    for sector in SECTOR_ORDER:
        lit_sectors.add(sector)
        for _ in range(frames_per_sector):
            frame = []
            for s in seats:
                if not s.active:
                    continue
                if s.sector in lit_sectors:
                    frame.append((s.id, *color))
                else:
                    frame.append((s.id, s.r // 4, s.g // 4, s.b // 4))
            frames.append(frame)

    # Hold final frame
    for _ in range(8):
        frames.append(frames[-1])

    return frames


# ── Ripple (expanding ring from center) ──────────────────────────────────────
def ripple(seats: List[Seat], color: Tuple[int,int,int], n_frames: int = 30) -> List[Frame]:
    """A ring expands outward from center."""
    cx, cy = GRID_W / 2, GRID_H / 2
    max_dist = np.sqrt(cx**2 + cy**2)
    ring_width = max_dist / 8
    frames = []

    for f in range(n_frames):
        ring_r = (f / n_frames) * (max_dist + ring_width)
        frame = []
        for s in seats:
            if not s.active:
                continue
            dist = np.sqrt((s.gx - cx)**2 + (s.gy - cy)**2)
            d = abs(dist - ring_r)
            if d < ring_width:
                intensity = 1.0 - (d / ring_width)
                r = int(s.r * (1 - intensity) + color[0] * intensity)
                g = int(s.g * (1 - intensity) + color[1] * intensity)
                b = int(s.b * (1 - intensity) + color[2] * intensity)
            else:
                r, g, b = s.r // 3, s.g // 3, s.b // 3
            frame.append((s.id, r, g, b))
        frames.append(frame)

    return frames


# ── Color cycle ────────────────────────────────────────────────────────────────
def color_cycle(seats: List[Seat], colors: List[Tuple[int,int,int]], frames_per_color: int = 8) -> List[Frame]:
    """Stadium cycles through a list of colors."""
    frames = []
    for color in colors:
        for _ in range(frames_per_color):
            frame = [(s.id, *color) for s in seats if s.active]
            frames.append(frame)
    return frames


# ── Registry ──────────────────────────────────────────────────────────────────
PATTERNS = {
    "wave_lr": wave_lr,
    "flash": flash,
    "cascade": cascade,
    "ripple": ripple,
    "color_cycle": color_cycle,
}

PATTERN_DEFAULTS = {
    "wave_lr":    {"n_frames": 30},
    "flash":      {"n_flashes": 3},
    "cascade":    {"frames_per_sector": 4},
    "ripple":     {"n_frames": 30},
    "color_cycle": {"colors": [(220, 0, 0), (255, 255, 255), (0, 0, 150)], "frames_per_color": 8},
}
