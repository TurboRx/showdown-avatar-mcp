# Agent Guidelines (`showdown-avatar-mcp`)

## Overview
This repository provides an MCP server (`mcp>=2.0.0`, `MCPServer` over `stdio`), Smogon Gen-5 custom avatar specifications, a metadata index of official Pokémon Showdown trainer sprites, an `80x80` indexed-PNG post-processor, and a QC validator.

## Development Commands
```bash
.venv/bin/pytest -v
.venv/bin/showdown-avatar-mcp sync --dry-run
```

## Conventions & Constraints
- **Do not redistribute official Showdown/Nintendo trainer PNGs** in `data/` or `examples/`; `data/trainer_sprites_catalog.json` stores public metadata and URLs only.
- **Pixel-art fidelity:** Keep `processor.py` arithmetic in `int32` (to avoid RGB squared-distance overflow), preserve binary alpha (`0` or `255`), and avoid Pillow deprecated APIs (such as `Image.getdata()`).
- **Skill single source of truth:** Keep agent workflow instructions in `.agents/skills/showdown-custom-avatar/SKILL.md`.
- **Testing:** Any parser, quantization, or catalog change must keep `pytest -v` passing cleanly offline (network calls should only run in `sync` CLI / optional `download_dir`).
