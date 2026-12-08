"""Real image files, independent expected pixel/run values and export attacks."""
import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageCms
from tools.puzzle_production.contract import InvalidInput, InvalidProof, load_json, write_json
from tools.puzzle_production import images
from tools.puzzle_production.images import (candidate, import_image, inspect_candidate,
    logic_from_matrix, normalize, rasterize, validate_design)
from tools.puzzle_production.p1_export import export_p1, validate_reveal

ROOT = Path(__file__).resolve().parents[2]


class PaletteQualityTests(unittest.TestCase):
    """Small numeric and trust-boundary regression; no renderer/solver corpus."""

    def inputs(self):
        return ([["a", "empty", "b"]], [{"id": "a", "rgb": "#447799"},
                {"id": "b", "rgb": "#487b9d"}],
                {"id": "synthetic", "revision": 1, "source_id": "test-only", "normalized_sha256": "0" * 64})

    def test_palette_fixed_arithmetic_and_thresholds(self):
        from decimal import localcontext, ROUND_DOWN
        from tools.puzzle_production import palette_quality as pq
        with localcontext() as ctx:
            ctx.prec, ctx.rounding = 6, ROUND_DOWN
            self.assertEqual(pq.quantized_oklab("#447799"), [547849, -38928, -65872])
            self.assertEqual(pq.quantized_oklab("#487b9d"), [561264, -38955, -65583])
        self.assertEqual(pq.quantized_oklab("#000000"), [0, 0, 0])
        report = pq.assess(*self.inputs())
        self.assertEqual(report["pairs"][0]["S"], 180046475)
        for s, status in ((9999999999, "negative"), (10000000000, "borderline"),
                          (10000000001, "borderline"), (22499999999, "borderline"),
                          (22500000000, "positive"), (22500000001, "positive")):
            self.assertEqual(pq.pair_status(s), status)
        # Synthetic q probes, deliberately not claimed as exact sRGB pairs.
        for delta, status in ((100000, "borderline"), (150000, "positive")):
            a = {"id": "a", "rgb": "#000000", "q": [0, 0, 0]}
            b = {"id": "b", "rgb": "#ffffff", "q": [delta, 0, 0]}
            self.assertEqual(pq._pair(a, b)["status"], status)

    def test_palette_pair_coverage_unused_duplicate_rgb_and_mono(self):
        from tools.puzzle_production import palette_quality as pq
        _, _, identity = self.inputs()
        palette = [{"id": f"c{i}", "rgb": rgb} for i, rgb in enumerate(
            ("#447799", "#dd9944", "#995577", "#557744", "#774433", "#778899", "#ddddbb", "#487b9d"))]
        # c7 appears once, separated from c0 by empty and six other colors.
        matrix = [["c0"] * 20 + ["empty"] + [f"c{i}" for i in range(1, 8)]]
        report = pq.assess(matrix, palette, identity)
        self.assertEqual(report["pair_count"], 28)
        self.assertEqual(report["worst_pair"]["ids"], ["c0", "c7"])
        self.assertEqual(report, pq.assess(matrix, list(reversed(palette)), identity))
        self.assertEqual(report["status"], "negative")
        self.assertTrue(report["warning_pairs"])
        pq.verify_assessment(report, matrix, palette, identity)
        duplicate = [{"id": "a", "rgb": "#000000"}, {"id": "b", "rgb": "#000000"}]
        self.assertEqual(pq.assess([["a", "b"]], duplicate, identity)["worst_pair"]["S"], 0)
        mono = pq.assess([["a", "empty"]], duplicate, identity)
        self.assertEqual((mono["status"], mono["pair_count"], mono["worst_pair"], mono["unused_ids"]),
                         ("positive", 0, None, ["b"]))
        self.assertEqual(mono["empty_cells"], 1)

    def test_palette_reader_rejects_mutations_and_stale_sources(self):
        from tools.puzzle_production import palette_quality as pq
        matrix, palette, identity = self.inputs()
        report = pq.assess(matrix, palette, identity)
        pq.verify_assessment(report, matrix, palette, identity)
        # The reader must not delegate to the producer or accept a forged flag.
        with patch.object(pq, "assess", side_effect=AssertionError("producer called")):
            pq.verify_assessment(report, matrix, palette, identity)
        for key, value in (("status", "positive"), ("complete", 1), ("pair_count", 1.0),
                           ("pairs", []), ("negative_pairs", []), ("warning_pairs", report["pairs"]),
                           ("source_fingerprint", "0" * 64), ("extra", True)):
            altered = copy.deepcopy(report)
            altered[key] = value
            with self.subTest(key=key), self.assertRaises(InvalidInput):
                pq.verify_assessment(altered, matrix, palette, identity)
        for branch, key, value in (("norm", "document_revision", 3), ("norm", "commit", "0" * 40),
                                   ("pairs", "S", 0), ("pairs", "q", [[0, 0, 0], [0, 0, 0]])):
            altered = copy.deepcopy(report)
            (altered[branch][0] if branch == "pairs" else altered[branch])[key] = value
            with self.assertRaises(InvalidInput):
                pq.verify_assessment(altered, matrix, palette, identity)
        changed = copy.deepcopy(palette)
        changed[0]["rgb"] = "#000000"
        for m, p, ident in (([["b", "empty", "a"]], palette, identity),
                            ([["a", "a", "b"]], palette, identity), (matrix, changed, identity),
                            (matrix, palette, {**identity, "revision": 2}),
                            (matrix, palette, {**identity, "normalized_sha256": "1" * 64})):
            with self.assertRaises(InvalidInput):
                pq.verify_assessment(report, m, p, ident)

    def test_palette_invalid_domain_and_abort_never_positive(self):
        from tools.puzzle_production import palette_quality as pq
        from tools.puzzle_production.contract import Aborted, Budget
        matrix, palette, identity = self.inputs()
        for bad in ([], [[]], [["empty"]], [["unknown"]], [[False]], [["a"], ["a", "b"]],
                    [["a"] * 101], "a"):
            with self.subTest(matrix=bad), self.assertRaises(InvalidInput):
                pq.assess(bad, palette, identity)
        for bad in ([], [{"id": "empty", "rgb": "#000000"}], [{"id": "Ä", "rgb": "#000000"}],
                    [{"id": "a", "rgb": "#fff"}], palette * 2):
            with self.assertRaises(InvalidInput):
                pq.assess(matrix, bad, identity)
        with self.assertRaises(Aborted):
            pq.assess(matrix, palette, identity, Budget(0))

    def test_palette_cli_read_only_report_and_fresh_verification(self):
        from contextlib import redirect_stdout
        from tools.puzzle_production import cli, palette_quality as pq
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "input"
            bundle.mkdir()
            design = load_json(ROOT / "tests/puzzle_production/fixtures/image-design.json")
            matrix, palette, _ = self.inputs()
            design.update(width=3, height=1, mode="color", palette=palette)
            data = candidate("0" * 64, validate_design(design), design["variants"][0], matrix)
            path, report_path = bundle / "area-candidate.json", root / "report.json"
            write_json(path, data)
            original = path.read_bytes()

            def run(*args):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    code = cli.main(["check-palette", "--candidate", str(path), *map(str, args)])
                return code, json.loads(stdout.getvalue())

            code, report = run("--report", report_path)
            self.assertEqual((code, report["status"]), (0, "negative"))
            self.assertNotIn("content_ready", report)
            saved = report_path.read_bytes()
            self.assertEqual(run("--verify", report_path), (0, report))
            for unsafe in (path, bundle / "new.json", report_path, ROOT / "new-report.json"):
                self.assertEqual(run("--report", unsafe)[0], 2)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(report_path.read_bytes(), saved)
            self.assertFalse((bundle / "new.json").exists())
            self.assertEqual(run("--seconds", 0)[1]["status"], "aborted")
            for failure, code, status in ((KeyboardInterrupt(), 4, "aborted"),
                                           (OSError("read failure"), 5, "error")):
                with patch.object(pq, "read_candidate", side_effect=failure):
                    actual, error = run()
                self.assertEqual((actual, error["status"]), (code, status))
            forged = copy.deepcopy(data)
            forged["design"]["palette"][0]["rgb"] = "#333333"
            write_json(path, forged)
            self.assertEqual(run()[1]["status"], "invalid_input")
            # Even a correctly regenerated candidate cannot reuse the old report.
            changed = candidate("0" * 64, forged["design"], forged["variant"], matrix)
            write_json(path, changed)
            self.assertEqual(run("--verify", report_path)[0], 2)


class ImageTests(unittest.TestCase):
    def test_catalog_profiles_preserve_small_alpha_and_fit_natural_axes(self):
        from PIL import PngImagePlugin
        from tools.puzzle_production import catalog_profiles as profiles, current_content as content
        for size, expected in [((16, 8), [(16, 8), (16, 8)]),
                               ((1024, 64), [(264, 17), (329, 21)]),
                               ((64, 1024), [(7, 112), (9, 140)])]:
            source = Image.new("RGBA", size, (15, 210, 31, 0))
            source.putpixel((2, 2), (130, 31, 60, 125))
            source.putpixel((3, 2), (255, 255, 255, 255))
            buf = io.BytesIO()
            source.save(buf, format="PNG")
            raw = buf.getvalue()
            ref = content.ref("game/art/content/probe.png", raw)
            catalog, files = profiles.generate("pz-probe", ref, raw)
            self.assertEqual((catalog, files), profiles.generate("pz-probe", ref, raw))
            self.assertEqual(catalog["source_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(len(files), 2)
            for row, target in zip(catalog["profiles"], expected, strict=True):
                png = files[row["asset"]["file"]]
                with Image.open(io.BytesIO(png)) as output:
                    self.assertEqual((output.mode, output.size, output.info), ("RGBA", target, {}))
                    if size == target:
                        self.assertEqual(output.tobytes(), source.tobytes())
        for mode in ("L", "LA", "P", "RGB"):
            buf = io.BytesIO()
            source = Image.new(mode, (8, 8))
            source.save(buf, format="PNG")
            self.assertEqual(profiles.decode_png(buf.getvalue()).tobytes(), source.convert("RGBA").tobytes())
        pnginfo = PngImagePlugin.PngInfo()
        pnginfo.add(b"gAMA", (100000).to_bytes(4, "big"))
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        buf = io.BytesIO()
        Image.new("RGBA", (8, 8), (64, 128, 255, 47)).save(buf, format="PNG", icc_profile=icc, pnginfo=pnginfo)
        raw = buf.getvalue()
        _, files = profiles.generate("pz-probe", content.ref("game/art/content/probe.png", raw), raw)
        for png in files.values():
            self.assertEqual(Image.open(io.BytesIO(png)).getpixel((0, 0)), (136, 186, 255, 47))
        xml = b'<svg xmlns="http://www.w3.org/2000/svg" width="18.5" height="7.25" viewBox="2 2 8 4"><rect x="2" y="2" width="8" height="4" fill="white"/></svg>'
        catalog, files = profiles.generate("pz-probe", content.ref("game/art/content/probe.svg", xml), xml)
        self.assertEqual((catalog["source_width"], catalog["source_height"]), (18.5, 7.25))
        self.assertEqual([(r["width"], r["height"]) for r in catalog["profiles"]], [(264, 104), (329, 129)])
        for png in files.values(): self.assertIsNotNone(Image.open(io.BytesIO(png)).getbbox())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.design = load_json(ROOT / "tests/puzzle_production/fixtures/image-design.json")
        self.source = self.root / "baseline.png"
        image = Image.new("RGB", (4, 4), "white")
        for y in (1, 2):
            for x in range(4): image.putpixel((x, y), (0, 0, 0))
        image.save(self.source)
        self.design_file = self.root / "baseline-design.json"
        write_json(self.design_file, self.design)
        self.reveal = self.root / "reveal.svg"
        self.reveal.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40" fill="#b94337"/></svg>')

    def file(self, image, name="source.png", **params):
        path = self.root / name
        image.save(path, **params)
        return path

    def small_design(self, w, h, mode="mono"):
        d = copy.deepcopy(self.design)
        d.update(width=w, height=h, crop=[0, 0, w, h], mode=mode,
                 variants=[{"id":"area", "method":"area", "threshold":128}])
        return d

    def produce(self, image=None, d=None, folder="production"):
        d = d or self.design
        if image is None:
            image = Image.new("RGB", (4, 4), "white")
            for y in (1, 2):
                for x in range(4): image.putpixel((x, y), (0, 0, 0))
        source = self.file(image)
        design = self.root / "design.json"
        write_json(design, d)
        output = self.root / folder
        import_image(source, design, output)
        return output

    def rebind(self, bundle, name):
        manifest = load_json(bundle / "manifest.json")
        manifest["files"][name] = images.file_hash(bundle / name)
        write_json(bundle / "manifest.json", manifest)

    def test_trim_design_key_helper_and_legacy_bundle_refusal(self):
        d = self.small_design(4, 4)
        self.assertNotIn("trim", images.validate_design(d))
        self.assertEqual(images.validate_design({**d, "trim": ["width", "height"]})["trim"], ["width", "height"])
        for invalid in ([], ["height", "width"], ["width", "width"], ["depth"], "width"):
            with self.subTest(trim=invalid), self.assertRaises(InvalidInput):
                images.validate_design({**d, "trim": invalid})
        e, i = "empty", "ink"
        matrix = [[e, e, e, e], [e, i, e, e], [e, e, i, e], [e, e, e, e]]
        self.assertEqual(images.trim_empty(matrix, ["width", "height"]), [[i, e], [e, i]])
        self.assertEqual(images.trim_empty(matrix, ["height"]), [[e, i, e, e], [e, e, i, e]])
        self.assertEqual(images.trim_empty(matrix, ["width"]), [[e, e], [i, e], [e, i], [e, e]])
        self.assertEqual(images.trim_empty([[e, e]], ["width"]), [[e, e]])
        design = self.root / "trim-design.json"
        write_json(design, {**d, "trim": ["width"]})
        with self.assertRaisesRegex(InvalidInput, "current image path"):
            import_image(self.source, design, self.root / "never")
        self.assertFalse((self.root / "never").exists())
        # Rasterizing itself never trims: old designs keep their exact replay.
        self.assertEqual(images.rasterize(images.normalize(self.source)[0], images.validate_design({**d, "trim": ["width"]}),
                                          d["variants"][0]),
                         images.rasterize(images.normalize(self.source)[0], images.validate_design(d), d["variants"][0]))
        with self.assertRaisesRegex(InvalidInput, "no visible content"):
            images.content_box(Image.new("RGBA", (5, 5), (255, 255, 255, 255)), "#ffffff", 128)

    def test_all_eight_exif_orientations_including_mirrors(self):
        original = Image.new("RGB", (3, 2))
        original.putdata([(i, 10+i, 20+i) for i in range(6)])
        expected = {1:[0,1,2,3,4,5], 2:[2,1,0,5,4,3], 3:[5,4,3,2,1,0],
                    4:[3,4,5,0,1,2], 5:[0,3,1,4,2,5], 6:[3,0,4,1,5,2],
                    7:[5,2,4,1,3,0], 8:[2,5,1,4,0,3]}
        for orientation in range(1,9):
            exif = Image.Exif()
            exif[274] = orientation
            path = self.file(original, exif=exif)
            normal, meta, data = normalize(path)
            self.assertEqual([p[0] for p in normal.get_flattened_data()], expected[orientation])
            self.assertEqual(normal.size, (3,2) if orientation < 5 else (2,3))
            self.assertEqual(meta["orientation"], orientation)
            self.assertEqual(data, path.read_bytes())
            self.assertFalse(normal.info)

    def test_jpeg_and_profile_normalization(self):
        image = Image.new("RGB", (8,4), (120,40,20))
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        for filename in ("rgb.png", "rgb.jpg"):
            normal, meta, _ = normalize(self.file(image, filename, icc_profile=profile))
            self.assertEqual(normal.size, (8,4))
            self.assertIn("ICC to sRGB", meta["color_treatment"])
            self.assertEqual(meta["icc_sha256"], hashlib.sha256(profile).hexdigest())
            self.assertEqual(normal.getpixel((0,0))[3], 255)
        with self.assertRaises(InvalidInput):
            normalize(self.file(image, "bad-icc.png", icc_profile=b"invalid profile"))
        with self.assertRaises(InvalidInput):
            normalize(self.file(image.convert("CMYK"), "cmyk.jpg"))

    def test_alpha_background_and_light_foreground_are_distinct(self):
        d = self.small_design(3,1,"color")
        d.update(background="#123456", palette=[{"id":"white","rgb":"#ffffff"},{"id":"red","rgb":"#ff0000"}])
        d = validate_design(d)
        source = Image.new("RGBA", (3,1))
        source.putdata([(255,255,255,255),(255,255,255,0),(255,0,0,255)])
        normal, _, _ = normalize(self.file(source))
        self.assertEqual(rasterize(normal,d,d["variants"][0]), [["white","empty","red"]])
        self.assertEqual(normal.getpixel((1,0)),(255,255,255,0))
        partial = Image.new("RGBA",(1,1),(0,0,0,127))
        m = self.small_design(1,1)
        self.assertEqual(rasterize(partial,m,m["variants"][0]),[["empty"]])
        partial.putpixel((0,0),(0,0,0,128))
        self.assertEqual(rasterize(partial,m,m["variants"][0]),[["ink"]])

    def test_palette_png_alpha_and_gray(self):
        pal = Image.new("P", (2,1))
        pal.putpalette([0,0,0,255,255,255] + [0]*762)
        pal.putdata([0,1])
        normal, _, _ = normalize(self.file(pal, transparency=1))
        self.assertEqual(normal.getpixel((1,0))[3],0)
        self.assertEqual(normalize(self.file(Image.new("L",(1,1),20)))[0].getpixel((0,0)),(20,20,20,255))

    def test_corrupt_truncated_unsupported_and_animated_files(self):
        path = self.root / "broken.png"
        for raw in (b"",b"not an image",b"\x89PNG\r\n\x1a\n"):
            path.write_bytes(raw)
            with self.assertRaises(InvalidInput):
                normalize(path)
        for fmt in ("PNG","JPEG"):
            valid = self.file(Image.new("RGB",(8,8)),"valid."+fmt.lower(),format=fmt)
            path.write_bytes(valid.read_bytes()[:len(valid.read_bytes())//2])
            with self.assertRaises(InvalidInput):
                normalize(path)
        gif = self.file(Image.new("RGB",(1,1)),"bad.gif")
        with self.assertRaises(InvalidInput):
            normalize(gif)
        animated = self.file(Image.new("RGBA",(2,2)),"animated.png",save_all=True,
            append_images=[Image.new("RGBA",(2,2),(255,0,0,255))],duration=100)
        with self.assertRaises(InvalidInput):
            normalize(animated)

    def test_resource_boundaries_before_decoding(self):
        path = self.file(Image.new("RGB",(3,3)))
        with patch.object(images,"MAX_PIXELS",9):
            normalize(path)
        with patch.object(images,"MAX_PIXELS",8), self.assertRaises(InvalidInput):
            normalize(path)
        with patch.object(images,"MAX_BYTES",path.stat().st_size):
            normalize(path)
        with patch.object(images,"MAX_BYTES",path.stat().st_size-1), self.assertRaises(InvalidInput):
            normalize(path)
        with self.assertRaises(InvalidInput):
            normalize(self.file(Image.new("RGB",(8193,1))))
        for bad in (0,101,True):
            d = self.small_design(1,1)
            d["width"] = bad
            with self.assertRaises(InvalidInput):
                validate_design(d)
        d = self.small_design(1,1)
        d["variants"] = [{"id":f"v{i}","method":"area","threshold":128} for i in range(8)]
        validate_design(d)
        d["variants"].append({"id":"ninth","method":"area","threshold":128})
        with self.assertRaises(InvalidInput):
            validate_design(d)

    def test_explicit_crop_fit_and_rectangle_no_stretch(self):
        image = Image.new("RGBA",(4,2),(0,0,0,255))
        d = self.small_design(4,4)
        d["crop"]=[0,0,4,2]
        with self.assertRaises(InvalidInput):
            rasterize(image,d,d["variants"][0])
        d["fit"]="contain"
        self.assertEqual(rasterize(image,d,d["variants"][0]), [["empty"]*4,["ink"]*4,["ink"]*4,["empty"]*4])
        d["crop"]=[0,0,5,2]
        with self.assertRaises(InvalidInput):
            rasterize(image,d,d["variants"][0])

    def test_eight_colors_100_by_100_and_1d_rectangles(self):
        colors = [(20+i*25,5+i*20,10+i*15) for i in range(8)]
        for w,h in ((100,100),(100,1),(1,100),(17,9)):
            d = self.small_design(w,h,"color")
            d["palette"]=[{"id":f"c{i}","rgb":"#%02x%02x%02x"%c} for i,c in enumerate(colors)]
            image = Image.new("RGBA",(w,h))
            image.putdata([(*colors[i%8],255) for i in range(w*h)])
            matrix = rasterize(image,validate_design(d),d["variants"][0])
            self.assertEqual([v for row in matrix for v in row],[f"c{i%8}" for i in range(w*h)])
            logic = logic_from_matrix(matrix,d)
            self.assertEqual(logic["width"],w)
            self.assertEqual(logic["height"],h)
            self.assertEqual(logic["row_clues"][0][0],{"length":1,"color":"c0"})

    def test_color_reduction_and_tie_order(self):
        d = self.small_design(2,1,"color")
        d["palette"]=[{"id":"red","rgb":"#ff0000"},{"id":"black","rgb":"#000000"}]
        d = validate_design(d)
        image = Image.new("RGBA",(2,1))
        image.putdata([(250,2,3,255),(1,1,1,255)])
        self.assertEqual(rasterize(image,d,d["variants"][0]),[["red","black"]])
        d["palette"].reverse()
        self.assertEqual(validate_design(d)["palette"][0]["id"],"black")

    def test_majority_never_invents_an_edge_color(self):
        """#1105: area averages a navy/white edge into violet; majority keeps the dominant class."""
        d = self.small_design(2, 1, "color")
        d.update(crop=[0, 0, 8, 4], fit="exact", background="#ffffff",
                 palette=[{"id": "navy", "rgb": "#34326a"}, {"id": "violet", "rgb": "#985eb1"}])
        d = validate_design(d)
        image = Image.new("RGBA", (8, 4), (255, 255, 255, 255))
        for y in range(4):
            for x in range(8):
                if x < 3:
                    image.putpixel((x, y), (52, 50, 106, 255))
                elif x >= 4:
                    image.putpixel((x, y), (152, 94, 177, 255))
        majority = {"id": "m", "method": "majority", "threshold": 128}
        self.assertEqual(rasterize(image, d, {"id": "a", "method": "area", "threshold": 128}), [["violet", "violet"]])
        self.assertEqual(rasterize(image, validate_design({**d, "variants": [majority]}), majority), [["navy", "violet"]])
        # Transparent pixels are empty whatever their RGB; ties go to empty; contain pads with empty.
        image.paste((52, 50, 106, 0), (0, 0, 2, 4))
        self.assertEqual(rasterize(image, d, majority), [["empty", "violet"]])
        mono = validate_design({**self.small_design(3, 1), "crop": [0, 0, 8, 4], "fit": "contain", "variants": [majority]})
        ink = Image.new("RGBA", (8, 4), (255, 255, 255, 255))
        ink.paste((0, 0, 0, 255), (0, 0, 5, 4))
        self.assertEqual(rasterize(ink, mono, majority), [["ink", "empty", "empty"]])
        with self.assertRaisesRegex(InvalidInput, "area, majority and contour"):
            validate_design({**d, "variants": [{"id": "x", "method": "nearest", "threshold": 1}]})

    def test_real_large_color_file_import_and_written_proof(self):
        d = self.small_design(100,100,"color")
        colors=[(20+i*25,5+i*20,10+i*15) for i in range(8)]
        d["palette"]=[{"id":f"c{i}","rgb":"#%02x%02x%02x"%c} for i,c in enumerate(colors)]
        image=Image.new("RGBA",(100,100))
        image.putdata([(*colors[i%8],255) for i in range(10000)])
        bundle=self.produce(image,d)
        c, proof, checked=inspect_candidate(bundle,"area")
        self.assertTrue(checked["certified"])
        self.assertEqual(len(c["matrix"]),100)
        self.assertEqual(proof["final_domains"][99][99],["c7"])

    def test_core_cli_imports_without_pillow(self):
        from tools.puzzle_production.cli import main
        import builtins
        real_import=builtins.__import__
        def guard(name,*args,**kwargs):
            if name == "PIL" or name.startswith("PIL."):
                raise ImportError("Pillow disabled for core test")
            return real_import(name,*args,**kwargs)
        from contextlib import redirect_stdout
        with patch("builtins.__import__",guard), redirect_stdout(io.StringIO()):
            self.assertEqual(main(["solve","--input",str(ROOT/"tests/puzzle_production/fixtures/deductive.json"),"--output-dir",str(self.root/"core")]),0)

    def test_deterministic_real_bundle_exact_runs_and_contours(self):
        first = self.produce()
        second = self.produce(folder="second")
        for v in self.design["variants"]:
            a, proof, verified = inspect_candidate(first,v["id"])
            b, _, _ = inspect_candidate(second,v["id"])
            self.assertEqual(a,b)
            self.assertEqual(proof["final_domains"],[[[v] for v in row] for row in a["matrix"]])
            self.assertTrue(verified["certified"])
            for suffix in ("candidate.json","logic.json","proof.json","raster.png"):
                self.assertEqual((first/f'{v["id"]}-{suffix}').read_bytes(),(second/f'{v["id"]}-{suffix}').read_bytes())
        matrix=[["ink","ink","empty","ink"],["empty","ink","empty","empty"]]
        d=self.small_design(4,2)
        logic=logic_from_matrix(matrix,d)
        self.assertEqual(logic["row_clues"],[[{"length":2,"color":"ink"},{"length":1,"color":"ink"}],[{"length":1,"color":"ink"}]])
        self.assertEqual(logic["column_clues"][1],[{"length":2,"color":"ink"}])

    def test_real_p1_export_and_no_stale_overwrite(self):
        bundle=self.produce()
        output=self.root/"export"
        result=export_p1(bundle,"area-128",self.reveal,"Fliegenpilz",output)
        self.assertTrue(result["certified"])
        self.assertEqual(load_json(output/"data/f04.json")["width"], 4)
        self.assertEqual(load_json(output/"manifest.json")["color_mapping"],{"empty":0,"ink":1})
        with self.assertRaises(InvalidInput):
            export_p1(bundle,"area-128",self.reveal,"Fliegenpilz",output)
        with self.assertRaises(InvalidInput):
            self.produce()

        # Display-only RGB/art changes preserve logic, but bind a new export.
        changed = copy.deepcopy(self.design)
        changed["palette"][0]["rgb"] = "#203030"
        second = self.produce(d=changed, folder="rgb-only")
        first_candidate, proof, _ = inspect_candidate(bundle,"area-128")
        second_candidate, same_proof, _ = inspect_candidate(second,"area-128")
        self.assertNotEqual(first_candidate["id"], second_candidate["id"])
        self.assertEqual(first_candidate["logic_hash"],second_candidate["logic_hash"])
        self.assertEqual(proof,same_proof)
        artwork = self.root/"changed.svg"
        artwork.write_text((self.reveal).read_text().replace("#b94337","#b94438"))
        self.assertNotEqual(artwork.read_bytes(),(self.reveal).read_bytes())
        export_p1(second,"area-128",artwork,"Fliegenpilz",self.root/"rgb-export")
        self.assertEqual(load_json(self.root/"rgb-export/data/f04.json")["palette"][0]["color"],"203030")
        self.assertEqual((self.root/"rgb-export/art/f04.svg").read_bytes(),artwork.read_bytes())

    def test_codec_build_replay_preserves_producer_identity_and_rejects_changed_pixels(self):
        bundle=self.produce()
        manifest=load_json(bundle/"manifest.json")
        original_versions=copy.deepcopy(manifest["versions"])
        manifest["versions"]["jpeg"]="6.2"
        manifest["versions"]["zlib"]="different-build"
        for variant in self.design["variants"]:
            name=variant["id"]+"-candidate.json"
            c=load_json(bundle/name)
            expected=candidate(c["normalized_sha256"],c["design"],c["variant"],c["matrix"],manifest["versions"])
            write_json(bundle/name,expected)
            manifest["files"][name]=images.file_hash(bundle/name)
        write_json(bundle/"manifest.json",manifest)
        c,_,checked=inspect_candidate(bundle,"area-128")
        self.assertTrue(checked["certified"])
        self.assertNotEqual(c["versions"],original_versions)
        self.assertEqual(c["versions"],manifest["versions"])
        manifest["versions"]["pillow"]="12.2.0"
        write_json(bundle/"manifest.json",manifest)
        with self.assertRaises(InvalidInput):
            inspect_candidate(bundle,"area-128")
        manifest["versions"]["pillow"]=original_versions["pillow"]
        write_json(bundle/"manifest.json",manifest)
        with Image.open(bundle/"normalized.png") as normal:
            changed=normal.copy()
        changed.putpixel((0,0),(255,0,0,255))
        changed.save(bundle/"normalized.png")
        self.rebind(bundle,"normalized.png")
        with self.assertRaises(InvalidInput):
            inspect_candidate(bundle,"area-128")

    def test_malformed_production_manifest_is_invalid_input_not_internal_error(self):
        bundle = self.produce(folder="malformed-manifest")
        original = load_json(bundle / "manifest.json")
        mutations = (
            ("missing-design", lambda m: m.pop("design")),
            ("wrong-design-type", lambda m: m.__setitem__("design", "not-an-object")),
            ("missing-variants", lambda m: m["design"].pop("variants")),
            ("wrong-variants-type", lambda m: m["design"].__setitem__("variants", {})),
        )
        for label, mutate in mutations:
            manifest = copy.deepcopy(original)
            mutate(manifest)
            write_json(bundle / "manifest.json", manifest)
            output = self.root / ("export-" + label)
            cmd = [sys.executable, "-m", "tools.puzzle_production", "export-p1",
                   "--bundle", str(bundle), "--variant", "area-128",
                   "--reveal", str(self.reveal), "--name", "Name",
                   "--output-dir", str(output)]
            done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
            payload = json.loads(done.stdout)
            self.assertEqual(payload["status"], "invalid_input")
            self.assertFalse(payload["certified"])
            self.assertFalse(output.exists())

        write_json(bundle / "manifest.json", original)
        from contextlib import redirect_stdout
        from tools.puzzle_production import p1_export
        from tools.puzzle_production.image_cli import main as image_main
        captured = io.StringIO()
        with patch.object(p1_export, "export_p1", side_effect=RuntimeError("internal failure")), redirect_stdout(captured):
            code = image_main(["export-p1", "--bundle", str(bundle), "--variant", "area-128",
                               "--reveal", str(self.reveal), "--name", "Name",
                               "--output-dir", str(self.root / "internal-error")])
        self.assertEqual(code, 5)
        payload = json.loads(captured.getvalue())
        self.assertEqual(payload["status"], "technical_error")
        self.assertFalse(payload["certified"])

    def test_tampered_proof_is_freshly_rejected_even_with_rebound_file_hash(self):
        bundle=self.produce()
        proof=load_json(bundle/"area-128-proof.json")
        proof["steps"].pop()
        write_json(bundle/"area-128-proof.json",proof)
        self.rebind(bundle,"area-128-proof.json")
        with self.assertRaises(InvalidProof):
            export_p1(bundle,"area-128",self.reveal,"Name",self.root/"export")
        self.assertFalse((self.root/"export").exists())

    def test_changed_matrix_or_clues_invalidates_old_proof(self):
        for filename,key in (("area-128-candidate.json","matrix"),("area-128-logic.json","row_clues")):
            bundle=self.produce(folder=key)
            data=load_json(bundle/filename)
            if key=="matrix":
                data[key][0][0]="ink"
            else:
                data[key][0]=[{"length":1,"color":"ink"}]
            write_json(bundle/filename,data)
            self.rebind(bundle,filename)
            with self.assertRaises(InvalidInput):
                inspect_candidate(bundle,"area-128")
        bundle=self.produce(folder="diagnostic")
        Image.new("RGB",(20,20),"red").save(bundle/"area-128-raster.png")
        self.rebind(bundle,"area-128-raster.png")
        with self.assertRaises(InvalidInput):
            inspect_candidate(bundle,"area-128")

    def test_stall_and_abort_are_comparable_but_not_exportable(self):
        d=self.small_design(2,2)
        image=Image.new("RGBA",(2,2),(255,255,255,255))
        image.putpixel((0,0),(0,0,0,255))
        image.putpixel((1,1),(0,0,0,255))
        bundle=self.produce(image,d)
        self.assertEqual(inspect_candidate(bundle,"area")[2]["status"],"stalled")
        with self.assertRaises(InvalidInput):
            export_p1(bundle,"area",self.reveal,"Name",self.root/"export")
        design=self.root/"abort-design.json"
        write_json(design,self.design)
        aborted=self.root/"aborted"
        import_image(self.source,design,aborted,max_lines=0)
        self.assertFalse(load_json(aborted/"area-128-result.json")["certified"])
        with self.assertRaises(InvalidInput):
            export_p1(aborted,"area-128",self.reveal,"Name",self.root/"abort-export")

    def test_p1_rejects_color_rectangular_and_wrong_assets(self):
        for w,h,mode in ((2,1,"mono"),(2,2,"color")):
            d=self.small_design(w,h,mode)
            image=Image.new("RGBA",(w,h),(0,0,0,255))
            bundle=self.produce(image,d,folder=mode)
            with self.assertRaises(InvalidInput):
                export_p1(bundle,"area",self.reveal,"Name",self.root/"export")
        for svg in ('<svg width="40" height="40"><script/></svg>',
                    '<svg width="40" height="40"><image href="https://example.com"/></svg>',
                    '<!DOCTYPE svg><svg width="40" height="40"/>',
                    '<svg width="20" height="20"/>', '<svg width="40" height="41"/>'):
            path=self.root/"bad.svg"
            path.write_text(svg)
            with self.assertRaises(InvalidInput):
                validate_reveal(path,40)

    def test_safe_metadata_offline_html_and_file_handoff(self):
        d=copy.deepcopy(self.design)
        d["origin"]='<script>alert("unsafe")</script>'
        bundle=self.produce(d=d)
        markup=(bundle/"index.html").read_text(encoding="utf-8")
        self.assertNotIn('<script>',markup)
        self.assertIn('&lt;script&gt;',markup)
        self.assertIn('1 Pixel je Zelle',markup)
        self.assertIn('contour-40',markup)
        self.assertEqual((bundle/"original.png").read_bytes(),(self.source).read_bytes())
        for name in ('normalized.png','briefing.txt','area-128-raster.png','area-128-logic.json'):
            self.assertTrue((bundle/name).is_file())

    def test_cli_real_files_and_failure_json(self):
        cmd=[sys.executable,"-m","tools.puzzle_production","import-image","--input",str(self.source),"--design",str(self.design_file),"--output-dir",str(self.root/"cli")]
        done=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(done.returncode,0,done.stderr)
        self.assertEqual(json.loads(done.stdout)["status"],"produced")
        done=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(done.returncode,2)
        self.assertFalse(json.loads(done.stdout)["certified"])


if __name__ == "__main__":
    unittest.main()
