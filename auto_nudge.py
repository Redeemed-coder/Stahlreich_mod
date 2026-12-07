#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HoI4 map coordinate helper for an existing mod.

Run from the mod directory:  python auto_nudge.py
If this file is elsewhere, set MOD_DIR below to the mod folder.
Requires Pillow and NumPy: python -m pip install Pillow numpy

This preserves every existing non-empty buildings/unitstacks row. It appends
missing unitstack province rows and missing state building rows inferred from
history/states/*.txt. It cannot reproduce Nudge's visual placement choices;
review the generated rows in game, especially ports and air/naval locations.
"""
from __future__ import annotations

import csv
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

# Set to Path(r"C:\\...\\your_mod") to use a fixed location. None = this script's folder.
MOD_DIR = None


def balanced_block(text: str, start: int) -> str:
    """Return brace block beginning at start, respecting quoted strings/comments."""
    opening = text.find("{", start)
    if opening < 0:
        return ""
    depth, quoted, escaped, comment = 0, False, False, False
    for i in range(opening, len(text)):
        c = text[i]
        if comment:
            if c == "\n": comment = False
            continue
        if quoted:
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == '"': quoted = False
            continue
        if c == "#": comment = True
        elif c == '"': quoted = True
        elif c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0: return text[opening + 1:i]
    return ""


def parse_states(folder: Path):
    states = {}
    for path in sorted(folder.glob("*.txt")):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        for m in re.finditer(r"\bstate\s*=\s*\{", text):
            block = balanced_block(text, m.start())
            sid = re.search(r"\bid\s*=\s*(\d+)", block)
            prov = re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", block)
            if not sid or not prov: continue
            provinces = [int(v) for v in re.findall(r"\d+", re.sub(r"#.*", "", prov.group(1)))]
            history_match = re.search(r"\bhistory\s*=\s*\{", block)
            history = balanced_block(block, history_match.start()) if history_match else ""
            bmatch = re.search(r"\bbuildings\s*=\s*\{", history)
            buildings = balanced_block(history, bmatch.start()) if bmatch else ""
            counts = Counter()
            for typ, count in re.findall(r"([A-Za-z_][\w]*)\s*=\s*(\d+)", buildings):
                counts[typ] = int(count)
            states[int(sid.group(1))] = {"provinces": provinces, "buildings": counts}
    return states


def main():
    root = Path(MOD_DIR).resolve() if MOD_DIR else Path(__file__).resolve().parent
    mp = root / "map"
    required = [mp / "provinces.bmp", mp / "definition.csv", mp / "heightmap.bmp",
                mp / "buildings.txt", mp / "unitstacks.txt", root / "history/states"]
    missing = [str(p) for p in required if not p.exists()]
    if missing: raise FileNotFoundError("Required mod files missing:\n" + "\n".join(missing))

    # Definition format: province;red;green;blue;type;coastal;terrain;continent
    color_to_id = {}
    with (mp / "definition.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) >= 4 and row[0].strip().isdigit():
                color_to_id[tuple(int(v) for v in row[1:4])] = int(row[0])

    prov_img = np.asarray(Image.open(mp / "provinces.bmp").convert("RGB"), dtype=np.uint8)
    height_img = np.asarray(Image.open(mp / "heightmap.bmp").convert("L"), dtype=np.uint8)
    if prov_img.shape[:2] != height_img.shape:
        raise ValueError("provinces.bmp and heightmap.bmp dimensions do not match")
    h, w = height_img.shape
    # Encode RGB to a single integer for a fast vectorized lookup.
    encoded = (prov_img[:, :, 0].astype(np.uint32) << 16) | (prov_img[:, :, 1].astype(np.uint32) << 8) | prov_img[:, :, 2]
    encoded_to_id = {(r << 16) | (g << 8) | b: pid for (r, g, b), pid in color_to_id.items()}
    pix_ids = np.zeros((h, w), dtype=np.uint32)
    for color, pid in encoded_to_id.items(): pix_ids[encoded == color] = pid
    ys, xs = np.nonzero(pix_ids)
    vals = pix_ids[ys, xs]
    sums_x = np.bincount(vals, weights=xs, minlength=max(encoded_to_id.values(), default=0) + 1)
    sums_y = np.bincount(vals, weights=ys, minlength=len(sums_x))
    sums_h = np.bincount(vals, weights=height_img[ys, xs], minlength=len(sums_x))
    counts = np.bincount(vals, minlength=len(sums_x))
    # HoI4 text coordinates use image X and inverted image Y as Z. Height is
    # encoded with 0.1 map units per grayscale step, as requested.
    centers = {i: (sums_x[i] / counts[i], sums_h[i] / counts[i] / 10.0,
                   (h - 1) - sums_y[i] / counts[i])
               for i in range(1, len(counts)) if counts[i]}

    states = parse_states(root / "history/states")
    prov_to_state = {p: sid for sid, data in states.items() for p in data["provinces"]}
    # Respect definition's type field: only non-sea, non-lake provinces get armies.
    land_ids = set()
    province_type = {}
    with (mp / "definition.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) > 4 and row[0].strip().isdigit() and int(row[0]) in centers:
                province_type[int(row[0])] = row[4].strip().lower()
                if row[4].strip().lower() not in {"sea", "lake"}: land_ids.add(int(row[0]))

    # Find land provinces touching sea pixels; port rows need a sea-province ID.
    adjacent_sea = defaultdict(Counter)
    for a, b in ((pix_ids[:, :-1], pix_ids[:, 1:]), (pix_ids[:-1, :], pix_ids[1:, :])):
        mask = (a != b) & (a != 0) & (b != 0)
        for land, sea in zip(a[mask].tolist(), b[mask].tolist()):
            if province_type.get(land) == "sea" and province_type.get(sea) != "sea":
                land, sea = sea, land
            if province_type.get(land) != "sea" and province_type.get(sea) == "sea":
                adjacent_sea[int(land)][int(sea)] += 1

    unit_file = mp / "unitstacks.txt"
    unit_text = unit_file.read_text(encoding="utf-8-sig", errors="replace")
    unit_rows = [line for line in unit_text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    present_provs = set()
    for line in unit_rows:
        cols = line.split(";")
        if cols and cols[0].strip().isdigit(): present_provs.add(int(cols[0]))
    new_units = []
    for pid in sorted(land_ids - present_provs):
        x, y, z = centers[pid]
        # Native file layout: province;rotation;x;height;z;combat_angle;strength.
        new_units.append(f"{pid};0;{x:.2f};{y:.2f};{z:.2f};0.00;0.00")
    if new_units:
        backup(unit_file)
        unit_file.write_text(unit_text.rstrip() + "\n" + "\n".join(new_units) + "\n", encoding="utf-8")

    building_file = mp / "buildings.txt"
    building_text = building_file.read_text(encoding="utf-8-sig", errors="replace")
    lines = [line for line in building_text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    have = Counter()
    for line in lines:
        cols = line.split(";")
        if len(cols) > 1 and cols[0].strip().isdigit():
            typ = cols[1].strip()
            if typ == "naval_base_spawn": typ = "naval_base"
            have[(int(cols[0]), typ)] += 1
    new_buildings = []
    # A single representative province per state is used for newly generated rows.
    # Existing manually placed coordinates remain untouched.
    for sid, data in sorted(states.items()):
        candidates = [p for p in data["provinces"] if p in centers]
        if not candidates: continue
        # Pick the largest province by pixel area for a stable land location.
        pid = max(candidates, key=lambda p: counts[p])
        x, y, z = centers[pid]
        for typ, requested in sorted(data["buildings"].items()):
            # Only map building types understood by buildings.txt.
            if typ not in {"infrastructure", "arms_factory", "industrial_complex", "dockyard",
                           "air_base", "anti_air_building", "synthetic_refinery", "nuclear_reactor", "rocket_site",
                           "bunker", "coastal_bunker", "naval_base"}:
                continue
            key = (sid, typ)
            for _ in range(max(0, requested - have[key])):
                out_type, sea_id = typ, 0
                if typ == "naval_base":
                    shore = [p for p in data["provinces"] if p in adjacent_sea]
                    if not shore:
                        print(f"Warning: state {sid} has a naval_base but no pixel-adjacent sea province; skipped.")
                        break
                    pid = max(shore, key=lambda p: sum(adjacent_sea[p].values()))
                    x, y, z = centers[pid]
                    sea_id = adjacent_sea[pid].most_common(1)[0][0]
                    out_type = "naval_base_spawn"
                # Final column links a port spawn to its neighboring sea province.
                new_buildings.append(f"{sid};{out_type};{x:.2f};{y:.2f};{z:.2f};0.00;{sea_id}")
                have[key] += 1
    if new_buildings:
        backup(building_file)
        building_file.write_text(building_text.rstrip() + "\n" + "\n".join(new_buildings) + "\n", encoding="utf-8")
    print(f"Done: added {len(new_units)} unitstack rows and {len(new_buildings)} building rows.")
    print("Existing coordinate rows were preserved. Review generated positions in HoI4 before release.")


def backup(path: Path):
    bak = path.with_suffix(path.suffix + ".bak")
    if not bak.exists(): shutil.copy2(path, bak)


if __name__ == "__main__":
    main()
