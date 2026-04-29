"""
CSKA Tifo Generator — FastAPI backend
"""

import os
import io
import copy
import json
import base64
import zipfile
from typing import Optional, List
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import numpy as np

from stadium import build_stadium, Seat, GRID_W, GRID_H, save_stadium_json, load_stadium_json
from renderer import image_to_seats, prompt_to_gradient_image, render_to_image, apply_brightness, apply_sector_mask
from animator import PATTERNS, PATTERN_DEFAULTS, wave_lr, flash, cascade, ripple, color_cycle
from exporter import frames_to_gif, frames_to_scenario_json, static_to_image, frames_to_png_sequence

app = FastAPI(title="CSKA Tifo Generator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")
EXPORTS_DIR = os.path.join(os.path.dirname(__file__), "..", "exports")
STADIUM_JSON = os.path.join(ASSETS_DIR, "stadium.json")
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

os.makedirs(ASSETS_DIR, exist_ok=True)
os.makedirs(EXPORTS_DIR, exist_ok=True)

# ── Load or build stadium on startup ─────────────────────────────────────────
_seats: List[Seat] = []

@app.on_event("startup")
def startup():
    global _seats
    if os.path.exists(STADIUM_JSON):
        _seats = load_stadium_json(STADIUM_JSON)
    else:
        _seats = build_stadium()
        save_stadium_json(_seats, STADIUM_JSON)
    print(f"Stadium loaded: {len(_seats)} seats")


def _get_seats() -> List[Seat]:
    return copy.deepcopy(_seats)


def _pil_to_b64(img: Image.Image, fmt="PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode()


# ── API endpoints ─────────────────────────────────────────────────────────────

@app.get("/api/stadium")
def get_stadium_info():
    """Return stadium metadata and sector list."""
    sectors = {}
    for s in _seats:
        sectors[s.sector] = sectors.get(s.sector, 0) + 1
    return {
        "total_seats": len(_seats),
        "grid_w": GRID_W,
        "grid_h": GRID_H,
        "sectors": sectors,
    }


@app.post("/api/generate/static")
async def generate_static(
    prompt: str = Form(""),
    active_sectors: str = Form("C,S,K,A"),
    brightness: float = Form(1.0),
    image: Optional[UploadFile] = File(None),
):
    """
    Generate a static frame from an uploaded image or a text prompt.
    Returns base64-encoded preview PNG + per-seat color data.
    """
    seats = _get_seats()

    if image and image.filename:
        raw = await image.read()
        pil_img = Image.open(io.BytesIO(raw))
    else:
        if not prompt.strip():
            prompt = "CSKA"
        pil_img = prompt_to_gradient_image(prompt)

    sectors_list = [s.strip() for s in active_sectors.split(",") if s.strip()]
    seats = apply_sector_mask(seats, sectors_list)
    seats = image_to_seats(seats, pil_img)
    seats = apply_brightness(seats, brightness)

    preview = render_to_image(seats, seat_px=4)
    preview_b64 = _pil_to_b64(preview)

    # Save preview PNG
    preview_path = os.path.join(EXPORTS_DIR, "preview_static.png")
    preview.save(preview_path)

    # Compact frame data for frontend
    frame_data = [
        {"id": s.id, "gx": s.gx, "gy": s.gy, "r": s.r, "g": s.g, "b": s.b, "active": s.active}
        for s in seats
    ]

    return JSONResponse({
        "preview_b64": preview_b64,
        "seat_count": sum(1 for s in seats if s.active),
        "frame_data": frame_data,
    })


@app.post("/api/generate/animation")
async def generate_animation(
    prompt: str = Form(""),
    pattern: str = Form("wave_lr"),
    color_r: int = Form(220),
    color_g: int = Form(0),
    color_b: int = Form(0),
    active_sectors: str = Form("C,S,K,A"),
    brightness: float = Form(1.0),
    fps: int = Form(10),
    image: Optional[UploadFile] = File(None),
):
    """
    Generate an animation sequence. Returns GIF as base64 + JSON scenario path.
    """
    if pattern not in PATTERNS:
        raise HTTPException(400, f"Unknown pattern: {pattern}. Choose: {list(PATTERNS.keys())}")

    seats = _get_seats()

    if image and image.filename:
        raw = await image.read()
        pil_img = Image.open(io.BytesIO(raw))
    else:
        pil_img = prompt_to_gradient_image(prompt or "CSKA")

    sectors_list = [s.strip() for s in active_sectors.split(",") if s.strip()]
    seats = apply_sector_mask(seats, sectors_list)
    seats = image_to_seats(seats, pil_img)
    seats = apply_brightness(seats, brightness)

    color = (color_r, color_g, color_b)

    # Build animation frames
    if pattern == "wave_lr":
        frames = wave_lr(seats, color)
    elif pattern == "flash":
        frames = flash(seats, color)
    elif pattern == "cascade":
        frames = cascade(seats, color)
    elif pattern == "ripple":
        frames = ripple(seats, color)
    elif pattern == "color_cycle":
        colors = [
            (220, 0, 0),
            (255, 255, 255),
            (0, 52, 153),
        ]
        frames = color_cycle(seats, colors)
    else:
        frames = wave_lr(seats, color)

    gif_path = os.path.join(EXPORTS_DIR, "animation.gif")
    scenario_path = os.path.join(EXPORTS_DIR, "scenario.json")

    frames_to_gif(seats, frames, gif_path, fps=fps)
    frames_to_scenario_json(seats, frames, scenario_path, fps=fps)

    with open(gif_path, "rb") as f:
        gif_b64 = base64.b64encode(f.read()).decode()

    return JSONResponse({
        "gif_b64": gif_b64,
        "n_frames": len(frames),
        "fps": fps,
        "duration_sec": len(frames) / fps,
        "scenario_url": "/api/export/scenario",
    })


@app.get("/api/export/scenario")
def export_scenario():
    """Download the last generated scenario.json."""
    path = os.path.join(EXPORTS_DIR, "scenario.json")
    if not os.path.exists(path):
        raise HTTPException(404, "No scenario generated yet")
    return FileResponse(path, filename="cska_tifo_scenario.json", media_type="application/json")


@app.get("/api/export/gif")
def export_gif():
    """Download the last generated GIF."""
    path = os.path.join(EXPORTS_DIR, "animation.gif")
    if not os.path.exists(path):
        raise HTTPException(404, "No animation generated yet")
    return FileResponse(path, filename="cska_tifo.gif", media_type="image/gif")


@app.get("/api/export/zip")
def export_zip():
    """Download ZIP with GIF + scenario.json."""
    gif_p = os.path.join(EXPORTS_DIR, "animation.gif")
    json_p = os.path.join(EXPORTS_DIR, "scenario.json")
    preview_p = os.path.join(EXPORTS_DIR, "preview_static.png")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if os.path.exists(gif_p):
            zf.write(gif_p, "cska_tifo.gif")
        if os.path.exists(json_p):
            zf.write(json_p, "scenario.json")
        if os.path.exists(preview_p):
            zf.write(preview_p, "preview_static.png")
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=cska_tifo_export.zip"},
    )


@app.get("/api/patterns")
def list_patterns():
    return {"patterns": list(PATTERNS.keys())}


# ── Serve frontend ────────────────────────────────────────────────────────────
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
