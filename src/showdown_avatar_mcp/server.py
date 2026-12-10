"""MCP Server and CLI entrypoint for Pokemon Showdown Custom Avatars."""

from __future__ import annotations

import argparse
import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from .catalog import (
    build_nano_banana_prompt,
    find_pokemon_sprites,
    find_reference_sprites,
    load_rules,
)
from .processor import finalize_showdown_avatar
from .sync import sync_data
from .validator import validate_showdown_avatar

mcp = MCPServer(
    name="showdown-avatar-mcp",
    instructions=(
        "Tools for generating and finalizing Pokemon Showdown 80x80 Gen-5 custom avatars "
        "following Smogon Custom Avatar Quality Guidelines."
    ),
)


@mcp.resource("smogon://custom-avatar-rules")
def smogon_rules_resource() -> str:
    """Return full Smogon Custom Avatar rules and pixel benchmarks as JSON."""
    return json.dumps(load_rules(), indent=2)


@mcp.tool()
def get_smogon_avatar_rules() -> dict[str, Any]:
    """Return Smogon Custom Avatar style rules, QC criteria, and official Showdown pixel metrics."""
    return load_rules()


@mcp.tool()
def find_reference_sprites_tool(
    query: str = "",
    era: str = "gen5_or_standard",
    limit: int = 5,
    only_credited: bool = False,
    download_dir: str | None = None,
) -> dict[str, Any]:
    """Search 1,500 official Showdown trainer sprites to use as visual style references."""
    return find_reference_sprites(
        query=query,
        era=era,
        limit=limit,
        only_credited=only_credited,
        download_dir=download_dir,
    )


@mcp.tool()
def find_pokemon_sprites_tool(
    query: str = "",
    pokemon_type: str = "",
    shiny: bool = False,
    limit: int = 5,
    download_dir: str | None = None,
) -> dict[str, Any]:
    """Search 1,350+ Showdown Pokedex species and Gen-5 sprites for trainer+Pokemon companions."""
    return find_pokemon_sprites(
        query=query,
        pokemon_type=pokemon_type,
        shiny=shiny,
        limit=limit,
        download_dir=download_dir,
    )


@mcp.tool()
def build_nano_banana_prompt_tool(
    character_description: str,
    pose_hint: str = "standing in a 3/4 view facing LEFT",
    style_era: str = "gen5",
    num_refs: int = 4,
    include_companion: str = "",
    companion_side: str = "auto",
) -> dict[str, Any]:
    """Build a Smogon-compliant prompt for solo, Trainer+Pokemon, or multi-avatar (1 trainer + N Pokemon)."""
    return build_nano_banana_prompt(
        character_description=character_description,
        pose_hint=pose_hint,
        style_era=style_era,
        num_refs=num_refs,
        include_companion=include_companion,
        companion_side=companion_side,
    )


@mcp.tool()
def finalize_showdown_avatar_tool(
    input_path: str,
    output_path: str,
    max_colors: int = 16,
    bottom_pad: int = 1,
    alpha_threshold: int = 128,
    bg_tolerance: int = 28,
    flip_horizontal: bool = False,
    save_preview_4x: bool = True,
) -> dict[str, Any]:
    """Convert any high-res generated image into an exact 80x80 Showdown indexed transparent PNG."""
    return finalize_showdown_avatar(
        input_path=input_path,
        output_path=output_path,
        max_colors=max_colors,
        bottom_pad=bottom_pad,
        alpha_threshold=alpha_threshold,
        bg_tolerance=bg_tolerance,
        flip_horizontal=flip_horizontal,
        save_preview_4x=save_preview_4x,
    )


@mcp.tool()
def validate_showdown_avatar_tool(image_path: str) -> dict[str, Any]:
    """Validate an 80x80 PNG avatar against Smogon Custom Avatar technical and style metrics."""
    return validate_showdown_avatar(image_path=image_path)


def main() -> None:
    """Run as stdio MCP server by default, or execute direct CLI subcommands for testing."""
    parser = argparse.ArgumentParser(description="Showdown Avatar MCP server & CLI")
    sub = parser.add_subparsers(dest="cmd")

    p_prompt = sub.add_parser("prompt", help="Build a Nano Banana 3 prompt + reference pack")
    p_prompt.add_argument("description", help="Character description")
    p_prompt.add_argument("--companion", default="", help="Companion Pokemon (comma-separated for multi-avatar)")
    p_prompt.add_argument("--companion-side", default="auto", choices=("auto", "left", "right", "flanking"), help="Companion placement")
    p_prompt.add_argument("--refs", type=int, default=4, help="Number of reference sprites")

    p_refs = sub.add_parser("refs", help="Search official Showdown trainer references")
    p_refs.add_argument("query", nargs="?", default="", help="Search keywords")
    p_refs.add_argument("--era", default="gen5_or_standard", help="Era filter or 'all'")
    p_refs.add_argument("--limit", type=int, default=5)
    p_refs.add_argument("--download-dir", default=None)

    p_poke = sub.add_parser("pokemon", help="Search Showdown Pokedex & Gen-5 companion Pokemon sprites")
    p_poke.add_argument("query", nargs="?", default="", help="Pokemon name, dex #, type, or color")
    p_poke.add_argument("--type", default="", help="Filter by Pokemon type (e.g. Ghost, Electric)")
    p_poke.add_argument("--shiny", action="store_true", help="Use Gen-5 shiny sprites")
    p_poke.add_argument("--limit", type=int, default=5)
    p_poke.add_argument("--download-dir", default=None)

    p_fin = sub.add_parser("finalize", help="Post-process generated image into 80x80 Showdown PNG")
    p_fin.add_argument("input_path")
    p_fin.add_argument("output_path")
    p_fin.add_argument("--max-colors", type=int, default=16)
    p_fin.add_argument("--bottom-pad", type=int, default=1)
    p_fin.add_argument("--flip", action="store_true")

    p_val = sub.add_parser("validate", help="Validate an 80x80 Showdown avatar PNG")
    p_val.add_argument("image_path")

    p_sync = sub.add_parser("sync", help="Update data catalog & Smogon stats from live sources")
    p_sync.add_argument("--dry-run", action="store_true", help="Fetch and diff without writing files")

    args = parser.parse_args()
    if args.cmd == "prompt":
        print(json.dumps(build_nano_banana_prompt(args.description, num_refs=args.refs, include_companion=args.companion, companion_side=args.companion_side), indent=2))
    elif args.cmd == "refs":
        print(json.dumps(find_reference_sprites(args.query, era=args.era, limit=args.limit, download_dir=args.download_dir), indent=2))
    elif args.cmd == "pokemon":
        print(json.dumps(find_pokemon_sprites(args.query, pokemon_type=args.type, shiny=args.shiny, limit=args.limit, download_dir=args.download_dir), indent=2))
    elif args.cmd == "finalize":
        print(json.dumps(finalize_showdown_avatar(args.input_path, args.output_path, max_colors=args.max_colors, bottom_pad=args.bottom_pad, flip_horizontal=args.flip), indent=2))
    elif args.cmd == "validate":
        print(json.dumps(validate_showdown_avatar(args.image_path), indent=2))
    elif args.cmd == "sync":
        print(json.dumps(sync_data(dry_run=args.dry_run), indent=2))
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
