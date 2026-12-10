"""Sync utilities to keep datasets updated from Showdown and Smogon."""

from __future__ import annotations

import csv
import html as html_lib
import io
import json
import re
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

from .catalog import DATA_DIR, load_catalog, load_pokemon_catalog

SHOWDOWN_TRAINERS_URL = "https://play.pokemonshowdown.com/sprites/trainers/"
SHOWDOWN_RECENT_URL = "https://play.pokemonshowdown.com/sprites/trainers/?view=sprites&filter=recent"
SHOWDOWN_POKEDEX_URL = "https://play.pokemonshowdown.com/data/pokedex.json"
SHOWDOWN_GEN5_SPRITES_URL = "https://play.pokemonshowdown.com/sprites/gen5/"
SHOWDOWN_GEN5_SHINY_URL = "https://play.pokemonshowdown.com/sprites/gen5-shiny/"
SMOGON_CUSTOMS_URL = "https://www.smogon.com/smeargle/customs/"

USER_AGENT = "showdown-avatar-mcp/0.1 (+https://github.com/TurboRx/showdown-avatar-mcp)"

DEFAULT_SHEET_NAMES: tuple[str, ...] = (
    "personal",
    "wcop",
    "spl",
    "ssd_scl",
    "rbtt",
    "tour_prize",
    "miscellaneous",
)

CREATION_TYPE_COLUMNS: tuple[tuple[str, str], ...] = (
    ("No Edits", "No Edits"),
    ("No Edits / Re-Used", "No Edits"),
    ("Recolor", "Recolor"),
    ("Small Mod", "Small Mod"),
    ("Alteration to One Sprite", "Alteration to One Sprite"),
    ("Fusion / Alteration to Both Sprites", "Fusion / Alteration to Both Sprites"),
    ("From Scratch", "From Scratch"),
)

_FIGURE_RE = re.compile(
    r'<figure\s+id="([^"]+\.png)">.*?<figcaption><a\s+href="[^"]+">([^<]+)</a>'
    r"(?:\s*<br\s*/?>\s*by\s+([^<]+))?</figcaption>",
    re.IGNORECASE | re.DOTALL,
)


def _fetch_text(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def classify_trainer_era(sprite_id: str) -> str:
    """Classify a Showdown trainer sprite ID into its era/source bucket."""
    if re.search(r"-gen1(?:rb)?$", sprite_id):
        return "gen1"
    if re.search(r"-gen2$", sprite_id):
        return "gen2"
    if re.search(r"-gen3(?:rs|jp|frlg)?$", sprite_id):
        return "gen3"
    if re.search(r"-gen4(?:dp|pt)?$", sprite_id):
        return "gen4"
    if re.search(r"-gen5(?:bw2?)?$", sprite_id):
        return "gen5"
    if re.search(r"-gen6(?:xy|oras)?$", sprite_id):
        return "gen6_custom_pixel"
    if re.search(r"-gen7$", sprite_id):
        return "gen7_custom_pixel"
    if re.search(r"-gen8$", sprite_id):
        return "gen8_custom_pixel"
    if re.search(r"-gen9$", sprite_id):
        return "gen9_custom_pixel"
    if "-masters" in sprite_id:
        return "masters_custom_pixel"
    if "-conquest" in sprite_id:
        return "conquest"
    if "-lgpe" in sprite_id:
        return "lgpe"
    if "-unite" in sprite_id:
        return "unite"
    if "-" in sprite_id:
        return "variant"
    return "gen5_or_standard"


def parse_showdown_trainers_html(all_html: str, recent_html: str) -> dict[str, Any]:
    """Parse Showdown's trainer directory HTML into trainer_sprites_catalog.json schema."""
    recent_files = {
        html_lib.unescape(match.group(1)).strip()
        for match in _FIGURE_RE.finditer(recent_html)
    }

    sprites_by_file: dict[str, dict[str, Any]] = {}
    for match in _FIGURE_RE.finditer(all_html):
        fname = html_lib.unescape(match.group(1)).strip()
        sid = html_lib.unescape(match.group(2)).strip() or fname[:-4]
        raw_artist = match.group(3)
        artist = html_lib.unescape(raw_artist).strip() if raw_artist else None
        if artist == "":
            artist = None

        sprites_by_file[fname] = {
            "id": sid,
            "file": fname,
            "url": f"{SHOWDOWN_TRAINERS_URL}{fname}",
            "era": classify_trainer_era(sid),
            "artist": artist,
            "recent": fname in recent_files,
        }

    sprites = sorted(sprites_by_file.values(), key=lambda item: item["file"])
    era_counter = Counter(item["era"] for item in sprites)
    era_counts = dict(sorted(era_counter.items(), key=lambda kv: (-kv[1], kv[0])))

    return {
        "source": SHOWDOWN_TRAINERS_URL,
        "total_sprites": len(sprites),
        "credited_sprites": sum(1 for item in sprites if item["artist"]),
        "recent_sprites": sum(1 for item in sprites if item["recent"]),
        "era_counts": era_counts,
        "sprites": sprites,
    }


def parse_smogon_customs_links(html: str) -> list[tuple[str, str, str]]:
    """Extract (sheet_name, sheet_id, gid) entries from Smogon's Custom Avatars index."""
    raw_links = re.findall(
        r"docs\.google\.com/spreadsheets/d/e/([^/]+)/pubhtml\?gid=(\d+)", html
    )
    results: list[tuple[str, str, str]] = []
    seen_gids: set[str] = set()
    for idx, (sheet_id, gid) in enumerate(raw_links):
        if gid in seen_gids:
            continue
        seen_gids.add(gid)
        name = DEFAULT_SHEET_NAMES[idx] if idx < len(DEFAULT_SHEET_NAMES) else f"sheet_{idx + 1}"
        results.append((name, sheet_id, gid))
    return results


def _is_truthy_marker(val: str) -> bool:
    clean = val.strip().lower()
    if not clean or clean in {"0", "false", "no", "-", "n/a"}:
        return False
    return True


def aggregate_smogon_sheets(
    sheet_csvs: dict[str, str],
    pubhtml_imgs: list[str] | None = None,
) -> dict[str, Any]:
    """Aggregate row counts, top spriters, and creation-type totals from Smogon CSVs."""
    sheet_counts: dict[str, int] = {}
    artist_counts: Counter[str] = Counter()
    creation_counts: Counter[str] = Counter()

    for name, csv_text in sheet_csvs.items():
        rows = list(csv.reader(io.StringIO(csv_text)))
        hdr_idx = next(
            (i for i, row in enumerate(rows[:6]) if any(c.strip().lower() == "artist" for c in row)),
            0,
        )
        hdr = [c.strip() for c in rows[hdr_idx]] if rows else []
        data_rows = [r for r in rows[hdr_idx + 1 :] if any(c.strip() for c in r)]
        sheet_counts[name] = len(data_rows)

        artist_cols = [
            i for i, col in enumerate(hdr) if col.lower() in {"artist", "artist 2"}
        ]
        # Only take the first occurrence of each creation-type column (First Artist block).
        creation_col_map: dict[int, str] = {}
        seen_labels: set[str] = set()
        for idx, col in enumerate(hdr):
            for col_name, canonical in CREATION_TYPE_COLUMNS:
                if col == col_name and canonical not in seen_labels:
                    creation_col_map[idx] = canonical
                    seen_labels.add(canonical)
                    break

        for row in data_rows:
            for col_idx in artist_cols:
                if col_idx < len(row):
                    artist = row[col_idx].strip()
                    if (
                        artist
                        and artist.strip("?- ").strip()
                        and artist.lower() not in {"unknown", "n/a", "none", "tbd"}
                    ):
                        artist_counts[artist] += 1

            for col_idx, canonical in creation_col_map.items():
                if col_idx < len(row) and _is_truthy_marker(row[col_idx]):
                    creation_counts[canonical] += 1

    imgs = pubhtml_imgs or []
    return {
        "sheets": sheet_counts,
        "total_rows": sum(sheet_counts.values()),
        "top_artists": [[name, count] for name, count in artist_counts.most_common(20)],
        "creation_types_personal_and_indexed": dict(
            sorted(creation_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        ),
        "pubhtml_sheet_img_count": len(imgs),
        "pubhtml_sheet_img_sample": imgs[:5],
    }


def _to_pokemon_sprite_id(dex_key: str, entry: dict[str, Any]) -> str:
    base = entry.get("baseSpecies")
    forme = entry.get("forme")
    if base and forme:
        b = re.sub(r"[^a-z0-9]", "", base.lower())
        f = re.sub(r"[^a-z0-9]", "", forme.lower())
        return f"{b}-{f}"
    return dex_key


def build_pokemon_catalog(
    pokedex: dict[str, Any],
    gen5_html: str,
    shiny_html: str,
) -> dict[str, Any]:
    """Cross-join Showdown pokedex.json with static Gen-5 and Gen-5 shiny sprite directories."""
    gen5_files = set(re.findall(r'href="\./([a-z0-9-]+\.png)"', gen5_html))
    shiny_files = set(re.findall(r'href="\./([a-z0-9-]+\.png)"', shiny_html))

    items: list[dict[str, Any]] = []
    for dex_key, entry in pokedex.items():
        num = int(entry.get("num", 0) or 0)
        if num <= 0:
            continue
        sid = _to_pokemon_sprite_id(dex_key, entry)
        fname = f"{sid}.png"
        if fname not in gen5_files and f"{dex_key}.png" in gen5_files:
            fname = f"{dex_key}.png"
        if fname not in gen5_files:
            continue

        items.append(
            {
                "id": dex_key,
                "name": entry.get("name", dex_key),
                "num": num,
                "types": entry.get("types", []),
                "color": entry.get("color"),
                "base_species": entry.get("baseSpecies"),
                "forme": entry.get("forme"),
                "sprite_file": fname,
                "gen5_url": f"{SHOWDOWN_GEN5_SPRITES_URL}{fname}",
                "shiny_url": f"{SHOWDOWN_GEN5_SHINY_URL}{fname}" if fname in shiny_files else None,
            }
        )

    items.sort(key=lambda item: (item["num"], item["id"]))
    return {
        "source": [SHOWDOWN_POKEDEX_URL, SHOWDOWN_GEN5_SPRITES_URL],
        "total_pokemon": len(items),
        "pokemon": items,
    }


def sync_data(
    output_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fetch latest Showdown trainer/Pokemon sprites and Smogon Custom Avatar sheet statistics."""
    target_dir = (output_dir or DATA_DIR).resolve()
    catalog_path = target_dir / "trainer_sprites_catalog.json"
    pokemon_path = target_dir / "pokemon_catalog.json"
    stats_path = target_dir / "smogon_ca_stats.json"

    prev_catalog = (
        json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.is_file() else {}
    )
    prev_pokemon = (
        json.loads(pokemon_path.read_text(encoding="utf-8")) if pokemon_path.is_file() else {}
    )
    prev_stats = (
        json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.is_file() else {}
    )

    all_html = _fetch_text(SHOWDOWN_TRAINERS_URL)
    recent_html = _fetch_text(SHOWDOWN_RECENT_URL)
    new_catalog = parse_showdown_trainers_html(all_html, recent_html)
    if new_catalog["total_sprites"] < 100:
        raise RuntimeError(
            f"Unexpectedly low sprite count parsed ({new_catalog['total_sprites']}); aborting overwrite."
        )

    pokedex = json.loads(_fetch_text(SHOWDOWN_POKEDEX_URL))
    gen5_html = _fetch_text(SHOWDOWN_GEN5_SPRITES_URL)
    shiny_html = _fetch_text(SHOWDOWN_GEN5_SHINY_URL)
    new_pokemon = build_pokemon_catalog(pokedex, gen5_html, shiny_html)
    if new_pokemon["total_pokemon"] < 500:
        raise RuntimeError(
            f"Unexpectedly low Pokemon sprite count parsed ({new_pokemon['total_pokemon']}); aborting overwrite."
        )

    smogon_html = _fetch_text(SMOGON_CUSTOMS_URL)
    sheet_defs = parse_smogon_customs_links(smogon_html)
    sheet_csvs: dict[str, str] = {}
    pubhtml_imgs: list[str] = []

    for name, sheet_id, gid in sheet_defs:
        csv_url = (
            f"https://docs.google.com/spreadsheets/d/e/{sheet_id}/pub"
            f"?gid={gid}&single=true&output=csv"
        )
        sheet_csvs[name] = _fetch_text(csv_url)
        if name == "personal":
            pub_url = (
                f"https://docs.google.com/spreadsheets/d/e/{sheet_id}/pubhtml"
                f"?gid={gid}&single=true"
            )
            try:
                pub_html = _fetch_text(pub_url)
                pubhtml_imgs = re.findall(
                    r"https://docs\.google\.com/sheets-images-rt/[^\s\"'<>]+",
                    pub_html,
                )
            except Exception:
                pubhtml_imgs = prev_stats.get("pubhtml_sheet_img_sample", [])

    new_stats = aggregate_smogon_sheets(sheet_csvs, pubhtml_imgs=pubhtml_imgs)

    if not pubhtml_imgs and prev_stats.get("pubhtml_sheet_img_count"):
        new_stats["pubhtml_sheet_img_count"] = prev_stats["pubhtml_sheet_img_count"]
        new_stats["pubhtml_sheet_img_sample"] = prev_stats.get("pubhtml_sheet_img_sample", [])

    prev_ids = {s["id"] for s in prev_catalog.get("sprites", [])}
    new_ids = {s["id"] for s in new_catalog["sprites"]}
    added_ids = sorted(new_ids - prev_ids)
    removed_ids = sorted(prev_ids - new_ids)

    if not dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)
        catalog_path.write_text(json.dumps(new_catalog, indent=2) + "\n", encoding="utf-8")
        pokemon_path.write_text(json.dumps(new_pokemon, indent=2) + "\n", encoding="utf-8")
        stats_path.write_text(json.dumps(new_stats, indent=2) + "\n", encoding="utf-8")
        load_catalog.cache_clear()
        load_pokemon_catalog.cache_clear()

    return {
        "dry_run": dry_run,
        "catalog_path": str(catalog_path),
        "pokemon_path": str(pokemon_path),
        "stats_path": str(stats_path),
        "sprites_before": prev_catalog.get("total_sprites", 0),
        "sprites_after": new_catalog["total_sprites"],
        "credited_after": new_catalog["credited_sprites"],
        "pokemon_before": prev_pokemon.get("total_pokemon", 0),
        "pokemon_after": new_pokemon["total_pokemon"],
        "added_sprites": added_ids,
        "removed_sprites": removed_ids,
        "smogon_rows_before": prev_stats.get("total_rows", 0),
        "smogon_rows_after": new_stats["total_rows"],
    }
