"""Smogon Custom Avatar Quality Control (QC) technical & heuristic validator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def validate_showdown_avatar(image_path: str) -> dict[str, Any]:
    """Audit an avatar PNG against Smogon PS Custom Avatar technical and style metrics."""
    p = Path(image_path).expanduser().resolve()
    failures: list[str] = []
    warnings: list[str] = []
    hints: list[str] = []

    if not p.is_file():
        return {
            "image_path": str(p),
            "passed": False,
            "qc_grade": "FAIL",
            "failures": [f"File does not exist: {p}"],
            "warnings": [],
            "hints": [],
            "metrics": {},
        }

    with Image.open(p) as im:
        fmt = im.format
        mode = im.mode
        w, h = im.size
        rgba = np.array(im.convert("RGBA"))

    if fmt != "PNG":
        failures.append(f"Format is '{fmt}'; Showdown requires PNG.")
    if (w, h) != (80, 80):
        failures.append(f"Dimensions are {w}x{h}; Showdown requires exactly 80x80.")

    alpha = rgba[:, :, 3]
    semi_alpha_count = int(np.sum((alpha > 0) & (alpha < 255)))
    if semi_alpha_count > 0:
        failures.append(
            f"Found {semi_alpha_count} semi-transparent pixels (anti-aliasing blur); Smogon requires binary alpha (0 or 255)."
        )

    opaque_mask = alpha > 0
    opaque_count = int(np.sum(opaque_mask))
    if opaque_count == 0:
        failures.append("Image is completely transparent (0 opaque pixels).")
        return {
            "image_path": str(p),
            "passed": False,
            "qc_grade": "FAIL",
            "failures": failures,
            "warnings": warnings,
            "hints": hints,
            "metrics": {"width": w, "height": h, "opaque_pixels": 0},
        }

    # Corners must be transparent unless sprite fills edge deliberately.
    corners_opaque = int(
        sum(
            1
            for cy, cx in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1))
            if alpha[cy, cx] > 0
        )
    )
    if corners_opaque > 0:
        failures.append(
            f"{corners_opaque}/4 corners are non-transparent; background must be transparent."
        )

    opaque_rgb = rgba[opaque_mask, :3]
    unique_colors = int(len(np.unique(opaque_rgb, axis=0)))
    if unique_colors > 32:
        failures.append(
            f"Palette has {unique_colors} opaque colors (> 32); quantize to 15-24 colors for authentic Gen 5 pixel art."
        )
    elif unique_colors > 16:
        warnings.append(
            f"Palette has {unique_colors} colors (official Gen 5 trainers typically use 13-16 colors)."
        )

    ys, xs = np.where(opaque_mask)
    bbox_w = int(xs.max() - xs.min() + 1)
    bbox_h = int(ys.max() - ys.min() + 1)
    top_pad = int(ys.min())
    bottom_pad = int(h - 1 - ys.max())

    if bbox_h < 40 or bbox_w < 20:
        warnings.append(
            f"Character bounding box is small ({bbox_w}x{bbox_h}px); Showdown median is ~39x74px."
        )
    if bottom_pad > 12:
        warnings.append(
            f"Large bottom padding ({bottom_pad}px); official Showdown sprites sit near bottom (median 1px)."
        )

    # Check isolated 1-pixel stray specks (4-neighbors all transparent).
    stray_pixels = 0
    if h >= 3 and w >= 3:
        up = np.zeros_like(opaque_mask)
        down = np.zeros_like(opaque_mask)
        left = np.zeros_like(opaque_mask)
        right = np.zeros_like(opaque_mask)
        up[1:, :] = opaque_mask[:-1, :]
        down[:-1, :] = opaque_mask[1:, :]
        left[:, 1:] = opaque_mask[:, :-1]
        right[:, :-1] = opaque_mask[:, 1:]
        stray_pixels = int(np.sum(opaque_mask & ~(up | down | left | right)))
        if stray_pixels > 3:
            warnings.append(f"Detected {stray_pixels} isolated single-pixel specks.")

    # Sel-out / pure-black outline ratio check.
    pure_black_px = int(np.sum(np.all(opaque_rgb == 0, axis=1)))
    near_black_px = int(np.sum(np.all(opaque_rgb < 28, axis=1)))
    pure_black_pct = round(100.0 * pure_black_px / opaque_count, 1)
    if pure_black_pct > 28.0:
        warnings.append(
            f"High pure-black pixel ratio ({pure_black_pct}%); Smogon rules favor sel-out colored dark outlines over heavy #000000 outlines."
        )

    # Bottom ground-line / floor platform heuristic: continuous >55px opaque line in bottom 3 rows.
    if h >= 3:
        bottom_widths = [int(np.sum(opaque_mask[row, :])) for row in range(h - 3, h)]
        if max(bottom_widths) >= 56 and bbox_w <= 68:
            warnings.append(
                "Wide opaque span in bottom 3 rows — verify there is no floor/ground line or shadow platform (forbidden by Smogon rules)."
            )

    if warnings or failures:
        hints.append(
            "Manual visual check reminder: verify character faces LEFT in a 3/4 view with single top-left light source and no ground shadow."
        )

    passed = len(failures) == 0
    if passed and not warnings:
        qc_grade = "PASS_GEN5_CLEAN"
    elif passed:
        qc_grade = "PASS_WITH_WARNINGS"
    else:
        qc_grade = "FAIL"

    return {
        "image_path": str(p),
        "file_bytes": p.stat().st_size,
        "passed": passed,
        "qc_grade": qc_grade,
        "failures": failures,
        "warnings": warnings,
        "hints": hints,
        "metrics": {
            "format": fmt,
            "mode": mode,
            "width": w,
            "height": h,
            "opaque_pixels": opaque_count,
            "semi_alpha_pixels": semi_alpha_count,
            "unique_colors": unique_colors,
            "bbox_width": bbox_w,
            "bbox_height": bbox_h,
            "top_pad_px": top_pad,
            "bottom_pad_px": bottom_pad,
            "stray_pixels": stray_pixels,
            "pure_black_pct": pure_black_pct,
            "near_black_pixels": near_black_px,
        },
    }
