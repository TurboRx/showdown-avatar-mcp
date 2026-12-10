---
name: showdown-custom-avatar
description: Generate authentic 80x80 Gen-5 Pokemon Showdown custom trainer avatars using Smogon Custom Avatar Quality Guidelines, official sprite references, Nano Banana 3 prompting, and deterministic pixel-art post-processing.
---

# Pokemon Showdown Custom Avatar Skill

Use this skill whenever the user wants to design, generate, resize, or validate a Pokemon Showdown custom trainer avatar (`80x80` transparent PNG).

## Workflow

1. **Fetch Smogon rules & references first:**
   - Call `build_nano_banana_prompt_tool` with the user's `character_description`, optional `include_companion` (`"gengar"`, `"custom shadow dragon"`, or comma-separated `"lucario, mimikyu, shiny umbreon"` for multi-avatars), and `companion_side` (`"auto"`, `"left"`, `"right"`, `"flanking"`).
   - Optionally call `find_reference_sprites_tool(..., download_dir="/tmp/ps-refs")` to save 3–5 matching official Gen-5 trainer sprites, and `find_pokemon_sprites_tool(..., download_dir="/tmp/ps-refs")` when adding a companion Pokémon so your image generator uses authentic Gen-5 sprites for both.

2. **Generate at 1K (`1024x1024`) with Nano Banana 3:**
   - Pass the returned `prompt`, `negative_prompt`, and `reference_sprites` (`1:1` aspect ratio, prefer transparent background or solid `#FF00FF` fallback).
   - Never ask an image model for direct tiny blurry `80x80` raster outputs without post-processing.

3. **Finalize to exact `80x80` Showdown PNG:**
   - Call `finalize_showdown_avatar_tool(input_path, output_path, max_colors=16, bottom_pad=1)` (`max_colors=20..24` works well for multi-avatars with 3+ characters while staying under the 32-color QC cap).
   - If the character accidentally faces RIGHT instead of LEFT, re-run with `flip_horizontal=True`.

4. **Check QC Validation & Preview:**
   - Inspect `validation` returned by `finalize_showdown_avatar_tool` (must have `passed: true`, `0` semi-transparent pixels, `<= 16` ideal Gen-5 colors, `bottom_pad_px` near `1`).
   - Show the user the `*_preview_4x.png` (`320x320`) alongside the final `80x80` PNG.

## Policy Note
Smogon's official custom avatar submissions prohibit AI-generated artwork; these tools are for private Showdown servers, indie fangames, personal profiles, and pixel-art prototyping.
