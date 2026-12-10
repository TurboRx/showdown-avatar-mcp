# Contributing to `showdown-avatar-mcp`

Thank you for helping improve `showdown-avatar-mcp`!

## Setup
```bash
git clone https://github.com/TurboRx/showdown-avatar-mcp.git
cd showdown-avatar-mcp
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Running Tests & Checks
```bash
.venv/bin/pytest -v
.venv/bin/showdown-avatar-mcp sync --dry-run
```

## Guidelines
- Respect Smogon / Pokémon Showdown copyright: do **not** commit official Showdown or Nintendo trainer PNG files to the repository (use metadata URLs in `data/trainer_sprites_catalog.json`, or original generated examples in `examples/`).
- Add regression tests in [`tests/test_pipeline.py`](tests/test_pipeline.py) for any bug fixes in prompt building, quantization, alpha cleanup, or validation.
- Keep pull requests focused and ensure CI (`pytest` on Python `3.12` and `3.14`) passes before requesting review.
