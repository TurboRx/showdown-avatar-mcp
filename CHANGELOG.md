# Changelog

All notable changes to `showdown-avatar-mcp` are documented in this file.

## [0.1.0] - 2026-12-10

### Added
- **MCP Server & CLI (`src/showdown_avatar_mcp/server.py`):** 5 MCP tools (`get_smogon_avatar_rules`, `find_reference_sprites_tool`, `build_nano_banana_prompt_tool`, `finalize_showdown_avatar_tool`, `validate_showdown_avatar_tool`), `smogon://custom-avatar-rules` resource, and CLI subcommands (`prompt`, `refs`, `finalize`, `validate`, `sync`).
- **Dataset (`data/`):** Smogon QC specification (`smogon_rules.json`, `smogon_guidelines.md`), empirical stats across 8,381 custom avatar index rows (`smogon_ca_stats.json`), and a 1,500-entry Showdown trainer sprite catalog (`trainer_sprites_catalog.json`).
- **80x80 Pixel-Art Post-Processor & Validator (`processor.py`, `validator.py`):** Chroma-key + enclosed-hole removal, proportional border halo cleanup, cell-median downsampling, weighted farthest-point/k-means palette quantization, horizontal flip, `4x` preview output, and Smogon QC checks.
- **Examples (`examples/`):** End-to-end AI-generated trainer examples (`electric_ace`, `hex_researcher`) with `PASS_GEN5_CLEAN` validation metrics.
- **Automation & Docs:** Weekly GitHub Actions data sync (`.github/workflows/sync-data.yml`), Python 3.12/3.14 CI (`.github/workflows/ci.yml`), `.agents/skills/showdown-custom-avatar/SKILL.md`, `MIT` `LICENSE`, `AGENTS.md`, and `CONTRIBUTING.md`.
