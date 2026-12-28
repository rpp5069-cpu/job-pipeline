"""Shared helpers for the national dashboard tour kit."""
import json, os

KIT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(KIT, '..', '..', '..'))
WORK = os.environ.get('TOUR_WORK', os.path.join(KIT, 'work'))

def load_config():
    return json.load(open(os.path.join(KIT, 'config.json')))

def load_script(cfg=None):
    """script.json with {tour_date} filled in. Captions are what viewers read; spoken text may differ."""
    cfg = cfg or load_config()
    s = json.load(open(os.path.join(KIT, 'script.json')))
    for ln in s['lines']:
        ln['caption'] = ln['caption'].replace('{tour_date}', cfg['tour_date'])
        if 'spoken' in ln: ln['spoken'] = ln['spoken'].replace('{tour_date}', cfg['tour_date'])
    return s

def spoken_text(ln, cfg):
    if ln.get('spoken'): return ln['spoken']
    t = ln['caption']
    for a, b in cfg['substitutions']: t = t.replace(a, b)
    return t

def load_baseline(cfg):
    """The installed tour's timeline. Before the first install there is none: build with --audio kokoro-all."""
    f = os.path.join(ROOT, cfg['baseline']['timeline'])
    if not os.path.exists(f): return {}, {'lines': [], 'total': 0}
    b = json.load(open(f))
    return {l['id']: l for l in b['lines']}, b
