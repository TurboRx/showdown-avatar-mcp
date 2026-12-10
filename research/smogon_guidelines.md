# Smogon & Pokémon Showdown Custom Avatar Spec (Research Dataset)

## 1. Empirical Benchmarks (Measured Across 81 Official Showdown Sprites)
- **Total public sprites cataloged:** 1500 (`850` artist-credited)
- **Smogon Custom Avatars Registry rows:** `8381` across 7 sheets (`Personal`, `WCoP`, `SPL`, `SSD/SCL`, `RBTT`, `Tour Prize`, `Miscellaneous`)
- **Thumbnail URLs exposed in sheet HTML:** `1289`
- **Sprite Dimensions:** `[[80, 80]]` (100% `80x80` PNG)
- **Color Count per Sprite:** min `7`, **median `19`**, max `65`
- **Character Bounding Box inside 80x80:** median width `39 px`, median height `74 px`
- **Padding:** median top `5 px`, **median bottom `1 px`**
- **Binary Alpha (Zero Semi-Transparent Pixels):** `100.0%` of sampled sprites have `0` semi-alpha pixels

## 2. Official Smogon Custom Avatar Quality Rules
1. **Format & Grid:** Exact `80x80` RGBA/Indexed PNG, transparent background, **zero semi-transparent pixels / anti-aliasing**, **no mixels** (uniform 1x1 pixel grid).
2. **Pose & Framing:** **3/4 angle**, **facing LEFT** (facing opponent in battle). No strict front-facing or pure side profile.
3. **Subject & Scene:** Not just a standalone unmodified Pokémon (include trainer/humanoid or custom outfit/props). **NO ground line, floor platform, or shadow**, and **NO heavy background effects**.
4. **Gen V Pixel Art Rules:**
   - **Outlines:** Strictly `1px` thick; use **sel-out** (darker shade of the adjacent fill color); reserve black only for deep shadow / overlapping separation.
   - **Shading:** Max `4` shades per color family (highlight, base, shadow, dark outline) with a **single top-left light source**.
   - **Avoid:** Pillow shading, color banding, mixels, stray isolated pixels.
