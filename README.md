<div align="center">

# showdown-avatar-mcp

**Smogon-spec prompt builder, Showdown trainer + Pokédex sprite indexer, and deterministic `80x80` pixel-art post-processor for Pokémon Showdown custom avatars.**

[![CI Tests](https://github.com/TurboRx/showdown-avatar-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/TurboRx/showdown-avatar-mcp/actions/workflows/ci.yml)
[![Sync Data](https://github.com/TurboRx/showdown-avatar-mcp/actions/workflows/sync-data.yml/badge.svg)](https://github.com/TurboRx/showdown-avatar-mcp/actions/workflows/sync-data.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![MCP 2.0+](https://img.shields.io/badge/MCP-2.0%2B-10b981.svg)](https://modelcontextprotocol.io/)

</div>

---

> [!IMPORTANT]
> **Smogon Forums Policy:** Official Smogon Custom Avatar submissions strictly prohibit AI-generated artwork and require human spriter credits and QC approval. Use this repository for private Pokémon Showdown servers, fangames, sprite-cleanup tooling, and personal prototyping.

## Why This Exists

Image generators (such as **Nano Banana 3** / Gemini) output high-resolution `1024x1024` images with anti-aliasing, mixed pixel sizes (*mixels*), background fringe, and hundreds of shades. Official **Pokémon Showdown** trainer avatars require:

- Exact **`80x80` indexed PNG** (`mode: P`) with **strict binary alpha** (`0` semi-transparent pixels)
- **Gen V (Black 2 / White 2)** aesthetic: **3/4 view facing LEFT**
- **1px selective outlining (`sel-out`)** and a single **top-left light source** (no pillow shading, no banding, no floor shadow)
- **Compact palette:** median **`15–19` colors** (`<= 16` ideal Gen-5, `<= 32` QC cap), character median height **`74 px`**, bottom padding **`1 px`**

## Live Examples (`examples/`)

Real `1024x1024` AI outputs converted into `PASS_GEN5_CLEAN` **`80x80`** Showdown sprites:

| Example | Raw (`1024x1024`) | 4x Preview (`320x320`) | Final (`80x80`) |
|---|---|---|---|
| **Electric Ace** | <img src="examples/electric_ace_raw.jpg" width="140" alt="Electric Ace raw"/> | <img src="examples/electric_ace_80x80_preview_4x.png" width="140" alt="Electric Ace 4x"/> | ![Electric Ace 80x80](examples/electric_ace_80x80.png) |
| **Hex Researcher** | <img src="examples/hex_researcher_raw.jpg" width="140" alt="Hex Researcher raw"/> | <img src="examples/hex_researcher_80x80_preview_4x.png" width="140" alt="Hex Researcher 4x"/> | ![Hex Researcher 80x80](examples/hex_researcher_80x80.png) |
| **Trainer + Gengar** | <img src="examples/trainer_gengar_raw.jpg" width="140" alt="Trainer + Gengar raw"/> | <img src="examples/trainer_gengar_80x80_preview_4x.png" width="140" alt="Trainer + Gengar 4x"/> | ![Trainer + Gengar 80x80](examples/trainer_gengar_80x80.png) |
| **Champion + Custom Dragon** | <img src="examples/champion_custom_dragon_raw.jpg" width="140" alt="Champion + Custom Dragon raw"/> | <img src="examples/champion_custom_dragon_80x80_preview_4x.png" width="140" alt="Champion + Custom Dragon 4x"/> | ![Champion + Custom Dragon 80x80](examples/champion_custom_dragon_80x80.png) |
| **Multi-Avatar (1 + 3)** | <img src="examples/multi_avatar_raw.jpg" width="140" alt="Multi-Avatar raw"/> | <img src="examples/multi_avatar_80x80_preview_4x.png" width="140" alt="Multi-Avatar 4x"/> | ![Multi-Avatar 80x80](examples/multi_avatar_80x80.png) |

See [examples/README.md](examples/README.md) for the exact CLI commands and validation JSON metrics.

## Installation

Install directly from GitHub or clone for local development:

```bash
# Option A: Install directly into a virtual environment
python3 -m venv .venv
.venv/bin/pip install "git+https://github.com/TurboRx/showdown-avatar-mcp.git"

# Option B: Editable local dev install (with pytest)
git clone https://github.com/TurboRx/showdown-avatar-mcp.git
cd showdown-avatar-mcp
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## MCP Client Setup (`stdio`)

`showdown-avatar-mcp` runs as a local `stdio` MCP server — no cloud hosting or open ports required. Add it to your client's `mcp_config.json` (Antigravity CLI, Claude Desktop, Cursor, etc.):

```json
{
  "mcpServers": {
    "showdown-avatar": {
      "command": "/path/to/showdown-avatar-mcp/.venv/bin/showdown-avatar-mcp"
    }
  }
}
```

> [!TIP]
> Antigravity and compatible agents automatically discover the bundled workflow skill at [`.agents/skills/showdown-custom-avatar/SKILL.md`](.agents/skills/showdown-custom-avatar/SKILL.md).

## MCP Tools & Resources

| Type | Name | Purpose |
|---|---|---|
| Tool | `get_smogon_avatar_rules` | Return Smogon QC guidelines, technical limits, and sprite benchmarks |
| Tool | `find_reference_sprites_tool` | Search `1,500` Showdown trainer sprites by keyword/era and optionally download refs |
| Tool | `find_pokemon_sprites_tool` | Search `1,350` Showdown Pokédex Gen-5 & shiny sprites for trainer+Pokémon companions |
| Tool | `build_nano_banana_prompt_tool` | Build prompts for solo, Trainer+Pokémon (`companion_side="left"`), or multi-avatar (`"a, b, c"`) |
| Tool | `finalize_showdown_avatar_tool` | Auto-key chroma/enclosed holes, cell-downsample to `80x80`, quantize palette, save `*_preview_4x.png` |
| Tool | `validate_showdown_avatar_tool` | Audit any `80x80` PNG (`PASS_GEN5_CLEAN` / `PASS_WITH_WARNINGS` / `FAIL`) |
| Resource | `smogon://custom-avatar-rules` | JSON representation of [`data/smogon_rules.json`](data/smogon_rules.json) |

## CLI Reference

Every workflow also runs directly from the terminal without an MCP client:

```bash
# 1. Build a prompt (solo, Trainer+Pokemon on left, or multi-avatar with comma-separated Pokemon)
showdown-avatar-mcp prompt "hoodie trainer with purple sunglasses" --companion "haunter"
showdown-avatar-mcp prompt "champion in crimson cape" --companion "custom obsidian dragon" --companion-side left
showdown-avatar-mcp prompt "navy coat champion" --companion "lucario, mimikyu, shiny umbreon" --companion-side flanking

# 2. Search and download official Showdown Gen-5 trainer & companion Pokemon references
showdown-avatar-mcp refs "electric cyberpunk" --limit 4 --download-dir /tmp/ps-refs
showdown-avatar-mcp pokemon "gengar" --limit 2 --download-dir /tmp/ps-refs

# 3. Post-process a generated 1024x1024 image into an 80x80 indexed transparent PNG
showdown-avatar-mcp finalize raw_output.png final_avatar.png --max-colors 16

# 4. Validate any 80x80 PNG against Smogon QC checks
showdown-avatar-mcp validate final_avatar.png

# 5. Refresh sprite catalog & Smogon CA stats from upstream sources (--dry-run supported)
showdown-avatar-mcp sync
```

## Dataset Included (`data/`)

- [`data/smogon_rules.json`](data/smogon_rules.json) & [`data/smogon_guidelines.md`](data/smogon_guidelines.md) — Machine-readable Smogon Custom Avatar Quality Guidelines and pixel measurements across 81 official Showdown sprites.
- [`data/trainer_sprites_catalog.json`](data/trainer_sprites_catalog.json) — Metadata & URLs for **1,500** public Showdown trainer sprites (`850` artist-credited, `238` recent) without redistributing copyrighted PNGs.
- [`data/pokemon_catalog.json`](data/pokemon_catalog.json) — Metadata & Gen-5/shiny sprite URLs for **1,350** Pokédex species & formes cross-joined from [`smogon/pokemon-showdown`](https://github.com/smogon/pokemon-showdown) (`pokedex.json`) and [`smogon/sprites`](https://github.com/smogon/sprites).
- [`data/smogon_ca_stats.json`](data/smogon_ca_stats.json) — Empirical stats across **8,381** rows from [Smogon's Custom Avatar Index](https://www.smogon.com/smeargle/customs/).

## Automated Sync & CI

- [`.github/workflows/sync-data.yml`](.github/workflows/sync-data.yml) runs weekly (Mondays at `06:00 UTC`) and on manual dispatch to sync live Showdown trainer sprites and Smogon index stats, validate with `pytest`, and commit diffs automatically.
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs `pytest -v` on Python `3.12` and `3.14` for every push and pull request to `main`.

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Released under the [MIT License](LICENSE).
