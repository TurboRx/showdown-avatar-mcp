# showdown-avatar-mcp

An MCP server, Smogon style specification, official reference sprite indexer, and deterministic `80x80` pixel-art post-processor designed to make AI image generators (like **Nano Banana 3**) produce authentic **Gen-5 Pokemon Showdown** trainer avatars.

## Why This Exists
Image generation models output smooth `1K/2K` artwork with anti-aliasing, mixed pixel sizes (*mixels*), floor shadows, and hundreds of shades. Official Pokemon Showdown trainer sprites require:
- Exact **`80x80` PNG** with **strict binary alpha** (`0` semi-transparent pixels across `100%` of sampled Showdown sprites)
- **Gen V (Black 2 / White 2)** pixel-art style: **3/4 view facing LEFT**
- **1px selective outlining (`sel-out`)** and **top-left light source** (no pillow shading, no banding, no floor/ground line)
- **Compact palette:** median **`15–19` colors** (`max 16` ideal Gen-5, `<= 32` QC limit), character median height **`74 px`**, bottom padding **`1 px`**

## Live Examples (`examples/`)
Real `1024x1024` AI outputs converted to exact `80x80` Showdown PNGs (`PASS_GEN5_CLEAN`):

| Example | Raw (`1024x1024`) | 4x Preview (`320x320`) | Final (`80x80`) |
|---|---|---|---|
| **Electric Ace** | <img src="examples/electric_ace_raw.jpg" width="140"/> | <img src="examples/electric_ace_80x80_preview_4x.png" width="140"/> | ![80x80](examples/electric_ace_80x80.png) |
| **Hex Researcher** | <img src="examples/hex_researcher_raw.jpg" width="140"/> | <img src="examples/hex_researcher_80x80_preview_4x.png" width="140"/> | ![80x80](examples/hex_researcher_80x80.png) |

See [examples/README.md](examples/README.md) for full CLI commands and QC metrics.

## Dataset & Research Included (`research/`)
- `research/smogon_rules.json` & `research/smogon_guidelines.md`: Machine-readable Smogon Custom Avatar Quality Guidelines and measurements across 81 official Showdown sprites.
- `research/trainer_sprites_catalog.json`: Metadata & URLs for **1,500** public Showdown trainer sprites (`850` artist-credited, `238` recent) without redistributing copyrighted PNGs.
- `research/smogon_ca_stats.json`: Empirical statistics across **8,381** rows from Smogon's official Custom Avatar index (`smogon.com/smeargle/customs/`).

## Installation & Quick CLI Test
```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# 1. Build Nano Banana 3 prompt + pick matching Gen-5 sprite references
.venv/bin/showdown-avatar-mcp prompt "hoodie trainer with purple sunglasses" --companion "haunter"

# 2. Post-process a generated 1024x1024 PNG into an 80x80 Showdown avatar
.venv/bin/showdown-avatar-mcp finalize raw_output.png final_avatar.png --max-colors 16

# 3. Validate any 80x80 PNG against Smogon QC checks
.venv/bin/showdown-avatar-mcp validate final_avatar.png

# 4. Refresh sprite catalog & Smogon CA stats from live upstream sources
.venv/bin/showdown-avatar-mcp sync
```

## Automated Weekly Data Sync (GitHub Actions)
- [`.github/workflows/sync-research.yml`](.github/workflows/sync-research.yml) runs weekly (`Monday 06:00 UTC`) and via manual `workflow_dispatch` to pull new Showdown trainer sprites and updated Smogon CA index counts, verify with `pytest`, and commit any diffs automatically.
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs `pytest` on every push and pull request to `main`.

## MCP Configuration (`mcp_config.json`)
```json
{
  "mcpServers": {
    "showdown-avatar": {
      "command": "/path/to/showdown-avatar-mcp/.venv/bin/showdown-avatar-mcp"
    }
  }
}
```

## Policy Notice
Smogon Forums' official custom avatar submissions strictly prohibit AI-generated artwork and require human spriter credits and QC approval. Use this tool for private Showdown servers, fangames, prototyping, and personal use.
