"""Tests for collect_philly.py — all tests use temporary files with fake rows."""
import json
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

sys.path.insert(0, os.path.dirname(__file__))
import collect_philly as cp


class TestCleanOnly(unittest.TestCase):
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
        path = tempfile.mktemp(suffix='.json')
        try:
            result = cp.clean_only(path)
            self.assertEqual(result, 1)
        finally:
            if os.path.exists(path):
                os.unlink(path)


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
        try:
            cp.clean_only(path)
            old_budget, old_start, old_end = cp.BUDGET, cp.START, cp.END
            cp.BUDGET = 1
            today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
            cp.START = today
            cp.END = today
            os.environ['JOOBLE_KEY'] = 'fake_key'

            class FakeResp:
                status_code = 200
                def json(self): return {'jobs': []}

            # requests is imported inside main(), patch via the requests module
            import requests as req_module
            with mock.patch.object(req_module, 'post', return_value=FakeResp()) as fake_post:
                cp.main(path)

            cp.BUDGET = old_budget
            cp.START = old_start
            cp.END = old_end

            self.assertTrue(fake_post.called, 'expected at least one API call')
            call_kwargs = fake_post.call_args_list[0].kwargs
            payload = call_kwargs.get('json', {})
            self.assertEqual(payload.get('page'), 1, 'first request must be page 1')
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestWithArchiveData(unittest.TestCase):
    _ARCHIVE = r'C:\Projects\archive\philly_all_occupations_2026-12-16.json'

    @unittest.skipUnless(
        os.path.exists(r'C:\Projects\archive\philly_all_occupations_2026-12-16.json'),
        'Archive file not present on this machine — skipping'
    )
    def test_archive_has_expected_structure(self):
        with open(self._ARCHIVE, encoding='utf-8') as f:
            d = json.load(f)
        self.assertIn('postings', d)
        self.assertIn('metadata', d)
        self.assertGreater(len(d['postings']), 0)


if __name__ == '__main__':
    unittest.main()
