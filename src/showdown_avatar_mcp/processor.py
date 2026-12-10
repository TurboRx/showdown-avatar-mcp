"""Deterministic 80x80 Pokemon Showdown sprite post-processor."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .validator import validate_showdown_avatar


def _flood_fill_border_bg(rgba: np.ndarray, tolerance: int) -> np.ndarray:
    """Make border-connected background pixels transparent and strip outer chroma fringe."""
    h, w, _ = rgba.shape
    rgb = rgba[:, :, :3].astype(np.int32)

    corners = np.array(
        [rgb[0, 0], rgb[0, w - 1], rgb[h - 1, 0], rgb[h - 1, w - 1]], dtype=np.int32
    )
    bg_rgb = np.median(corners, axis=0)
    effective_tol = max(int(tolerance), 36)

    visited = np.zeros((h, w), dtype=bool)
    mask = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    def try_push(y: int, x: int) -> None:
        if visited[y, x]:
            return
        visited[y, x] = True
        diff = int(np.max(np.abs(rgb[y, x] - bg_rgb)))
        if diff <= effective_tol and rgba[y, x, 3] > 0:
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

    # Also clear enclosed arm-gap / leg-gap holes when the background is a vivid chroma key (e.g. #FF00FF, #00FF00).
    is_vivid_chroma = int(np.max(bg_rgb) - np.min(bg_rgb)) >= 120
    if is_vivid_chroma:
        chroma_holes = np.max(np.abs(rgb - bg_rgb), axis=2) <= effective_tol
        out[chroma_holes, 3] = 0

    # Strip proportional JPEG/anti-aliased chroma halo touching transparent borders without eroding dark purples.
    is_magenta_bg = bg_rgb[0] >= 180 and bg_rgb[2] >= 180 and bg_rgb[1] <= 90
    dist_bg = np.sqrt(np.sum((rgb - bg_rgb) ** 2, axis=2))
    peel_passes = max(2, min(6, max(h, w) // 180))
    for _ in range(peel_passes):
        opaque = out[:, :, 3] > 0
        up = np.zeros_like(opaque)
        down = np.zeros_like(opaque)
        left = np.zeros_like(opaque)
        right = np.zeros_like(opaque)
        up[1:, :] = opaque[:-1, :]
        down[:-1, :] = opaque[1:, :]
        left[:, 1:] = opaque[:, :-1]
        right[:, :-1] = opaque[:, 1:]
        border_px = opaque & ~(up & down & left & right)
        spill = dist_bg <= 135
        if is_magenta_bg:
            magenta_halo = (
                (rgb[:, :, 0] > rgb[:, :, 1] + 55)
                & (rgb[:, :, 2] > rgb[:, :, 1] + 55)
                & (rgb[:, :, 0] > 140)
            )
            spill = spill | magenta_halo
        out[border_px & spill, 3] = 0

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
    """Tightly crop character, downsample crisp pixel cells to Showdown proportions, center in 80x80."""
    ys, xs = np.where(rgba[:, :, 3] > 0)
    if len(xs) == 0:
        raise ValueError("No opaque foreground pixels found after background removal.")

    crop_arr = rgba[int(ys.min()) : int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1]
    if flip_horizontal:
        crop_arr = np.fliplr(crop_arr)

    ch, cw, _ = crop_arr.shape
    scale = min(target_max_w / cw, target_max_h / ch)
    new_w = max(1, min(80, round(cw * scale)))
    new_h = max(1, min(80 - bottom_pad, round(ch * scale)))

    if cw > new_w * 1.5 and ch > new_h * 1.5:
        # Cell-median downsampling removes JPEG/anti-aliasing noise cleanly while keeping sharp pixel blocks.
        down_arr = np.zeros((new_h, new_w, 4), dtype=np.uint8)
        for oy in range(new_h):
            y0 = int(oy * ch / new_h)
            y1 = max(y0 + 1, int((oy + 1) * ch / new_h))
            for ox in range(new_w):
                x0 = int(ox * cw / new_w)
                x1 = max(x0 + 1, int((ox + 1) * cw / new_w))
                cell = crop_arr[y0:y1, x0:x1]
                cell_opaque = cell[:, :, 3] > 0
                if float(np.mean(cell_opaque)) >= 0.45:
                    down_arr[oy, ox, :3] = np.median(cell[cell_opaque, :3], axis=0).astype(np.uint8)
                    down_arr[oy, ox, 3] = 255
        arr = _clean_binary_alpha(down_arr, alpha_threshold=128)
    else:
        crop_im = Image.fromarray(crop_arr, mode="RGBA")
        resized = crop_im.resize((new_w, new_h), resample=Image.Resampling.NEAREST)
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

    pal_count = max(2, min(255, int(max_colors)))
    opaque_pixels = arr[opaque_mask, :3].astype(np.int32)
    unique_rgb, counts = np.unique(opaque_pixels, axis=0, return_counts=True)

    if len(unique_rgb) <= pal_count:
        palette_colors = [tuple(int(c) for c in row) for row in unique_rgb]
    else:
        # Weighted farthest-point initialization + weighted k-means preserves small bright accents (eyes, visors, sparks).
        chosen = [int(np.argmax(counts))]
        min_d2 = np.sum((unique_rgb - unique_rgb[chosen[0]]) ** 2, axis=1).astype(np.float64)
        weights = 1.0 + np.log1p(counts)
        for _ in range(pal_count - 1):
            idx = int(np.argmax(min_d2 * weights))
            chosen.append(idx)
            d2 = np.sum((unique_rgb - unique_rgb[idx]) ** 2, axis=1).astype(np.float64)
            min_d2 = np.minimum(min_d2, d2)

        centers = unique_rgb[chosen].astype(np.float64)
        for _ in range(4):
            d2_all = np.sum((unique_rgb[:, None, :] - centers[None, :, :]) ** 2, axis=2)
            assign = np.argmin(d2_all, axis=1)
            for k in range(len(centers)):
                sel = assign == k
                if np.any(sel):
                    w_k = counts[sel, None]
                    centers[k] = np.sum(unique_rgb[sel] * w_k, axis=0) / np.sum(w_k)
        pal_unique = np.unique(np.clip(np.round(centers), 0, 255).astype(np.int32), axis=0)
        palette_colors = [tuple(int(c) for c in row) for row in pal_unique]

    # Map every opaque pixel to nearest palette color using int32 (avoids int16 squared-distance overflow).
    pal_arr = np.array(palette_colors, dtype=np.int32)
    h, w, _ = arr.shape
    indexed = np.zeros((h, w), dtype=np.uint8)  # 0 reserved for transparent
    dists = np.sum((opaque_pixels[:, None, :] - pal_arr[None, :, :]) ** 2, axis=2)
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
        target_max_w=76,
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
