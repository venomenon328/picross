"""Cheap actual-JS bridge checks; no browser/IndexedDB or npm installation."""
from pathlib import Path
import shutil
import subprocess
import unittest


class StorageContractTests(unittest.TestCase):
    def test_actual_storage_bridge(self):
        node = shutil.which('node')
        self.assertIsNotNone(node, 'tools module requires Node for storage_contract.cjs; never silently skip')
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([node, str(root/'tools/web_tests/storage_contract.cjs'),
                                 str(root/'game/web/storage.js')], capture_output=True,
                                text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertCountEqual(
            [line for line in result.stdout.splitlines() if line.startswith('PASS ')],
            [
                'PASS unavailable persistent backend',
                'PASS generations and unacknowledged view',
                'PASS failed transaction and explicit retry',
                'PASS slot-error isolation and thrown IDB construction',
                'PASS isolated preference error, latest change and retry',
                'PASS recent callback ownership, isolation and retry',
                'PASS latest clue font, stale callbacks and retry',
                'PASS language generations, isolated errors, retry and exit',
                'PASS account persistence ticket ownership and retry',
                'PASS guest exit waits for profile confirmation, cancellation and timeout',
            ],
        )
