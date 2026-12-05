"""Change-scoped counterprobes for selective Python tool execution."""
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from ci_tools import ToolGroup, execute_suite, load_suite, validate_inventory


class ToolRunnerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.enterContext(patch.object(sys, 'path', [temporary.name, *sys.path]))

    def write(self, name, source=''):
        self.addCleanup(sys.modules.pop, name, None)
        (self.directory / f'{name}.py').write_text(source, encoding='utf-8')

    def test_inventory_rejects_unassigned_absent_and_duplicate_files(self):
        self.write('test_b_inventory')
        group = ToolGroup(('test_b_inventory.py',))
        validate_inventory(self.directory, {'group': group})
        for groups, expected in (
            ({}, "unassigned=['test_b_inventory.py']"),
            ({'group': ToolGroup(('test_b_missing.py',))}, "absent=['test_b_missing.py']"),
            ({'group': group, 'other': group}, "duplicate=['test_b_inventory.py']"),
        ):
            with self.subTest(expected=expected):
                with self.assertRaises(ValueError) as error:
                    validate_inventory(self.directory, groups)
                self.assertIn(expected, str(error.exception))

    def test_import_of_fixture_module_does_not_run_its_suite(self):
        self.write('test_b_fixture', '''
import unittest

class FixtureTests(unittest.TestCase):
    def test_must_not_execute(self):
        self.fail('fixture suite was selected')

def value():
    return 3
''')
        self.write('test_b_selected', '''
import unittest
import test_b_fixture

class SelectedTests(unittest.TestCase):
    def test_helper(self):
        self.assertEqual(test_b_fixture.value(), 3)
''')
        suite, expected = load_suite(['test_b_selected.py'], self.directory)
        self.assertEqual(expected, ['test_b_selected.SelectedTests.test_helper'])
        self.assertEqual(execute_suite(suite, expected, stream=StringIO()).testsRun, 1)
        self.write('test_b_foreign', 'from test_b_fixture import FixtureTests\n')
        with self.assertRaisesRegex(ValueError, 'Foreign test'):
            load_suite(['test_b_foreign.py'], self.directory)

    def test_loader_rejects_missing_empty_error_and_duplicate_cases(self):
        self.write('test_b_empty')
        self.write('test_b_loader', '''
def load_tests(loader, suite, pattern):
    raise RuntimeError('synthetic loader failure')
''')
        self.write('test_b_duplicate', '''
import unittest

class SelectedTests(unittest.TestCase):
    def test_once(self):
        pass

def load_tests(loader, suite, pattern):
    return unittest.TestSuite([suite, suite])
''')
        for name, error in (
            ('test_b_missing', 'Missing selected'),
            ('test_b_empty', 'Empty tool test suite'),
            ('test_b_loader', 'synthetic loader failure'),
            ('test_b_duplicate', 'duplicate test IDs'),
        ):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, error):
                load_suite([f'{name}.py'], self.directory)

    def test_execution_rejects_missing_results_and_undeclared_skips(self):
        self.write('test_b_result', '''
import unittest

class NoOutcomeTests(unittest.TestCase):
    def test_no_outcome(self):
        pass

    def run(self, result):
        result.startTest(self)
        result.stopTest(self)
''')
        suite, expected = load_suite(['test_b_result.py'], self.directory)
        with self.assertRaisesRegex(ValueError, 'results differ'):
            execute_suite(suite, expected, stream=StringIO())
        self.write('test_b_skip', '''
import unittest

class SkippedTests(unittest.TestCase):
    @unittest.skip('missing dependency')
    def test_skip(self):
        pass
''')
        suite, expected = load_suite(['test_b_skip.py'], self.directory)
        with self.assertRaisesRegex(ValueError, 'Unpermitted.*missing dependency'):
            execute_suite(suite, expected, stream=StringIO())
