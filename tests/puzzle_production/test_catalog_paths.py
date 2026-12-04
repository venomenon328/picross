"""Windows 8.3 aliases in external roots (#1029); identity elsewhere."""
import ctypes
import os
from pathlib import Path
import tempfile
import unittest

from tools.puzzle_production import catalog_io as io
from tools.puzzle_production.contract import InvalidInput


def short_name(path):
    """The 8.3 alias of an existing path, or the path itself if the volume has none."""
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
    return Path(buffer.value) if 0 < length < len(buffer) else Path(path)


class ShortNames(unittest.TestCase):
    def test_paths_without_alias_are_unchanged(self):
        for value in ('relative/dir~1/file.txt', '/abs/plain/path', 'C:/Users/plain'):
            if os.name != 'nt' or '~' not in value:
                self.assertEqual(Path(value), io.expand_short_names(value))

    def test_alias_expands_and_case_check_still_applies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / 'Langer Ordnername mit Umlaut ä'
            (root / 'Inhalt').mkdir(parents=True)
            (root / 'Inhalt' / 'datei.txt').write_text('x', encoding='utf-8')
            alias = short_name(root) if os.name == 'nt' else root
            expanded = io.expand_short_names(alias / 'Inhalt' / 'neu.txt')
            self.assertEqual(root / 'Inhalt' / 'neu.txt', expanded)
            self.assertTrue(io.external(alias / 'Inhalt' / 'datei.txt').samefile(root / 'Inhalt' / 'datei.txt'))
            self.assertEqual(b'x', io.read(alias / 'Inhalt', 'datei.txt', 16))
            if os.name == 'nt':
                # A wrong-case spelling of a normal component is still a collision.
                with self.assertRaises(InvalidInput):
                    io.external(alias / 'INHALT' / 'datei.txt')


if __name__ == '__main__':
    unittest.main()
