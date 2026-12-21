"""Degree and experience wording picked up by scripts/requirements_text.py."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
from requirements_text import degrees, years, add_requirements  # noqa: E402


class TestRequirements(unittest.TestCase):
    def test_degrees(self):
        for text, want in [
            ("Candidates should have a bachelor's in engineering", ['bachelor']),
            ('Bachelor’s or Master’s degree in CS', ['bachelor', 'advanced']),
            ('BS/MS in Computer Science', ['bachelor', 'advanced']),
            ('Bachelors degree required', ['bachelor']),
            ('MBA preferred', ['advanced']), ('Ph.D. in statistics', ['advanced']),
            ('an advanced degree is a plus', ['advanced']), ('undergraduate degree', ['bachelor']),
            ('master data management, Scrum Master, MS Excel, BA team', []),
            ('Philadelphia Job Segment: Financial Analyst, Finance MBA, Equity', []),
            ('', []), (None, [])]:
            self.assertEqual(degrees(text), want, text)

    def test_years(self):
        for text, want in [
            ('5+ years of experience with SQL', 5), ('at least 1–3 years of relevant experience', 1),
            ('Experience Level: Mid to Senior (4–8+ years)', 4), ('With 60 years of experience across industries', None),
            ('a 2-year fixed-term position', None), ('3 yrs experience, 7 years of management experience', 3), (None, None)]:
            self.assertEqual(years(text), want, text)

    def test_nothing_stored_when_nothing_stated(self):
        p = {}
        add_requirements(p, 'Join our team')
        self.assertEqual(p, {})


if __name__ == '__main__':
    unittest.main()
