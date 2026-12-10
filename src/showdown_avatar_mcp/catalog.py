"""Smogon rules loader, Showdown sprite catalog search, and Nano Banana prompt builder."""

from __future__ import annotations

import json
import re
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RESEARCH_DIR = REPO_ROOT / "research"

STOPWORDS = frozenset(
    {
        "in",
        "an",
        "the",
        "and",
        "or",
        "with",
        "of",
        "to",
        "for",
        "on",
        "at",
        "by",
        "as",
        "from",
        "into",
        "wearing",
        "holding",
        "type",
        "trainer",
        "custom",
        "avatar",
        "sprite",
    }
)

# Map common character concepts to real Pokemon Showdown trainer sprite IDs.
ARCHETYPE_SYNONYMS: dict[str, tuple[str, ...]] = {
    "hoodie": ("hilbert", "nate", "hugh", "grimsley", "guzma", "gladion"),
    "cyberpunk": ("colress", "elesa", "teamstar", "penny", "mira", "n"),
    "neon": ("elesa", "roxie", "piers", "marnie", "iono"),
    "electric": ("elesa", "volkner", "clemont", "wattson", "lt-surge", "iono"),
    "fire": ("flannery", "chili", "malva", "kiawe", "kabu", "blaine"),
    "water": ("marlon", "misty", "crasherwake", "wallace", "nessa", "lana"),
    "grass": ("erika", "gardenia", "cilan", "mallow", "milo", "brassius"),
    "ice": ("brycen", "candice", "pryce", "wulfric", "melony", "grusha"),
    "dragon": ("iris", "drayden", "lance", "clair", "zinnia", "raihan"),
    "steel": ("jasmine", "byron", "wikstrom", "molayne", "peony", "poppy"),
    "poison": ("koga", "janine", "roxie", "plumeria", "klara", "atticus"),
    "psychic": ("sabrina", "caitlin", "tate", "liza", "olympia", "tulip"),
    "fairy": ("valerie", "opal", "bede", "mina", "ortega"),
    "fighting": ("marshal", "maylene", "brawly", "bea", "korrina", "eri"),
    "rock": ("roark", "brock", "roxanne", "grant", "olivia", "gordie"),
    "bug": ("burgh", "bugsy", "aaron", "viola", "guzma", "katy"),
    "flying": ("skyla", "falkner", "winona", "kahili", "larry"),
    "ninja": ("ninjaboy", "koga", "janine", "attila", "shadowtriad"),
    "wizard": ("psychic", "hexmaniac", "fantina", "olympia", "shauntal"),
    "mage": ("psychic", "hexmaniac", "caitlin", "sabrina"),
    "ghost": ("shauntal", "hexmaniac", "morty", "acerola", "allister"),
    "gengar": ("morty", "hexmaniac", "allister", "agatha"),
    "dark": ("grimsley", "piers", "marnie", "n", "nanu", "sidney"),
    "knight": ("wikstrom", "lance", "steven", "siebold", "cynthia"),
    "scientist": ("scientist", "colress", "faba", "burnet", "arven"),
    "researcher": ("colress", "burnet", "faba", "scientist", "juniper"),
    "leader": ("elesa", "skyla", "burgh", "clay", "chilis", "volkner"),
    "cool": ("acetrainer", "red", "blue", "steven", "n", "cynthia", "hilbert"),
    "girl": ("hilda", "rosa", "dawn", "may", "serena", "acetrainerf", "skyla"),
    "boy": ("hilbert", "nate", "red", "lucas", "brendan", "acetrainer", "youngster"),
    "cap": ("hilbert", "red", "nate", "youngster", "calem"),
    "hat": ("hilbert", "hilda", "n", "red", "leaf", "rosa", "lyra"),
    "suit": ("grimsley", "giovanni", "larry", "steven", "colress"),
    "coat": ("cynthia", "steven", "colress", "lance", "n", "looker"),
    "jacket": ("hilbert", "nate", "hugh", "chilis", "leon"),
    "goggles": ("elesa", "brendan", "may", "colress", "hilbert"),
    "glasses": ("shauntal", "chilis", "colress", "caitlin", "penny"),
    "sunglasses": ("grimsley", "kukui", "guzma", "giovanni"),
    "music": ("roxie", "piers", "ryme", "miku"),
    "pokemon": ("iris", "n", "red", "cynthia", "steven", "acerola"),
}

DEFAULT_GEN5_ANCHORS = ("hilbert", "hilda", "n", "acetrainer", "acetrainerf", "colress")


@lru_cache(maxsize=1)
def load_rules() -> dict[str, Any]:
    """Load Smogon Custom Avatar rules and pixel benchmarks."""
    return json.loads((RESEARCH_DIR / "smogon_rules.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    """Load indexed official Pokemon Showdown trainer sprites."""
    return json.loads(
        (RESEARCH_DIR / "trainer_sprites_catalog.json").read_text(encoding="utf-8")
    )


def find_reference_sprites(
    query: str = "",
    era: str = "gen5_or_standard",
    limit: int = 5,
    only_credited: bool = False,
    download_dir: str | None = None,
) -> dict[str, Any]:
    """Rank and optionally download official Showdown trainer sprites as style references."""
    catalog = load_catalog()
    sprites: list[dict[str, Any]] = catalog["sprites"]
    tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", query.lower())
        if (len(t) >= 3 or t == "n") and t not in STOPWORDS
    ]

    boosted_ids: set[str] = set()
    for tok in tokens:
        boosted_ids.update(ARCHETYPE_SYNONYMS.get(tok, ()))

    scored: list[tuple[float, dict[str, Any]]] = []
    for sp in sprites:
        if era != "all" and sp["era"] != era:
            continue
        if only_credited and not sp.get("artist"):
            continue

        sid = sp["id"].lower()
        score = 0.0
        for tok in tokens:
            if tok == sid:
                score += 10.0
            elif tok in sid:
                score += 4.0
        if sid in boosted_ids:
            score += 3.0
        if sid.split("-")[0] in boosted_ids:
            score += 2.0
        if sid in DEFAULT_GEN5_ANCHORS:
            score += 0.5
        if sp.get("recent"):
            score += 0.25
        if sp.get("artist"):
            score += 0.2
        scored.append((score, sp))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    selected = [dict(sp, match_score=round(sc, 2)) for sc, sp in scored[: max(1, min(limit, 14))]]

    downloaded_paths: list[str] = []
    if download_dir:
        dest = Path(download_dir).expanduser().resolve()
        dest.mkdir(parents=True, exist_ok=True)
        for sp in selected:
            target = dest / sp["file"]
            if not target.exists():
                req = urllib.request.Request(
                    sp["url"], headers={"User-Agent": "showdown-avatar-mcp/0.1"}
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    target.write_bytes(resp.read())
            sp["local_path"] = str(target)
            downloaded_paths.append(str(target))

    return {
        "query": query,
        "era_filter": era,
        "catalog_total": catalog["total_sprites"],
        "count": len(selected),
        "references": selected,
        "downloaded_paths": downloaded_paths,
    }


def build_nano_banana_prompt(
    character_description: str,
    pose_hint: str = "standing in a 3/4 view facing LEFT",
    style_era: str = "gen5",
    num_refs: int = 4,
    include_companion: str = "",
) -> dict[str, Any]:
    """Build a Smogon-compliant Nano Banana 3 prompt plus matching Showdown references."""
    era_filter = "gen5_or_standard" if style_era.lower() in ("gen5", "bw", "bw2") else "all"
    ref_query = f"{character_description} {include_companion}".strip()
    refs = find_reference_sprites(query=ref_query, era=era_filter, limit=num_refs)
    rules = load_rules()
    tech = rules["technical_spec"]

    companion_clause = (
        f" Include a small companion element ({include_companion.strip()}) balanced cleanly inside the frame."
        if include_companion.strip()
        else ""
    )

    prompt = (
        "Single full-body Pokemon Showdown custom trainer avatar sprite on a completely flat, solid, "
        "uniform magenta (#FF00FF) or pure transparent background, matching the attached official "
        "Pokemon Gen 5 (Black 2 / White 2) Nintendo DS pixel-art trainer sprites.\n\n"
        f"SUBJECT: {character_description.strip()}.{companion_clause}\n"
        f"POSE & FRAMING: {pose_hint.strip()}, viewed at a 3/4 isometric angle, facing LEFT "
        "(looking toward the left side of the image as in Pokemon Showdown battles). Centered horizontally, "
        "character occupies ~74 out of 80 virtual grid rows with feet touching near the bottom row (1px bottom margin) "
        "and ~5px top margin so hair/hat are never clipped.\n"
        "STRICT PIXEL-ART CONSTRAINTS:\n"
        "- Render on a strict, uniform 80x80 virtual pixel grid (square crisp pixels, NO mixels, NO smooth gradients, NO anti-aliasing).\n"
        "- Strict 1-pixel outlines using selective outlining (sel-out): dark colored shades of each region; use pure black ONLY in deepest shadows or overlapping folds.\n"
        "- Limited 15-color palette (max 3-4 shades per color family: highlight, base, shadow, dark outline) with single consistent TOP-LEFT light source.\n"
        "- Clean cel-shading only (NO pillow shading, NO color banding, NO dithering blur).\n"
        "- NO ground line, NO floor shadow, NO platform, NO pedestal, NO text, NO borders, NO background effects."
    )

    negative_prompt = (
        "anti-aliasing, soft blur, painterly shading, pillow shading, mixed pixel sizes (mixels), "
        "front-facing symmetric mugshot, facing right, floor shadow, ground ellipse, terrain platform, "
        "scenic background, busy effects, pure black thick outlines everywhere, >32 colors, watermark, text"
    )

    return {
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "generation_settings": {
            "recommended_model": "Nano Banana 3 (Gemini image generation)",
            "aspect_ratio": "1:1",
            "native_resolution": "1K (1024x1024) -> post-process to 80x80 via finalize_showdown_avatar",
            "prefer_transparent_alpha": True,
            "fallback_chroma_bg": "#FF00FF (if generator flattens alpha, processor removes uniform border)",
            "reference_image_urls": [r["url"] for r in refs["references"]],
        },
        "reference_sprites": refs["references"],
        "post_process_targets": {
            "size": f"{tech['width']}x{tech['height']}",
            "max_colors": tech["target_palette_colors"]["ideal_gen5_max"],
            "bottom_pad_px": 1,
        },
    }
