"""Remove Jooble posting text from a MASTER-style JSON before it is published on GitHub Pages.

    python scripts/strip_jooble_text.py data/latest.json

Jooble's API snippets may not be redistributed, so the published copy keeps every Jooble field except
`description`. USAJOBS records are federal public data and are left unchanged. The dashboard does not
read `description`. Safe to run more than once.
"""
import json, sys


def strip(path):
    with open(path, encoding='utf-8') as fh:
        data = json.load(fh)
    recs = data if isinstance(data, list) else data.get('postings', [])
    n = 0
    for r in recs:
        if (r.get('source') or '').lower() == 'jooble' and 'description' in r:
            del r['description']; n += 1
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(',', ':'))
    print(f'{path}: removed description from {n:,} Jooble records ({len(recs):,} records in file)')


if __name__ == '__main__':
    for p in sys.argv[1:]:
        strip(p)
