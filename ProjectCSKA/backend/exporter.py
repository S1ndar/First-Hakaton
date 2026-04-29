"""
Export performance scenarios.
Outputs:
  - scenario.json  — frame-by-frame seat colors (for real display systems)
  - preview.gif    — animated GIF for preview
  - frames/        — individual PNG frames
"""

import json
import os
from typing import List, Tuple
from PIL import Image
import numpy as np

from stadium import Seat, GRID_W, GRID_H, seats_to_grid

Frame = List[Tuple[int, int, int, int]]


def frames_to_gif(seats: List[Seat], frames: List[Frame], path: str, fps: int = 10, seat_px: int = 4):
    """Render animation frames to GIF."""
    seat_index = {s.id: s for s in seats}
    pil_frames = []

    for frame_data in frames:
        # Apply frame colors to seat copies
        canvas = np.zeros((GRID_H * seat_px, GRID_W * seat_px, 3), dtype=np.uint8)
        for sid, r, g, b in frame_data:
            s = seat_index.get(sid)
            if s is None:
                continue
            x0 = s.gx * seat_px
            y0 = s.gy * seat_px
            canvas[y0:y0+seat_px, x0:x0+seat_px] = [r, g, b]
        pil_frames.append(Image.fromarray(canvas).convert("P", palette=Image.ADAPTIVE, dither=0))

    duration_ms = int(1000 / fps)
    pil_frames[0].save(
        path,
        save_all=True,
        append_images=pil_frames[1:],
        loop=0,
        duration=duration_ms,
        optimize=False,
    )


def frames_to_png_sequence(seats: List[Seat], frames: List[Frame], out_dir: str, seat_px: int = 4):
    """Save each frame as a PNG file."""
    os.makedirs(out_dir, exist_ok=True)
    seat_index = {s.id: s for s in seats}

    for i, frame_data in enumerate(frames):
        canvas = np.zeros((GRID_H * seat_px, GRID_W * seat_px, 3), dtype=np.uint8)
        for sid, r, g, b in frame_data:
            s = seat_index.get(sid)
            if s is None:
                continue
            x0 = s.gx * seat_px
            y0 = s.gy * seat_px
            canvas[y0:y0+seat_px, x0:x0+seat_px] = [r, g, b]
        Image.fromarray(canvas).save(os.path.join(out_dir, f"frame_{i:04d}.png"))


def frames_to_scenario_json(seats: List[Seat], frames: List[Frame], path: str, fps: int = 10):
    """
    Export scenario as JSON for real display systems.
    Format:
    {
      "fps": 10,
      "total_seats": 29000,
      "frames": [
        [ {"id": 1, "r": 220, "g": 0, "b": 0}, ... ],
        ...
      ]
    }
    """
    seat_map = {s.id: s for s in seats}
    scenario = {
        "fps": fps,
        "total_seats": len(seats),
        "seat_positions": [
            {"id": s.id, "gx": s.gx, "gy": s.gy, "sector": s.sector}
            for s in seats
        ],
        "frames": [
            [{"id": sid, "r": r, "g": g, "b": b} for sid, r, g, b in frame]
            for frame in frames
        ],
    }
    with open(path, "w") as f:
        json.dump(scenario, f)


def static_to_image(seats: List[Seat], seat_px: int = 4) -> Image.Image:
    """Render current seat colors to a preview PNG."""
    canvas = np.zeros((GRID_H * seat_px, GRID_W * seat_px, 3), dtype=np.uint8)
    for s in seats:
        if not s.active:
            continue
        x0 = s.gx * seat_px
        y0 = s.gy * seat_px
        canvas[y0:y0+seat_px, x0:x0+seat_px] = [s.r, s.g, s.b]
    return Image.fromarray(canvas)
