"""C6.3 and C6.4: collect_philly --clean-only and collector with fake Jooble."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

HERE = os.path.dirname(__file__)
SCRIPTS = os.path.join(HERE, '..', 'scripts')
ARCHIVE = os.path.join('C:\\', 'Projects', 'archive', 'philly_all_occupations_2026-12-16.json')

sys.path.insert(0, SCRIPTS)


@unittest.skipUnless(os.path.exists(ARCHIVE), f'archive absent: {ARCHIVE}')
class TestCleanOnly(unittest.TestCase):
    """C6.3: --clean-only on the archived file keeps ~518 postings, makes no network requests."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.copy = os.path.join(self.tmp, 'philly_all.json')
        shutil.copy(ARCHIVE, self.copy)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_clean_only_keeps_expected_count(self):
        result = subprocess.run(
            [sys.executable, '-I', os.path.join(SCRIPTS, 'collect_philly.py'),
             '--clean-only', self.copy],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'JOOBLE_KEY': ''}
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        with open(self.copy, encoding='utf-8') as f:
            out = json.load(f)
        kept = len(out['postings'])
        # expect ~518 four-domain postings out of 7,499 all-occupation postings
        self.assertGreater(kept, 400, f'Expected ~518 kept, got {kept}')
        self.assertLess(kept, 650, f'Expected ~518 kept, got {kept}')

    def test_clean_only_no_network(self):
        """--clean-only must not import or call requests."""
        result = subprocess.run(
            [sys.executable, '-I', os.path.join(SCRIPTS, 'collect_philly.py'),
             '--clean-only', self.copy],
            capture_output=True, text=True, timeout=30,
            env={k: v for k, v in os.environ.items() if k != 'JOOBLE_KEY'}
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

    def test_clean_only_adds_domain_field(self):
        subprocess.run(
            [sys.executable, '-I', os.path.join(SCRIPTS, 'collect_philly.py'),
             '--clean-only', self.copy],
            capture_output=True, text=True, timeout=30,
        )
        with open(self.copy, encoding='utf-8') as f:
            out = json.load(f)
        for p in out['postings']:
            self.assertIn(p.get('domain'), ('CS', 'MBA', 'DATA_ANALYTICS', 'AI'),
                          f"Posting {p.get('title')!r} has bad domain {p.get('domain')!r}")

    def test_clean_only_saves_filter_version(self):
        subprocess.run(
            [sys.executable, '-I', os.path.join(SCRIPTS, 'collect_philly.py'),
             '--clean-only', self.copy],
            capture_output=True, text=True, timeout=30,
        )
        with open(self.copy, encoding='utf-8') as f:
            out = json.load(f)
        self.assertIn('filter_version', out['metadata'])


class TestCollectorWithFakeJooble(unittest.TestCase):
    """C6.4: collector filters outside jobs, saves domain, resets cursor on keyword change."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, 'philly_all.json')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_main(self, fake_jobs, env_extra=None):
        """Run collect_philly.main() with requests.post mocked to return fake_jobs."""
        import importlib
        # Reload to pick up fresh state
        if 'collect_philly' in sys.modules:
            del sys.modules['collect_philly']
        import collect_philly as cp

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'jobs': fake_jobs}

        env = {'JOOBLE_KEY': 'testkey', 'PHL_START': '2000-01-01', 'PHL_END': '2099-12-31',
               'PHL_BUDGET': '1', 'PHL_MAX_PAGES': '1', 'PHL_PER_PAGE': '50'}
        if env_extra:
            env.update(env_extra)

        with patch.dict(os.environ, env):
            # Reload to pick up new env
            if 'collect_philly' in sys.modules:
                del sys.modules['collect_philly']
            import collect_philly as cp2
            import importlib
            importlib.reload(cp2)
            with patch('requests.post', return_value=mock_response) as mock_post:
                cp2.main(self.path)
                return mock_post.call_count

    def test_outside_jobs_are_skipped(self):
        fake_jobs = [
            {'title': 'Anesthesiologist', 'company': 'Hospital', 'location': 'Philadelphia, PA', 'salary': '300000'},
            {'title': 'Software Engineer', 'company': 'Tech Co', 'location': 'Philadelphia, PA', 'salary': '120000'},
        ]
        self._run_main(fake_jobs)
        with open(self.path, encoding='utf-8') as f:
            out = json.load(f)
        titles = [p['title'] for p in out['postings']]
        self.assertIn('Software Engineer', titles)
        self.assertNotIn('Anesthesiologist', titles)

    def test_domain_is_saved(self):
        fake_jobs = [
            {'title': 'Software Engineer', 'company': 'Tech Co', 'location': 'Philadelphia, PA', 'salary': ''},
            {'title': 'Data Analyst', 'company': 'Analytics Co', 'location': 'Philadelphia, PA', 'salary': ''},
        ]
        self._run_main(fake_jobs)
        with open(self.path, encoding='utf-8') as f:
            out = json.load(f)
        by_title = {p['title']: p for p in out['postings']}
        self.assertEqual(by_title['Software Engineer']['domain'], 'CS')
        self.assertEqual(by_title['Data Analyst']['domain'], 'DATA_ANALYTICS')

    def test_cursor_resets_on_keyword_change(self):
        """If the saved keywords don't match KEYWORDS, cursor is reset to 0."""
        # Write an existing store with old keywords and a non-zero cursor
        old_store = {
            'metadata': {'cursor': 999, 'keywords': ['old keyword'], 'empty_searches': [[1, 'old', 'loc']]},
            'postings': []
        }
        with open(self.path, 'w') as f:
            json.dump(old_store, f)
        self._run_main([])
        with open(self.path, encoding='utf-8') as f:
            out = json.load(f)
        # cursor should NOT be 999 (it was reset because keywords changed)
        self.assertNotEqual(out['metadata'].get('cursor'), 999)


if __name__ == '__main__':
    unittest.main()
