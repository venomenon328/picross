"""PE-PFLEGE-D (#1115): lean maintenance prompts."""
from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from tools.puzzle_editor import prompts

COMMIT = "a" * 40
SHOWN = {"name": "Drachenfrucht", "category": "Obst & Nüsse", "reveal": "art/content/drachenfrucht_001.png",
         "background": "art/backgrounds/pz-1.png", "palette": [{"id": 1, "color": "f4e6c9"}, {"id": 2, "color": "30232C"}],
         "raster": "0 1 2\r\n1 1 0\n"}


class PromptTests(unittest.TestCase):
    def puzzle(self, **changes):
        return prompts.shown("pz-1", {**SHOWN, **changes})

    def test_shown_normalizes_raster_and_derives_size(self):
        puzzle = self.puzzle()
        self.assertEqual((puzzle["width"], puzzle["height"], puzzle["raster"]), (3, 2, "0 1 2\n1 1 0"))
        for bad in ({"reveal": "../x.png"}, {"reveal": None}, {"background": "art/x.exe"},
                    {"palette": [{"id": 1, "color": "red"}]}, {"raster": "0 7"}, {"name": ""}):
            with self.assertRaises(ValueError, msg=bad):
                self.puzzle(**bad)

    def test_each_target_names_puzzle_commit_norm_wish_and_return_path(self):
        base = f"https://github.com/{prompts.REPOSITORY}/blob/{COMMIT}/docs/production/images/"
        raw = f"https://raw.githubusercontent.com/{prompts.REPOSITORY}/{COMMIT}/game/"
        for target, norm in (("reveal", "REVEAL.md"), ("background", "BACKGROUND.md"), ("raster", "RASTER.md")):
            text = prompts.build(target, self.puzzle(), COMMIT, "  Mehr Kontrast  ")
            for part in ("„Drachenfrucht“", "pz-1", "Obst & Nüsse", "3 × 2", COMMIT, base + norm,
                         raw + "art/content/drachenfrucht_001.png", "Wunsch: Mehr Kontrast", "Kein Produktionsdurchlauf"):
                self.assertIn(part, text, target)
            self.assertIn("im PE", text)
        self.assertIn(raw + "art/backgrounds/pz-1.png", prompts.build("background", self.puzzle(), COMMIT, "x"))
        self.assertIn("2304 × 768", prompts.build("background", self.puzzle(), COMMIT, "x"))
        raster = prompts.build("raster", self.puzzle(), COMMIT, "x")
        self.assertIn("```\n0 1 2\n1 1 0\n```", raster)
        self.assertIn("1 = #f4e6c9, 2 = #30232C", raster)
        self.assertIn("Kategoriestandard", prompts.build("background", self.puzzle(background=None), None, "x"))
        self.assertIn("/blob/main/", prompts.build("reveal", self.puzzle(), None, "x"))

    def test_image_output_uses_utc_and_independent_main_rule(self):
        root = r"D:\Codex Bilder"
        rule = f"https://github.com/{prompts.REPOSITORY}/blob/main/docs/tools/PUZZLE_EDITOR.md#181-pe-image-files"
        with patch("tools.puzzle_editor.prompts.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 8, 21, 4, 5, tzinfo=timezone.utc)
            for target in ("reveal", "background"):
                text = prompts.build(target, self.puzzle(name="Neuer Name"), COMMIT, "x", codex_work_root=root)
                self.assertIn(root, text)
                self.assertIn(root + rf"\pe\pz-1\pz-1_{target}_20261208T210405Z.png", text)
                self.assertEqual(text.count(rule), 1)
                self.assertIn(f"/blob/{COMMIT}/docs/production/images/{target.upper()}.md", text)
                self.assertIn("§18.1", text)
            self.assertEqual(clock.now.call_count, 2)
            clock.now.assert_called_with(timezone.utc)
            clock.reset_mock()
            default_raster = prompts.build("raster", self.puzzle(), COMMIT, "x")
            self.assertEqual(default_raster, prompts.build("raster", self.puzzle(), COMMIT, "x", codex_work_root=root))
            self.assertNotIn(rule, default_raster)
            self.assertNotIn(root, default_raster)
            clock.now.assert_not_called()

    def test_wish_target_and_commit_are_required(self):
        for target, commit, wish in (("motif", COMMIT, "x"), ("reveal", COMMIT, "  "), ("reveal", "abc", "x"),
                                     ("reveal", COMMIT, "x" * 4001)):
            with self.assertRaises(ValueError):
                prompts.build(target, self.puzzle(), commit, wish)


if __name__ == "__main__":
    unittest.main()
