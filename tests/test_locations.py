"""Location parsing: Washington, DC must not become Washington State."""
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from locations import normalize_location, repair_location  # noqa: E402

CASES = {
    # USAJobs LocationName
    'Washington, District of Columbia': 'Washington, DC, US',
    'Washington Navy Yard, District of Columbia': 'Washington Navy Yard, DC, US',
    'Seattle, Washington': 'Seattle, WA, US',
    'Charleston, West Virginia': 'Charleston, WV, US',
    'Kansas City, Missouri': 'Kansas City, MO, US',
    'Kansas City, Kansas': 'Kansas City, KS, US',
    'Detroit, Michigan': 'Detroit, MI, US',
    'Indianapolis, Indiana': 'Indianapolis, IN, US',
    'District of Columbia': 'DC, US',
    'Anywhere in the U.S. (remote job)': 'Remote, US',
    # Jooble location
    'Washington, DC': 'Washington, DC, US',
    'Washington, D.C.': 'Washington, DC, US',
    'Washington DC': 'Washington, DC, US',
    'Fort Washington, PA': 'Fort Washington, PA, US',
    'Washington, PA': 'Washington, PA, US',
    'Arlington, VA': 'Arlington, VA, US',
    'New York, NY 10001': 'New York, NY, US',
    'Boston, MA': 'Boston, MA, US',
    'Remote': 'Remote, US',
    'Austin, TX, US': 'Austin, TX, US',
    '': 'Unknown, US',
}


def test_normalize_location():
    for raw, want in CASES.items():
        assert normalize_location(raw) == want, raw


def test_notebook_copy_matches():
    """The weekly notebook keeps its own copy of normalize_location; it must behave the same."""
    nb = json.load(open(os.path.join(ROOT, 'CS_MBA_AI_USAJobs_Jooble_Master_Combiner_v3_Dashboard.ipynb')))
    src = next(''.join(c['source']) for c in nb['cells'] if 'def normalize_location(raw):' in ''.join(c['source']))
    m = re.search(r"^def normalize_location\(raw\):\n(?:(?:    .*|)\n)+", src, re.M)
    ns = {}
    exec(m.group(0), ns)
    for raw, want in CASES.items():
        assert ns['normalize_location'](raw) == want, raw


def test_repair_location():
    assert repair_location('Washington, WA, US') == 'Washington, DC, US'
    assert repair_location('Washington Navy Yard, WA, US') == 'Washington Navy Yard, DC, US'
    assert repair_location('Fort Washington, WA, US') == 'Fort Washington, PA, US'
    assert repair_location('Detroit, Michigan, US') == 'Detroit, MI, US'
    assert repair_location('Seattle, WA, US') == 'Seattle, WA, US'
    assert repair_location('Berlin, Germany, US') == 'Berlin, Germany, US'
    assert repair_location('Remote, US') == 'Remote, US'
