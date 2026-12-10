"""Deterministic 80x80 Pokemon Showdown sprite post-processor."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .validator import validate_showdown_avatar


def _flood_fill_border_bg(rgba: np.ndarray, tolerance: int) -> np.ndarray:
    """Make border-connected background pixels transparent when input has no alpha."""
    h, w, _ = rgba.shape
    rgb = rgba[:, :, :3].astype(np.int16)

    corners = np.array(
        [rgb[0, 0], rgb[0, w - 1], rgb[h - 1, 0], rgb[h - 1, w - 1]], dtype=np.int16
    )
    # Use corner (0,0) if corners agree roughly; fallback to median corner RGB.
    bg_rgb = np.median(corners, axis=0)

    visited = np.zeros((h, w), dtype=bool)
    mask = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    def try_push(y: int, x: int) -> None:
        if visited[y, x]:
            return
        visited[y, x] = True
        diff = np.max(np.abs(rgb[y, x] - bg_rgb))
        if diff <= tolerance and rgba[y, x, 3] > 0:
            mask[y, x] = True
            q.append((y, x))

    for x in range(w):
        try_push(0, x)
        try_push(h - 1, x)
    for y in range(h):
        try_push(y, 0)
        try_push(y, w - 1)

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w:
                try_push(ny, nx)

    out = rgba.copy()
    out[mask, 3] = 0
    return out


def _clean_binary_alpha(rgba: np.ndarray, alpha_threshold: int) -> np.ndarray:
    """Force binary alpha (0 or 255) and strip isolated 1px speckles."""
    out = rgba.copy()
    opaque = out[:, :, 3] >= alpha_threshold
    out[:, :, 3] = np.where(opaque, 255, 0).astype(np.uint8)
    out[~opaque, :3] = 0

    # Remove isolated single pixels with zero 4-connected neighbors.
    h, w = opaque.shape
    if h >= 3 and w >= 3:
        up = np.zeros_like(opaque)
        down = np.zeros_like(opaque)
        left = np.zeros_like(opaque)
        right = np.zeros_like(opaque)
        up[1:, :] = opaque[:-1, :]
        down[:-1, :] = opaque[1:, :]
        left[:, 1:] = opaque[:, :-1]
        right[:, :-1] = opaque[:, 1:]
        isolated = opaque & ~(up | down | left | right)
        out[isolated] = (0, 0, 0, 0)
    return out


def _fit_to_80x80(
    rgba: np.ndarray,
    target_max_w: int = 72,
    target_max_h: int = 74,
    bottom_pad: int = 1,
    flip_horizontal: bool = False,
) -> Image.Image:
    """Tightly crop character, scale nearest-neighbor to Showdown proportions, center in 80x80."""
    ys, xs = np.where(rgba[:, :, 3] > 0)
    if len(xs) == 0:
        raise ValueError("No opaque foreground pixels found after background removal.")

    crop = Image.fromarray(
        rgba[int(ys.min()) : int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1],
        mode="RGBA",
    )
    if flip_horizontal:
        crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    cw, ch = crop.size
    scale = min(target_max_w / cw, target_max_h / ch)
    new_w = max(1, min(80, round(cw * scale)))
    new_h = max(1, min(80 - bottom_pad, round(ch * scale)))

    resized = crop.resize((new_w, new_h), resample=Image.Resampling.NEAREST)
    # Re-binarize just in case and drop zero-alpha RGB noise.
    arr = _clean_binary_alpha(np.array(resized), alpha_threshold=128)
    resized = Image.fromarray(arr, mode="RGBA")

    canvas = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    paste_x = max(0, (80 - new_w) // 2)
    paste_y = max(0, 80 - bottom_pad - new_h)
    canvas.paste(resized, (paste_x, paste_y), resized)
    return canvas


def _quantize_indexed_png(canvas_rgba: Image.Image, max_colors: int) -> Image.Image:
    """Quantize opaque pixels to <= max_colors without dithering, preserving transparent index 0."""
    arr = np.array(canvas_rgba)
    opaque_mask = arr[:, :, 3] == 255
    if not np.any(opaque_mask):
        return canvas_rgba

    # Quantize RGB on an image with black-filled transparent regions, or sample opaque pixels cleanly.
    rgb_img = Image.fromarray(arr[:, :, :3], mode="RGB")
    pal_count = max(2, min(255, int(max_colors)))
    # Replace transparent pixels with an unused key or quantize only an opaque strip to build the palette.
    opaque_pixels = arr[opaque_mask, :3]
    unique_rgb = np.unique(opaque_pixels, axis=0)

    if len(unique_rgb) <= pal_count:
        palette_colors = [tuple(int(c) for c in row) for row in unique_rgb]
    else:
        strip = Image.fromarray(opaque_pixels.reshape(1, len(opaque_pixels), 3), mode="RGB")
        q_strip = strip.quantize(colors=pal_count, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw_pal = q_strip.getpalette() or []
        used = sorted(set(q_strip.getdata()))
        palette_colors = [
            (raw_pal[idx * 3], raw_pal[idx * 3 + 1], raw_pal[idx * 3 + 2])
            for idx in used
            if idx * 3 + 2 < len(raw_pal)
        ]

    # Map every opaque pixel to nearest palette color (crisp, zero dithering).
    pal_arr = np.array(palette_colors, dtype=np.int16)  # (K, 3)
    h, w, _ = arr.shape
    indexed = np.zeros((h, w), dtype=np.uint8)  # 0 reserved for transparent
    if np.any(opaque_mask):
        pts = arr[opaque_mask, :3].astype(np.int16)  # (N, 3)
        dists = np.sum((pts[:, None, :] - pal_arr[None, :, :]) ** 2, axis=2)
        nearest_idx = np.argmin(dists, axis=1) + 1
        indexed[opaque_mask] = nearest_idx.astype(np.uint8)

    out_p = Image.fromarray(indexed, mode="P")
    flat_palette = [0, 0, 0]  # index 0 = transparent
    for r, g, b in palette_colors:
        flat_palette.extend([r, g, b])
    flat_palette.extend([0] * (768 - len(flat_palette)))
    out_p.putpalette(flat_palette)
    out_p.info["transparency"] = 0
    return out_p


def finalize_showdown_avatar(
    input_path: str,
    output_path: str,
    max_colors: int = 16,
    bottom_pad: int = 1,
    alpha_threshold: int = 128,
    bg_tolerance: int = 28,
    flip_horizontal: bool = False,
    save_preview_4x: bool = True,
) -> dict[str, Any]:
    """Convert a generated image into an exact 80x80 Showdown-ready indexed transparent PNG."""
    src = Path(input_path).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Input image not found: {src}")

    dst = Path(output_path).expanduser().resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    im = Image.open(src).convert("RGBA")
    rgba = np.array(im)

    # Check whether borders already have transparency; if not, key border-connected background.
    border_alphas = np.concatenate(
        [rgba[0, :, 3], rgba[-1, :, 3], rgba[:, 0, 3], rgba[:, -1, 3]]
    )
    bg_removed = False
    if np.mean(border_alphas == 0) < 0.5:
        rgba = _flood_fill_border_bg(rgba, tolerance=bg_tolerance)
        bg_removed = True

    rgba = _clean_binary_alpha(rgba, alpha_threshold=alpha_threshold)
    canvas_rgba = _fit_to_80x80(
        rgba,
        target_max_w=72,
        target_max_h=74,
        bottom_pad=bottom_pad,
        flip_horizontal=flip_horizontal,
    )
    final_img = _quantize_indexed_png(canvas_rgba, max_colors=max_colors)
    final_img.save(dst, format="PNG", optimize=True, transparency=0)

    preview_path = None
    if save_preview_4x:
        preview_dst = dst.with_name(f"{dst.stem}_preview_4x.png")
        preview = final_img.convert("RGBA").resize(
            (320, 320), resample=Image.Resampling.NEAREST
        )
        preview.save(preview_dst, format="PNG")
        preview_path = str(preview_dst)

    report = validate_showdown_avatar(str(dst))
    return {
        "input_path": str(src),
        "output_path": str(dst),
        "preview_4x_path": preview_path,
        "source_size": list(im.size),
        "background_auto_removed": bg_removed,
        "flipped_horizontal": flip_horizontal,
        "validation": report,
    }
