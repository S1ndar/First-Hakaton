"""
Maps an input image onto the stadium seat grid.
Each seat picks its color from the corresponding pixel in the resized image.
"""

import numpy as np
from PIL import Image
from typing import List
from stadium import Seat, GRID_W, GRID_H


def image_to_seats(seats: List[Seat], image: Image.Image) -> List[Seat]:
    """Resize image to grid dimensions and assign each seat its pixel color."""
    img = image.convert("RGB").resize((GRID_W, GRID_H), Image.LANCZOS)
    arr = np.array(img)

    for seat in seats:
        r, g, b = arr[seat.gy, seat.gx]
        seat.r = int(r)
        seat.g = int(g)
        seat.b = int(b)

    return seats


def apply_brightness(seats: List[Seat], factor: float) -> List[Seat]:
    """Scale all seat colors by factor (0.0–2.0)."""
    for s in seats:
        s.r = min(255, int(s.r * factor))
        s.g = min(255, int(s.g * factor))
        s.b = min(255, int(s.b * factor))
    return seats


def apply_sector_mask(seats: List[Seat], active_sectors: List[str]) -> List[Seat]:
    """Deactivate seats not in active_sectors list."""
    for s in seats:
        s.active = s.sector in active_sectors
    return seats


def render_to_image(seats: List[Seat], seat_px: int = 4) -> Image.Image:
    """Render the seat grid as a PIL image for preview."""
    canvas_w = GRID_W * seat_px
    canvas_h = GRID_H * seat_px
    canvas = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)

    for s in seats:
        if not s.active:
            continue
        x0 = s.gx * seat_px
        y0 = s.gy * seat_px
        canvas[y0:y0+seat_px, x0:x0+seat_px] = [s.r, s.g, s.b]

    return Image.fromarray(canvas)


def text_to_color_map(text: str) -> tuple:
    """
    Simple deterministic text → base RGB color (no external AI needed).
    Used when user types a prompt without uploading an image.
    """
    import hashlib
    h = hashlib.md5(text.encode()).hexdigest()
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return r, g, b


def prompt_to_gradient_image(prompt: str) -> Image.Image:
    """
    Generate a simple gradient image from text prompt (no AI).
    Uses the prompt hash to pick base colors and builds a radial gradient.
    """
    r1, g1, b1 = text_to_color_map(prompt)
    r2, g2, b2 = text_to_color_map(prompt[::-1])

    arr = np.zeros((GRID_H, GRID_W, 3), dtype=np.uint8)
    cx, cy = GRID_W / 2, GRID_H / 2

    for y in range(GRID_H):
        for x in range(GRID_W):
            t = np.sqrt(((x - cx) / (GRID_W / 2))**2 + ((y - cy) / (GRID_H / 2))**2)
            t = min(1.0, t)
            arr[y, x] = [
                int(r1 * (1 - t) + r2 * t),
                int(g1 * (1 - t) + g2 * t),
                int(b1 * (1 - t) + b2 * t),
            ]

    return Image.fromarray(arr)
