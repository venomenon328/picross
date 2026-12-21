"""Lightweight study contracts. No player, browser, sync or timing gates."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import start_perf_report as report
from start_perf import build, instrument, recipe, run


class RecipeTests(unittest.TestCase):
    def test_exact_blocks(self):
        for size in recipe.SIZES:
            for i in range(size):
                value = recipe.mix(i)
                self.assertEqual(value.pop("name")[-3:], f"{i:03}")
                self.assertEqual(
                    value, {k: v for k, v in recipe.mix(i % 30).items() if k != "name"}
                )
        self.assertEqual(
            recipe.hints([1, 1, 0, 1, 2]),
            [dict(color=1, length=2), dict(color=1, length=1), dict(color=2, length=1)],
        )
        self.assertEqual({recipe.mix(i)["colors"] for i in range(30)}, {1, 2, 4, 6, 8})
        self.assertEqual(len(set(run.pairs())), 130)
        self.assertEqual(sum(pair[-1] == "on" for pair in run.pairs()), 120)

    def test_private_project_only(self):
        source = build.ROOT / "game"
        self.assertNotIn("Study", (source / "project.godot").read_text("utf8"))
        self.assertFalse((source / "probe.gd").exists())
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "project.godot").write_text("sync/api_base=production")
            with self.assertRaises(ValueError):
                instrument.instrument(path)
            self.assertFalse((path / "probe.gd").exists())
            (path / "data").mkdir()
            (path / "data/registry.json").touch()
            with self.assertRaises(ValueError):
                recipe.generate(path, 150)

    def test_anchors_bind_current_game(self):
        # Positive control: every anchor hits the current sources exactly once.
        def ignore(path, names):
            return [
                n
                for n in names
                if not (Path(path, n).is_dir() or n.endswith((".gd", ".html")))
                and n != "project.godot"
            ]

        with TemporaryDirectory() as temp:
            game = Path(temp) / "game"
            shutil.copytree(build.ROOT / "game", game, ignore=ignore)
            project = game / "project.godot"
            lines = [
                f'sync/api_base="{recipe.SERVER}"'
                if line.startswith("sync/api_base=")
                else line
                for line in project.read_text("utf8").splitlines()
            ]
            project.write_text("\n".join(lines) + "\n", encoding="utf8")
            instrument.instrument(game)
            store = (game / "model/save_store.gd").read_text("utf8")
            registry = (game / "model/content_registry.gd").read_text("utf8")
            self.assertEqual(store.count('Study.start("membership")'), 1)
            for tag in ("registryIndex", "registryKeys", "registryEntries"):
                self.assertEqual(registry.count(f'Study.start("{tag}")'), 1, tag)
            self.assertEqual(
                registry.count("Study.start("), registry.count("Study.stop()")
            )
            self.assertNotIn("registryCopies", store + registry)

    def test_abort_removes_profile_and_skips_warm(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            case = (0, 150, "windows", "fresh", "guest", "on")
            source = "a" * 40
            recipe.write(root / "150/game/data/registry.json", {})
            data = run.manifest(root / "150", source)
            recipe.write(root / "150.json", data)
            touched = []

            def abort(folder, work, *args):
                work.mkdir()
                touched.append(work)
                raise OSError("Interrupted")

            with (
                patch.object(run, "pairs", return_value=[case]),
                patch.object(run.driver, "selected", return_value={}),
                patch.object(run.driver, "native", side_effect=abort),
            ):
                run.measure(root, root, source)
            self.assertEqual(len(touched), 1)
            self.assertFalse(touched[0].parent.exists())
            row = report.read(next(root.glob("*-cold.json")))
            self.assertEqual(row["action"], "aborted")
            self.assertFalse(list(root.glob("*-warm.json")))


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.catalog = dict(
            count=150,
            space=recipe.SPACE,
            account=False,
            errors=0,
            loaded=0,
            recent="",
            visible=[f"pz-sp-{i // 10 * 30 + i % 10:03}" for i in range(24)],
        )
        self.row = dict(
            action="done",
            detail=True,
            requests=0,
            start_ms=110,
            audit=dict(
                step=2,
                depth=0,
                start=self.catalog,
                edit=[0, 1, 1, 1, 0, 1],
                motion=[130000, 150000, 3.01, 3],
            ),
            marks=dict(
                autoload=1000,
                catalog=101000,
                open=120000,
                grid=3170000,
                down=3190000,
                commit=3200000,
                saved=3230000,
            ),
            memory=[[110, [10, 20]]],
            spans={
                "guest/first": [150, 1000, 1000],
                "guest/second": [150, 2000, 2000],
                "guest/slot": [150, 90000, 30000],
                "guest/backup": [150, 60000, 60000],
            },
        )

    def metrics(self):
        return report.metrics(self.row, 150, "windows", "fresh", "guest", "warm", "on")

    def test_exclusive_and_separate_clocks(self):
        result = self.metrics()
        self.assertEqual(result["guest.rest"], 7)
        self.assertEqual(result["open.prepare"], 30)
        self.assertEqual(result["open.release"], 10)
        self.assertEqual(result["start"], 110)
        self.assertNotIn("publisher.firstBytes", result)
        self.assertEqual(report.describe(dict(enumerate([3, 5, 4, 2, 1])))["iqr"], 2)

    def test_bad_values_and_duplicate_keys(self):
        for invalid in [True, None, -1, float("nan"), float("inf"), "7"]:
            with self.assertRaises(ValueError):
                report.number(invalid)
        with self.assertRaises(ValueError):
            json.loads('{"start":10,"start":5}', object_pairs_hook=report.unique)
        self.row["marks"]["down"] = 1
        with self.assertRaises(ValueError):
            self.metrics()
        del self.row["marks"]["down"]
        with self.assertRaises(KeyError):
            self.metrics()

    def test_wrong_profile_or_commit(self):
        self.catalog["account"] = True
        with self.assertRaises(ValueError):
            self.metrics()
        with self.assertRaises(ValueError):
            report.binding({"source": "b" * 40}, "a" * 40, 150)

    def test_no_double_counting_or_missing_constructors(self):
        for bad in ([150, 90000, 90001], [150, 90000, 90000], [149, 90000, 30000]):
            self.row["spans"]["guest/slot"] = bad
            with self.assertRaises(ValueError):
                self.metrics()


if __name__ == "__main__":
    unittest.main()
