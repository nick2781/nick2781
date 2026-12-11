from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from update_stats import SVG, WIDGETS, equalize_cards, update_cards


def card(height, offset=36):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="380" height="{height}" viewBox="0 0 380 {height}">
      <rect x="1" y="1" width="378" height="{height-2}" rx="10"/>
      <g transform="translate(0, {offset})">
        <circle cx="40" cy="50" r="36"/>
        <path d="M20 50L80 90"/>
        <text data-gh-attribution="1" y="{height-offset-8}">Generated with gh-stats.com</text>
      </g>
    </svg>'''.encode()


class EqualHeightTests(unittest.TestCase):
    def test_same_dimensions_without_scaling_or_changing_chart_content(self):
        sources = {"grade": card(208, 0), "impact": card(216), "streaks": card(186)}
        for name, data in equalize_cards(sources).items():
            before, after = ET.fromstring(sources[name]), ET.fromstring(data)
            self.assertEqual(after.get("height"), "240")
            self.assertEqual(after.get("viewBox"), "0 0 380 240")
            self.assertEqual(after.find(SVG + "rect").get("height"), "238")
            old_group, new_group = before.find(SVG + "g"), after.find(SVG + "g")
            self.assertEqual(old_group.attrib, new_group.attrib)
            for tag in ("circle", "path"):
                self.assertEqual(ET.tostring(old_group.find(SVG + tag)), ET.tostring(new_group.find(SVG + tag)))
            footer = new_group.find(SVG + "text")
            offset = 0 if name == "grade" else 36
            self.assertEqual(float(footer.get("y")) + offset, 232)
            self.assertEqual(footer.text, "Generated with gh-stats.com")

    def test_taller_future_card_expands_all_cards_instead_of_clipping(self):
        cards = equalize_cards({"grade": card(208), "focus": card(310)})
        self.assertTrue(all(ET.fromstring(data).get("height") == "310" for data in cards.values()))

    def test_placeholder_or_changed_structure_is_rejected(self):
        invalid = [b'<html>temporarily unavailable</html>', card(208).replace(b'data-gh-attribution="1"', b''), card(208).replace(b'width="380"', b'width="420"')]
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError):
                equalize_cards({"grade": data})

    def test_fetch_failure_preserves_all_previous_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for name in WIDGETS:
                (output / (name + ".svg")).write_text("previous card")
            def fetch(name):
                if name == "focus":
                    raise RuntimeError("service unavailable")
                return card(208)
            with patch("update_stats.fetch_card", side_effect=fetch), self.assertRaises(RuntimeError):
                update_cards(output)
            self.assertTrue(all(path.read_text() == "previous card" for path in output.iterdir()))


if __name__ == "__main__":
    unittest.main()
