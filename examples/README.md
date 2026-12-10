# Real End-to-End Examples (`Prompt → 1024x1024 AI Output → 80x80 Showdown PNG`)

These examples were generated from prompts built by `showdown-avatar-mcp` using official Gen-5 sprite references, then converted into exact `80x80` indexed transparent PNGs via `showdown-avatar-mcp finalize` and audited with `showdown-avatar-mcp validate`.

---

## Example 1: Electric-Type Ace Trainer (Yellow Tech Jacket + Blue Visor)

### Prompt Build Command
```bash
showdown-avatar-mcp prompt \
  "electric-type gym leader in yellow cyberpunk jacket with visor goggles" \
  --companion "electric sparks"
```

### Finalize & Validate Command
```bash
showdown-avatar-mcp finalize examples/electric_ace_raw.jpg examples/electric_ace_80x80.png --max-colors 16
showdown-avatar-mcp validate examples/electric_ace_80x80.png
```

| Stage | Visual | Specs & Notes |
|---|---|---|
| **Raw Generator Output (`1024x1024`)** | <img src="electric_ace_raw.jpg" width="220" alt="Raw AI sprite output"/> | `1024x1024` JPEG on flat `#FF00FF` magenta background |
| **Final Showdown Sprite (`80x80`)** | ![Electric Ace 80x80](electric_ace_80x80.png) | Exact `80x80` indexed PNG (`mode: P`, `1,495` bytes, binary alpha) |
| **4x Pixel Preview (`320x320`)** | <img src="electric_ace_80x80_preview_4x.png" width="220" alt="4x crisp preview"/> | Crisp pixels, preserved blue visor + yellow jacket + dark navy sel-out |

**Validation Output (`PASS_GEN5_CLEAN`):**
- `width x height`: `80x80`, `mode`: `P`, `semi_alpha_pixels`: `0`
- `unique_colors`: `16`
- `bbox`: `46x74` (`top_pad_px: 5`, `bottom_pad_px: 1`)
- `stray_pixels`: `0`, `pure_black_pct`: `0.0%`

---

## Example 2: Ghost-Type Hex Researcher (Enclosed Arm Loop + Antique Lantern)

### Prompt Build Command
```bash
showdown-avatar-mcp prompt \
  "ghost-type hex researcher in dark violet trench coat holding an antique lantern" \
  --refs 4
```

### Finalize & Validate Command
```bash
showdown-avatar-mcp finalize examples/hex_researcher_raw.jpg examples/hex_researcher_80x80.png --max-colors 16
showdown-avatar-mcp validate examples/hex_researcher_80x80.png
```

| Stage | Visual | Specs & Notes |
|---|---|---|
| **Raw Generator Output (`1024x1024`)** | <img src="hex_researcher_raw.jpg" width="220" alt="Raw AI hex researcher output"/> | Includes an **enclosed `#FF00FF` hole** between arm and waist |
| **Final Showdown Sprite (`80x80`)** | ![Hex Researcher 80x80](hex_researcher_80x80.png) | Exact `80x80` indexed PNG (`mode: P`, `1,574` bytes, binary alpha) |
| **4x Pixel Preview (`320x320`)** | <img src="hex_researcher_80x80_preview_4x.png" width="220" alt="4x crisp hex preview"/> | Outer background AND enclosed arm-gap cleared cleanly; lantern preserved |

**Validation Output (`PASS_GEN5_CLEAN`):**
- `width x height`: `80x80`, `mode`: `P`, `semi_alpha_pixels`: `0`
- `unique_colors`: `16`
- `bbox`: `38x74` (`top_pad_px: 5`, `bottom_pad_px: 1`)
- `stray_pixels`: `0`, `pure_black_pct`: `0.0%`

---

## Example 3: Trainer + Companion Pokémon (Ace Trainer & Gengar)

### Prompt & Reference Lookup Command
```bash
showdown-avatar-mcp pokemon "gengar" --limit 2
showdown-avatar-mcp prompt \
  "cool ace trainer in dark charcoal and violet zip-up hoodie with backward grey cap" \
  --companion "gengar"
```

### Finalize & Validate Command
```bash
showdown-avatar-mcp finalize examples/trainer_gengar_raw.jpg examples/trainer_gengar_80x80.png --max-colors 16
showdown-avatar-mcp validate examples/trainer_gengar_80x80.png
```

| Stage | Visual | Specs & Notes |
|---|---|---|
| **Raw Generator Output (`1024x1024`)** | <img src="trainer_gengar_raw.jpg" width="220" alt="Raw Trainer + Gengar output"/> | Generated with Gen-5 trainer (`hilbert`) + Gen-5 `gengar` style refs |
| **Final Showdown Sprite (`80x80`)** | ![Trainer + Gengar 80x80](trainer_gengar_80x80.png) | Exact `80x80` indexed PNG (`mode: P`, `1,661` bytes, binary alpha) |
| **4x Pixel Preview (`320x320`)** | <img src="trainer_gengar_80x80_preview_4x.png" width="220" alt="4x Trainer + Gengar preview"/> | Crisp Trainer + Gengar sharing a compact 16-color Gen-5 palette |

**Validation Output (`PASS_GEN5_CLEAN`):**
- `width x height`: `80x80`, `mode`: `P`, `semi_alpha_pixels`: `0`
- `unique_colors`: `16`
- `bbox`: `49x74` (`top_pad_px: 5`, `bottom_pad_px: 1`)
- `stray_pixels`: `0`, `pure_black_pct`: `0.0%`
