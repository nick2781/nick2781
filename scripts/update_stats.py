#!/usr/bin/env python3
"""Keep gh-stats cards equally sized without scaling their contents."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


WIDGETS = ("grade", "impact", "streaks", "focus", "languages")
SVG = "{http://www.w3.org/2000/svg}"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "assets" / "gh-stats"
ET.register_namespace("", "http://www.w3.org/2000/svg")
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def parse_card(data: bytes) -> ET.Element:
    root = ET.fromstring(data)
    if root.tag != SVG + "svg":
        raise ValueError("Expected an SVG card")
    width, height = float(root.attrib["width"]), float(root.attrib["height"])
    viewbox = [float(n) for n in root.attrib["viewBox"].split()]
    if width != 380 or not 100 <= height <= 2000 or viewbox != [0, 0, width, height]:
        raise ValueError("Unexpected gh-stats card dimensions")
    return root


def equalize_cards(sources: dict[str, bytes]) -> dict[str, bytes]:
    """Extend backgrounds and move attribution; keep all chart coordinates intact."""
    roots = {name: parse_card(data) for name, data in sources.items()}
    height = max(240, *(float(root.attrib["height"]) for root in roots.values()))
    result = {}
    for name, root in roots.items():
        old_height = float(root.attrib["height"])
        backgrounds = [
            rect for rect in root.findall(SVG + "rect")
            if rect.get("x") == "1" and rect.get("y") == "1"
            and float(rect.get("width", "0")) == 378
            and float(rect.get("height", "0")) == old_height - 2
        ]
        footers = [node for node in root.iter() if node.get("data-gh-attribution") == "1"]
        if len(backgrounds) != 1 or len(footers) != 1 or "y" not in footers[0].attrib:
            raise ValueError(f"{name}: upstream SVG structure changed")
        root.set("height", f"{height:g}")
        root.set("viewBox", f"0 0 380 {height:g}")
        backgrounds[0].set("height", f"{height - 2:g}")
        footers[0].set("y", f"{float(footers[0].attrib['y']) + height - old_height:g}")
        result[name] = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    return result


def fetch_card(widget: str) -> bytes:
    response = subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--location",
         "--proto", "=https", "--max-time", "45", "--retry", "2",
         "--max-filesize", "1048576",
         f"https://gh-stats.com/api/nick2781/{widget}.svg"],
        check=True, capture_output=True,
    )
    return response.stdout


def update_cards(output_dir: Path = OUTPUT_DIR) -> None:
    # Fetch and validate every card before replacing any published asset.
    with ThreadPoolExecutor(max_workers=len(WIDGETS)) as pool:
        sources = dict(zip(WIDGETS, pool.map(fetch_card, WIDGETS)))
    cards = equalize_cards(sources)
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_dir.parent) as staging:
        for name, data in cards.items():
            Path(staging, name + ".svg").write_bytes(data)
        for name in cards:
            os.replace(Path(staging, name + ".svg"), output_dir / (name + ".svg"))
    print(f"Updated {len(cards)} equally sized gh-stats cards")


if __name__ == "__main__":
    update_cards()
