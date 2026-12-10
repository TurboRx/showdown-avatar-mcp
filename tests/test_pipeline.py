"""Unit and pipeline tests for showdown-avatar-mcp."""

from __future__ import annotations

import asyncio
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from showdown_avatar_mcp.catalog import (
    build_nano_banana_prompt,
    find_pokemon_sprites,
    find_reference_sprites,
    load_rules,
)
from showdown_avatar_mcp.processor import finalize_showdown_avatar
from showdown_avatar_mcp.server import mcp
from showdown_avatar_mcp.sync import (
    aggregate_smogon_sheets,
    build_pokemon_catalog,
    classify_trainer_era,
    parse_showdown_trainers_html,
    parse_smogon_customs_links,
)
from showdown_avatar_mcp.validator import validate_showdown_avatar


def _make_synthetic_highres_sprite(path: Path, transparent: bool = False) -> None:
    """Create a 1024x1024 synthetic character with gradients and anti-aliasing."""
    bg = (255, 0, 255, 0) if transparent else (255, 0, 255, 255)
    img = Image.new("RGBA", (1024, 1024), bg)
    draw = ImageDraw.Draw(img)
    # Head, torso, legs, cap, and dark-tinted outline
    draw.ellipse((360, 120, 660, 420), fill=(245, 200, 165, 255), outline=(40, 24, 24, 255), width=14)
    draw.rectangle((340, 410, 680, 740), fill=(45, 95, 200, 255), outline=(20, 35, 75, 255), width=14)
    draw.rectangle((370, 730, 480, 960), fill=(60, 65, 85, 255), outline=(20, 20, 30, 255), width=12)
    draw.rectangle((540, 730, 650, 960), fill=(60, 65, 85, 255), outline=(20, 20, 30, 255), width=12)
    # Add semi-transparent edge pixels to verify binary alpha cleanup
    arr = np.array(img)
    arr[120:130, 500:520, 3] = 90
    Image.fromarray(arr, mode="RGBA").save(path)


def test_rules_and_catalog_loaded() -> None:
    rules = load_rules()
    assert rules["technical_spec"]["width"] == 80
    assert rules["technical_spec"]["height"] == 80

    refs = find_reference_sprites("hoodie cyberpunk gengar", limit=5)
    assert refs["catalog_total"] == 1500
    assert refs["count"] == 5
    assert all(r["url"].endswith(".png") for r in refs["references"])


def test_prompt_builder_enforces_smogon_constraints() -> None:
    res = build_nano_banana_prompt(
        "trainer in dark jacket",
        include_companion="haunter",
        num_refs=3,
    )
    assert "facing LEFT" in res["prompt"]
    assert "3/4" in res["prompt"]
    assert "NO ground line" in res["prompt"]
    assert len(res["reference_sprites"]) == 3


def test_finalize_chroma_background_and_validate(tmp_path: Path) -> None:
    raw = tmp_path / "raw_1024.png"
    out = tmp_path / "avatar_80.png"
    _make_synthetic_highres_sprite(raw, transparent=False)

    res = finalize_showdown_avatar(str(raw), str(out), max_colors=16, bottom_pad=1)
    assert res["background_auto_removed"] is True
    assert Path(res["preview_4x_path"]).is_file()

    val = res["validation"]
    assert val["passed"] is True
    assert val["metrics"]["width"] == 80
    assert val["metrics"]["height"] == 80
    assert val["metrics"]["semi_alpha_pixels"] == 0
    assert val["metrics"]["unique_colors"] <= 16
    assert val["metrics"]["bottom_pad_px"] == 1


def test_finalize_transparent_and_flip(tmp_path: Path) -> None:
    raw = tmp_path / "raw_alpha.png"
    out = tmp_path / "avatar_flipped.png"
    _make_synthetic_highres_sprite(raw, transparent=True)

    res = finalize_showdown_avatar(
        str(raw), str(out), max_colors=16, flip_horizontal=True, save_preview_4x=False
    )
    assert res["background_auto_removed"] is False
    assert res["flipped_horizontal"] is True
    assert res["preview_4x_path"] is None
    assert res["validation"]["passed"] is True


def test_validator_rejects_bad_dimensions_and_blur(tmp_path: Path) -> None:
    bad = tmp_path / "bad.png"
    img = Image.new("RGBA", (120, 120), (255, 0, 0, 120))
    img.save(bad)

    val = validate_showdown_avatar(str(bad))
    assert val["passed"] is False
    assert val["qc_grade"] == "FAIL"
    assert any("80x80" in msg for msg in val["failures"])
    assert any("semi-transparent" in msg for msg in val["failures"])


def test_mcp_server_registers_all_tools() -> None:
    tools = asyncio.run(mcp.list_tools())
    names = {t.name for t in tools}
    assert {
        "get_smogon_avatar_rules",
        "find_reference_sprites_tool",
        "find_pokemon_sprites_tool",
        "build_nano_banana_prompt_tool",
        "finalize_showdown_avatar_tool",
        "validate_showdown_avatar_tool",
    }.issubset(names)


def test_pokemon_catalog_and_trainer_plus_companion_prompt() -> None:
    p = find_pokemon_sprites("gengar", limit=2)
    assert p["catalog_total"] >= 1000
    assert p["pokemon"][0]["id"] == "gengar"
    assert p["pokemon"][0]["gen5_url"].endswith("/sprites/gen5/gengar.png")

    shiny_prompt = build_nano_banana_prompt(
        "dark hoodie trainer",
        include_companion="shiny pikachu",
        num_refs=3,
    )
    assert shiny_prompt["companion_pokemon"][0]["id"] == "pikachu"
    assert any(
        u.endswith("/sprites/gen5-shiny/pikachu.png")
        for u in shiny_prompt["generation_settings"]["reference_image_urls"]
    )
    assert "Pikachu" in shiny_prompt["prompt"]
    assert "shiny coloration" in shiny_prompt["prompt"]
    assert shiny_prompt["avatar_mode"] == "trainer_companion"

    multi_prompt = build_nano_banana_prompt(
        "champion trainer",
        include_companion="lucario, mimikyu, shiny umbreon",
        companion_side="flanking",
    )
    assert multi_prompt["avatar_mode"] == "multi_avatar"
    assert [m["id"] for m in multi_prompt["companion_pokemon"]] == ["lucario", "mimikyu", "umbreon"]
    assert "MULTI-AVATAR COMPOSITION (1 Trainer + 3" in multi_prompt["prompt"]
    assert any(
        u.endswith("/sprites/gen5-shiny/umbreon.png")
        for u in multi_prompt["generation_settings"]["reference_image_urls"]
    )

    left_custom = build_nano_banana_prompt(
        "grand champion in black crimson cape",
        include_companion="custom shadow dragon",
        companion_side="left",
    )
    assert "LEFT side" in left_custom["prompt"]
    assert "custom shadow dragon" in left_custom["prompt"]


def test_quantization_preserves_contrast_and_clears_enclosed_chroma(tmp_path: Path) -> None:
    """Ensure int32 distance avoids dark/yellow color flips and removes enclosed chroma holes."""
    raw = tmp_path / "contrast_1024.png"
    out = tmp_path / "contrast_80.png"
    img = Image.new("RGBA", (1024, 1024), (255, 0, 255, 255))
    draw = ImageDraw.Draw(img)
    # Dark navy body + bright yellow jacket + small blue visor + 16+ shade variation
    for i in range(18):
        shade = 24 + i
        draw.rectangle((360 + i * 2, 160, 660 - i * 2, 960), fill=(shade, shade + 4, shade + 18, 255))
    draw.rectangle((400, 320, 620, 560), fill=(245, 210, 60, 255))
    draw.rectangle((440, 220, 580, 265), fill=(70, 155, 220, 255))
    # Enclosed magenta loop inside torso
    draw.rectangle((480, 620, 540, 700), fill=(255, 0, 255, 255))
    img.save(raw)

    res = finalize_showdown_avatar(str(raw), str(out), max_colors=16, save_preview_4x=False)
    assert res["validation"]["passed"] is True
    arr = np.array(Image.open(out).convert("RGBA"))
    # Bottom dark navy region stays dark navy (not overflow-flipped to bright yellow), enclosed hole (y~48..54) is transparent.
    assert int(arr[65, 40, 0]) < 80
    assert arr[65, 40, 3] == 255
    assert int(np.sum(arr[47:56, 37:44, 3] == 0)) >= 4


def test_sync_parsers_and_classifier() -> None:
    assert classify_trainer_era("hilbert") == "gen5_or_standard"
    assert classify_trainer_era("dawn-gen4pt") == "gen4"
    assert classify_trainer_era("steven-masters5") == "masters_custom_pixel"

    all_html = """
    <figure id="hilbert.png"><img src="hilbert.png"/><figcaption><a href="hilbert.png">hilbert</a></figcaption></figure>
    <figure id="willem.png"><img src="willem.png"/><figcaption><a href="willem.png">willem</a><br />by kyledove</figcaption></figure>
    """
    recent_html = '<figure id="willem.png"><figcaption><a href="willem.png">willem</a></figcaption></figure>'
    cat = parse_showdown_trainers_html(all_html, recent_html)
    assert cat["total_sprites"] == 2
    assert cat["credited_sprites"] == 1
    assert cat["recent_sprites"] == 1
    by_id = {s["id"]: s for s in cat["sprites"]}
    assert by_id["willem"]["recent"] is True
    assert by_id["willem"]["artist"] == "kyledove"
    assert by_id["hilbert"]["recent"] is False

    smogon_html = '<a href="//docs.google.com/spreadsheets/d/e/SHEET123/pubhtml?gid=0&single=true">link</a>'
    links = parse_smogon_customs_links(smogon_html)
    assert links == [("personal", "SHEET123", "0")]

    csv_text = "User,Avatar,Artist,Artist 2,Small Mod,From Scratch\nalice,,Clem,???,1,\nbob,,Clem,Brumirage,,1\n"
    stats = aggregate_smogon_sheets({"personal": csv_text}, pubhtml_imgs=["https://example.com/a.png"])
    assert stats["total_rows"] == 2
    assert stats["top_artists"] == [["Clem", 2], ["Brumirage", 1]]
    assert stats["creation_types_personal_and_indexed"] == {"From Scratch": 1, "Small Mod": 1}
    assert stats["pubhtml_sheet_img_count"] == 1

    poke = build_pokemon_catalog(
        {
            "gengar": {"num": 94, "name": "Gengar", "types": ["Ghost", "Poison"], "color": "Purple"},
            "gengarmega": {"num": 94, "name": "Gengar-Mega", "baseSpecies": "Gengar", "forme": "Mega", "types": ["Ghost", "Poison"]},
            "missingno": {"num": 0, "name": "MissingNo."},
        },
        gen5_html='<a href="./gengar.png">gengar.png</a><a href="./gengar-mega.png">gengar-mega.png</a>',
        shiny_html='<a href="./gengar.png">gengar.png</a>',
    )
    assert poke["total_pokemon"] == 2
    assert poke["pokemon"][0]["shiny_url"].endswith("/gengar.png")
    assert poke["pokemon"][1]["sprite_file"] == "gengar-mega.png"
    assert poke["pokemon"][1]["shiny_url"] is None
