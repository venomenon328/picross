"""PE-PFLEGE-C (#1115): certified raster suggestions from a reveal image."""
from io import BytesIO
from pathlib import Path
import shutil
import tempfile
import unittest

from PIL import Image, ImageDraw

from tests.puzzle_production.catalog_fixtures import registered
from tools.puzzle_production import editor_change as edit, editor_raster_offer as offer, raster_parameters


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def motif():
    """A 5 × 5 arrow, 20 pixels per cell, on white."""
    image = Image.new('RGBA', (100, 100), (255, 255, 255, 255))
    draw = ImageDraw.Draw(image)
    for x, y in ((2, 0), (1, 1), (2, 1), (3, 1), (0, 2), (1, 2), (2, 2), (3, 2), (4, 2), (2, 3), (2, 4)):
        draw.rectangle((x * 20, y * 20, x * 20 + 19, y * 20 + 19), fill=(32, 32, 32, 255))
    stream = BytesIO()
    image.save(stream, format='PNG')
    return stream.getvalue()


class RasterOfferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix='pe-offer-base-')
        registered(Path(cls.fixture.name), stem='offer', save_slot='offer')

    @classmethod
    def tearDownClass(cls): cls.fixture.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pe-offer-')
        self.root = Path(self.temp.name)/'checkout'
        shutil.copytree(Path(self.fixture.name)/'base', self.root)
        self.detail = edit.detail(self.root, 'pz-current')

    def tearDown(self): self.temp.cleanup()

    def test_current_reveal_offers_new_certified_rasters_and_writes_nothing(self):
        before = snapshot(self.root)
        result = offer.offer(self.root, 'pz-current', self.detail['snapshot'])
        self.assertEqual(before, snapshot(self.root))
        self.assertEqual((result['format'], result['source']), (offer.FORMAT, 'current'))
        self.assertEqual(result['definition_sha256'], self.detail['definition_sha256'])
        self.assertTrue(result['candidates'])
        for row in result['candidates']:
            self.assertNotEqual(row['text'], self.detail['raster']['text'])
            self.assertIn('%d × %d' % (row['width'], row['height']), row['label'])
        # A taken suggestion passes the regular raster plan with a complete proof.
        plan = edit.plan(self.root, {'id': 'pz-current', 'metadata': None, 'text': result['candidates'][0]['text'],
                                     'profile': 'line', 'reveal': None, 'background': None},
                         work=Path(self.temp.name)/'work')
        self.assertIsNotNone(plan['quality'])

    def test_imported_png_is_the_source_and_a_stale_catalog_rejects(self):
        result = offer.offer(self.root, 'pz-current', self.detail['snapshot'], motif())
        self.assertEqual(result['source'], 'import')
        arrow = '0 0 1 0 0\n0 1 1 1 0\n1 1 1 1 1\n0 0 1 0 0\n0 0 1 0 0'
        self.assertIn(arrow, [row['text'] for row in result['candidates']])
        with self.assertRaisesRegex(ValueError, 'Catalog changed'):
            offer.offer(self.root, 'pz-current', 'stale')

    def test_color_corridor_keeps_the_palette_and_stays_near_the_current_size(self):
        definition = {'width': 30, 'height': 3, 'palette': [{'id': 1, 'color': 'AA0000'}, {'id': 3, 'color': '00aa00'},
                                                           {'id': 4, 'color': '0000aa'}]}
        corridor = raster_parameters.validate(offer.corridor(definition, 'color'))
        self.assertEqual([corridor['constraints']['width'][k] for k in ('target', 'minimum', 'maximum')], [30, 20, 32])
        self.assertEqual([corridor['constraints']['height'][k] for k in ('minimum', 'maximum')], [3, 5])
        self.assertEqual(corridor['constraints']['foreground_colors']['maximum'], 3)
        design, back = offer.template(definition, 'color', Image.new('RGBA', (4, 4), (250, 250, 250, 255)))
        self.assertEqual(design['background'], '#fafafa')
        self.assertEqual([p['rgb'] for p in design['palette']], ['#aa0000', '#00aa00', '#0000aa'])
        self.assertEqual(back, {'c1': 1, 'c3': 3, 'c4': 4})


if __name__ == '__main__':
    unittest.main()
