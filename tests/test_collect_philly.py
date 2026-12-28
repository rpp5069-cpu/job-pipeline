"""C3-C6: collect_philly unit tests, CLI archive tests, and fake-Jooble tests."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from unittest.mock import patch, MagicMock

HERE = os.path.dirname(__file__)
SCRIPTS = os.path.join(HERE, '..', 'scripts')
ARCHIVE = os.path.join('C:\\', 'Projects', 'archive', 'philly_all_occupations_2026-12-16.json')

sys.path.insert(0, SCRIPTS)
import collect_philly as cp  # noqa: E402


# ---------------------------------------------------------------------------
# Unit tests — no archive, no network
# ---------------------------------------------------------------------------

class TestCleanOnlyUnit(unittest.TestCase):
    """clean_only() on synthetic temp files; no archive or network required."""

    def _write_tmp(self, data):
        f = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8')
        json.dump(data, f)
        f.close()
        return f.name

    def test_resets_cursor_when_keywords_change(self):
        path = self._write_tmp({
            'metadata': {
                'keywords': ['old_a', 'old_b'],
                'cursor': 270,
                'empty_searches': [[1, 'old_a', 'Philadelphia, PA']],
                'searches_per_sweep': 50,
            },
            'postings': [],
        })
        try:
            cp.clean_only(path)
            with open(path, encoding='utf-8') as f:
                meta = json.load(f)['metadata']
            self.assertEqual(meta['cursor'], 0)
            self.assertEqual(meta['empty_searches'], [])
            self.assertEqual(meta['keywords'], cp.KEYWORDS)
            self.assertEqual(meta['searches_per_sweep'], len(cp.plan()))
        finally:
            os.unlink(path)

    def test_keeps_cursor_when_keywords_unchanged(self):
        path = self._write_tmp({
            'metadata': {
                'keywords': cp.KEYWORDS,
                'cursor': 270,
                'empty_searches': [[1, 'physician', 'Philadelphia, PA']],
                'searches_per_sweep': 50,
            },
            'postings': [],
        })
        try:
            cp.clean_only(path)
            with open(path, encoding='utf-8') as f:
                meta = json.load(f)['metadata']
            self.assertEqual(meta['cursor'], 270)
            self.assertNotEqual(meta['empty_searches'], [])
            self.assertEqual(meta['searches_per_sweep'], len(cp.plan()))
        finally:
            os.unlink(path)

    def test_handles_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'nonexistent.json')
            result = cp.clean_only(path)
            self.assertEqual(result, 1)


class TestMainStartsAtPageOne(unittest.TestCase):
    """After clean_only with changed keywords, main() first request must be page 1."""

    def test_first_request_is_page_one_after_reset(self):
        import datetime

        path = tempfile.mktemp(suffix='.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({
                'metadata': {
                    'keywords': ['old_x'],
                    'cursor': 270,
                    'empty_searches': [],
                    'searches_per_sweep': 50,
                },
                'postings': [],
            }, f)
        old_budget, old_start, old_end = cp.BUDGET, cp.START, cp.END
        try:
            cp.clean_only(path)
            cp.BUDGET = 1
            today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
            cp.START = today
            cp.END = today
            os.environ['JOOBLE_KEY'] = 'fake_key'

            class FakeResp:
                status_code = 200
                def json(self): return {'jobs': []}

            with mock.patch('requests.post', return_value=FakeResp()) as fake_post:
                cp.main(path)

            self.assertTrue(fake_post.called, 'expected at least one API call')
            payload = fake_post.call_args_list[0].kwargs.get('json', {})
            self.assertEqual(payload.get('page'), 1, 'first request must be page 1')
        finally:
            cp.BUDGET = old_budget
            cp.START = old_start
            cp.END = old_end
            if os.path.exists(path):
                os.unlink(path)


# ---------------------------------------------------------------------------
# Archive tests — skip when archive absent
# ---------------------------------------------------------------------------

@unittest.skipUnless(os.path.exists(ARCHIVE), f'archive absent: {ARCHIVE}')
class TestWithArchiveData(unittest.TestCase):
    """Archive structure sanity check."""

    def test_archive_has_expected_structure(self):
        with open(ARCHIVE, encoding='utf-8') as f:
            d = json.load(f)
        self.assertIn('postings', d)
        self.assertIn('metadata', d)
        self.assertGreater(len(d['postings']), 0)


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
        self.assertGreater(kept, 400, f'Expected ~518 kept, got {kept}')
        self.assertLess(kept, 650, f'Expected ~518 kept, got {kept}')

    def test_clean_only_no_network(self):
        """--clean-only must not require JOOBLE_KEY."""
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


# ---------------------------------------------------------------------------
# Fake-Jooble tests — no archive, no real network
# ---------------------------------------------------------------------------

class TestCollectorWithFakeJooble(unittest.TestCase):
    """C6.4: collector filters outside jobs, saves domain, resets cursor on keyword change."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, 'philly_all.json')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_main(self, fake_jobs, env_extra=None):
        """Run collect_philly.main() with requests.post mocked to return fake_jobs."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'jobs': fake_jobs}

        env = {'JOOBLE_KEY': 'testkey', 'PHL_START': '2000-01-01', 'PHL_END': '2099-12-31',
               'PHL_BUDGET': '1', 'PHL_MAX_PAGES': '1', 'PHL_PER_PAGE': '50'}
        if env_extra:
            env.update(env_extra)

        with patch.dict(os.environ, env):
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

    def test_skills_from_snippet(self):
        """New postings get technical and O*NET skills from the title and Jooble's snippet."""
        fake_jobs = [
            {'title': 'Data Engineer', 'company': 'Tech Co', 'location': 'Philadelphia, PA', 'salary': '',
             'snippet': '<b>Build</b> ETL pipelines in Python &amp; SQL on AWS. Good storage skills.'},
        ]
        self._run_main(fake_jobs)
        with open(self.path, encoding='utf-8') as f:
            out = json.load(f)
        p = out['postings'][0]
        self.assertEqual(p['required_skills'], ['Python', 'SQL', 'ETL', 'AWS'])
        self.assertIn('Programming', p['onet_skills'])
        self.assertEqual(p['skills_from'], 'snippet')
        self.assertNotIn('snippet', p)
        self.assertIn('skills_extractor', out['metadata'])
        self.assertIn('onet_mapper', out['metadata'])

    def test_skills_added_to_older_posting_when_seen_again(self):
        """A posting saved before skills were recorded gets them when a search returns it again."""
        old = {'hash_id': cp.make_hash('Data Analyst', 'Analytics Co', 'Philadelphia, PA, US'),
               'title': 'Data Analyst', 'company': 'Analytics Co', 'location': 'Philadelphia, PA, US',
               'salary': '', 'job_url': '', 'posted_date': '', 'source': 'Jooble', 'search_keyword': 'data analyst',
               'search_location': 'Philadelphia, PA', 'first_seen': '2000-01-01', 'last_seen': '2000-01-01',
               'days_seen': 1, 'domain': 'DATA_ANALYTICS'}
        with open(self.path, 'w') as f:
            json.dump({'metadata': {}, 'postings': [old]}, f)
        self._run_main([{'title': 'Data Analyst', 'company': 'Analytics Co', 'location': 'Philadelphia, PA',
                         'salary': '', 'snippet': 'Reporting in Tableau and Excel.'}])
        with open(self.path, encoding='utf-8') as f:
            out = json.load(f)
        p = out['postings'][0]
        self.assertEqual(p['required_skills'], ['Tableau', 'Excel'])
        self.assertEqual(p['skills_from'], 'snippet')
        self.assertEqual(p['first_seen'], '2000-01-01')
        self.assertEqual(out['metadata']['runs'][-1]['skills_added_to_older'], 1)

    def test_cursor_resets_on_keyword_change(self):
        """If the saved keywords don't match KEYWORDS, cursor is reset to 0."""
        old_store = {
            'metadata': {'cursor': 999, 'keywords': ['old keyword'], 'empty_searches': [[1, 'old', 'loc']]},
            'postings': []
        }
        with open(self.path, 'w') as f:
            json.dump(old_store, f)
        self._run_main([])
        with open(self.path, encoding='utf-8') as f:
            out = json.load(f)
        self.assertNotEqual(out['metadata'].get('cursor'), 999)


if __name__ == '__main__':
    unittest.main()
