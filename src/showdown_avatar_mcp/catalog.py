"""Smogon rules loader, Showdown sprite catalog search, and Nano Banana prompt builder."""

from __future__ import annotations

import json
import re
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"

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
    return json.loads((DATA_DIR / "smogon_rules.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    """Load indexed official Pokemon Showdown trainer sprites."""
    return json.loads(
        (DATA_DIR / "trainer_sprites_catalog.json").read_text(encoding="utf-8")
    )


@lru_cache(maxsize=1)
def load_pokemon_catalog() -> dict[str, Any]:
    """Load indexed Showdown Pokedex species and Gen-5 sprite metadata."""
    path = DATA_DIR / "pokemon_catalog.json"
    if not path.is_file():
        return {"total_pokemon": 0, "pokemon": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _download_sprite(url: str, target: Path) -> str:
    """Download a public Showdown sprite PNG once if not already cached locally."""
    if not target.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "showdown-avatar-mcp/0.1"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            target.write_bytes(resp.read())
    return str(target)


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
            local = _download_sprite(sp["url"], dest / sp["file"])
            sp["local_path"] = local
            downloaded_paths.append(local)

    return {
        "query": query,
        "era_filter": era,
        "catalog_total": catalog["total_sprites"],
        "count": len(selected),
        "references": selected,
        "downloaded_paths": downloaded_paths,
    }


def find_pokemon_sprites(
    query: str = "",
    pokemon_type: str = "",
    shiny: bool = False,
    limit: int = 5,
    download_dir: str | None = None,
) -> dict[str, Any]:
    """Search Showdown Pokedex species and Gen-5 pixel sprites for companion Pokémon."""
    catalog = load_pokemon_catalog()
    entries: list[dict[str, Any]] = catalog.get("pokemon", [])
    tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", query.lower())
        if t not in STOPWORDS and t != "shiny"
    ]
    type_filter = pokemon_type.strip().lower()
    want_forme = any(
        k in tokens for k in ("mega", "alola", "galar", "hisui", "paldea", "gmax", "therian", "origin")
    )

    scored: list[tuple[float, dict[str, Any]]] = []
    for mon in entries:
        types_lower = [t.lower() for t in mon.get("types", [])]
        if type_filter and type_filter not in types_lower:
            continue

        mid = mon["id"].lower()
        name_l = mon["name"].lower()
        color_l = (mon.get("color") or "").lower()
        num_str = str(mon.get("num", ""))

        score = 0.0
        for tok in tokens:
            if tok in (mid, name_l, num_str):
                score += 12.0
            elif tok in mid or tok in name_l:
                score += 5.0
            if tok in types_lower:
                score += 3.0
            if tok == color_l:
                score += 1.5
        if tokens and score == 0.0:
            continue
        if not want_forme and not mon.get("forme"):
            score += 1.0
        scored.append((score, mon))

    scored.sort(key=lambda pair: (-pair[0], pair[1].get("num", 9999), pair[1]["id"]))
    selected = []
    downloaded_paths: list[str] = []
    dest = Path(download_dir).expanduser().resolve() if download_dir else None
    if dest:
        dest.mkdir(parents=True, exist_ok=True)

    for sc, mon in scored[: max(1, min(limit, 12))]:
        item = dict(mon, match_score=round(sc, 2))
        chosen_url = (
            mon.get("shiny_url") if (shiny and mon.get("shiny_url")) else mon.get("gen5_url")
        )
        item["selected_url"] = chosen_url
        if dest and chosen_url:
            fname = f"{'shiny-' if shiny and mon.get('shiny_url') else ''}{mon['sprite_file']}"
            local = _download_sprite(chosen_url, dest / fname)
            item["local_path"] = local
            downloaded_paths.append(local)
        selected.append(item)

    return {
        "query": query,
        "pokemon_type": pokemon_type,
        "shiny": shiny,
        "catalog_total": catalog.get("total_pokemon", 0),
        "count": len(selected),
        "pokemon": selected,
        "downloaded_paths": downloaded_paths,
    }


def _parse_companion_entries(include_companion: str) -> list[str]:
    """Split comma/plus/ampersand-separated companion Pokemon specifications."""
    raw_parts = re.split(r"[,+&;]|\band\b", include_companion.strip(), flags=re.IGNORECASE)
    return [part.strip() for part in raw_parts if part.strip()]


def build_nano_banana_prompt(
    character_description: str,
    pose_hint: str = "standing in a 3/4 view facing LEFT",
    style_era: str = "gen5",
    num_refs: int = 4,
    include_companion: str = "",
    companion_side: str = "auto",
) -> dict[str, Any]:
    """Build a Smogon-compliant Nano Banana 3 prompt for solo, Trainer+Pokemon, or multi-avatar sprites."""
    era_filter = "gen5_or_standard" if style_era.lower() in ("gen5", "bw", "bw2") else "all"
    ref_query = f"{character_description} {include_companion}".strip()
    refs = find_reference_sprites(query=ref_query, era=era_filter, limit=num_refs)
    rules = load_rules()
    tech = rules["technical_spec"]

    companion_specs = _parse_companion_entries(include_companion) if include_companion.strip() else []
    companion_matches: list[dict[str, Any]] = []
    companion_labels: list[str] = []

    for spec in companion_specs[:4]:
        is_shiny = "shiny" in spec.lower()
        is_custom = "custom" in spec.lower()
        poke_res = find_pokemon_sprites(query=spec, shiny=is_shiny, limit=1)
        if poke_res["pokemon"]:
            mon = poke_res["pokemon"][0]
            companion_matches.append(mon)
            if is_custom:
                companion_labels.append(spec)
            else:
                companion_labels.append(
                    f"{mon['name']} (shiny coloration)" if is_shiny else mon["name"]
                )
        else:
            companion_labels.append(spec)

    side = companion_side.strip().lower()
    if side == "left":
        placement_text = "positioned prominently on the LEFT side beside the trainer, both facing LEFT"
    elif side == "right":
        placement_text = "positioned beside/behind on the RIGHT side of the trainer"
    elif side == "flanking" or len(companion_specs) >= 2:
        placement_text = "arranged in a balanced left/right/shoulder multi-avatar formation around the trainer"
    else:
        placement_text = "beside/behind the trainer"

    if len(companion_specs) >= 2:
        avatar_mode = "multi_avatar"
        companion_clause = (
            f" MULTI-AVATAR COMPOSITION (1 Trainer + {len(companion_specs)} Pokémon): include "
            f"{', '.join(companion_labels)} {placement_text} in matching Gen 5 pixel-art style. "
            "Overlap companions tightly around the full-height trainer (never leave wide empty gaps "
            "or far-outstretched limbs that shrink height) so all figures remain crisp inside 80x80."
        )
        target_colors = 20
    elif len(companion_specs) == 1:
        avatar_mode = "trainer_companion"
        companion_clause = (
            f" Include companion Pokémon {companion_labels[0]} {placement_text} in matching "
            "Gen 5 pixel-art style; overlap tightly beside/behind the full-height trainer so combined width "
            "stays narrower than height (~58-70px wide x 74px tall) and trainer's face stays sharp and full-size."
        )
        target_colors = tech["target_palette_colors"]["ideal_gen5_max"]
    else:
        avatar_mode = "solo_trainer"
        companion_clause = ""
        target_colors = tech["target_palette_colors"]["ideal_gen5_max"]

    width_note = (
        "compact tall composition (height >= width, ~68-76px wide x ~74px tall)"
        if avatar_mode != "solo_trainer"
        else "character occupies ~74 out of 80 virtual grid rows"
    )

    prompt = (
        "Single full-body Pokemon Showdown custom trainer avatar sprite on a completely flat, solid, "
        "uniform magenta (#FF00FF) or pure transparent background, matching the attached official "
        "Pokemon Gen 5 (Black 2 / White 2) Nintendo DS pixel-art trainer sprites.\n\n"
        f"SUBJECT: {character_description.strip()}.{companion_clause}\n"
        f"POSE & FRAMING: {pose_hint.strip()}, viewed at a 3/4 isometric angle, facing LEFT "
        f"(looking toward the left side of the image as in Pokemon Showdown battles). Centered horizontally, "
        f"{width_note} with feet touching near the bottom row (1px bottom margin) "
        "and ~5px top margin so hair/hat/horns are never clipped.\n"
        "STRICT PIXEL-ART CONSTRAINTS:\n"
        "- Render on a strict, uniform 80x80 virtual pixel grid (square crisp pixels, NO mixels, NO smooth gradients, NO anti-aliasing).\n"
        "- Strict 1-pixel outlines using selective outlining (sel-out): dark colored shades of each region; use pure black ONLY in deepest shadows or overlapping folds.\n"
        f"- Limited {target_colors}-color palette (max 3-4 shades per color family: highlight, base, shadow, dark outline) with single consistent TOP-LEFT light source.\n"
        "- Clean cel-shading only (NO pillow shading, NO color banding, NO dithering blur).\n"
        "- NO ground line, NO floor shadow, NO platform, NO pedestal, NO text, NO borders, NO background effects."
    )

    negative_prompt = (
        "anti-aliasing, soft blur, painterly shading, pillow shading, mixed pixel sizes (mixels), "
        "front-facing symmetric mugshot, facing right, floor shadow, ground ellipse, terrain platform, "
        "scenic background, busy effects, pure black thick outlines everywhere, >32 colors, watermark, text"
    )

    ref_urls = [r["url"] for r in refs["references"]]
    for mon in companion_matches:
        url = mon.get("selected_url")
        if url and url not in ref_urls:
            ref_urls.append(url)

    return {
        "avatar_mode": avatar_mode,
        "companion_side": side,
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "generation_settings": {
            "recommended_model": "Nano Banana 3 (Gemini image generation)",
            "aspect_ratio": "1:1",
            "native_resolution": "1K (1024x1024) -> post-process to 80x80 via finalize_showdown_avatar",
            "prefer_transparent_alpha": True,
            "fallback_chroma_bg": "#FF00FF (if generator flattens alpha, processor removes uniform border)",
            "reference_image_urls": ref_urls,
        },
        "reference_sprites": refs["references"],
        "companion_pokemon": companion_matches,
        "post_process_targets": {
            "size": f"{tech['width']}x{tech['height']}",
            "max_colors": target_colors,
            "bottom_pad_px": 1,
        },
    }
