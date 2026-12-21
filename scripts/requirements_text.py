"""Degree and years-of-experience mentions in a posting's text.

degrees(text)   -> list from ['bachelor', 'advanced'], whichever the text names
years(text)     -> smallest number of years of experience the text asks for, or None

Only what the text says is recorded. Jooble returns a short snippet, so most Jooble postings name
neither; an empty result means "not stated in the saved text", not "no requirement". The text also
doesn't separate required from preferred reliably, so both count as a mention.
"""
import re

REQUIREMENTS_VERSION = 'req-v1 (2026-12-21)'

# Jooble pages sometimes append tag lists such as "Job Segment: Financial Analyst, Finance MBA, ...".
_TAGS = re.compile(r'job segment\s*:.*?(?:$|\n|#)', re.I | re.S)
_Q = r"['’‘]?"
BACHELOR = re.compile(
    rf"\bbachelor{_Q}s?\b|\bbaccalaureate\b|\bundergraduate degree\b|\b(?:four|4)[- ]year (?:college |university )?degree\b"
    r"|\bB\.\s?[SA]\.|\bB\.?Sc\b|\b(?:BS|BA)\s?/\s?(?:BS|BA|MS|MA)\b|\b(?:BS|BA) (?:degree|in [A-Z])")
ADVANCED = re.compile(
    rf"\bmaster{_Q}s (?:degree|in|or|of|preferred|required)\b|\bmaster[’'‘]s\b|\bmasters?\s?/\s?ph\.?d|\bMBA\b|\bPh\.?\s?D\b"
    r"|\bdoctora(?:te|l)\b|\b(?:advanced|graduate|postgraduate) degree\b"
    r"|\bM\.\s?S\.|\bM\.?Sc\b|\b(?:BS|BA)\s?/\s?(?:MS|MA)\b|\bMS (?:degree|in [A-Z])")
_CI_B = re.compile(BACHELOR.pattern.split(r'|\bB\.\s?[SA]\.')[0], re.I)
_CI_A = re.compile(ADVANCED.pattern.split(r'|\bMBA\b')[0] + r'|\bdoctora(?:te|l)\b|\b(?:advanced|graduate|postgraduate) degree\b', re.I)
YEARS = re.compile(
    r"\b(\d{1,2})\s*\+?\s*(?:(?:-|–|—|to)\s*\d{1,2}\s*\+?\s*)?(?:years|yrs)\b[’']?\s*(?:of\s+)?(?:[\w/&,-]+\s+){0,5}?experience\b"
    r"|\bexperience\b[^.]{0,25}?\(?(\d{1,2})\s*\+?\s*(?:(?:-|–|—|to)\s*\d{1,2}\s*\+?\s*)?(?:years|yrs)\b", re.I)
_COMPANY = re.compile(r"(?:with|over|more than|nearly|our|has|have)\s+(?:over\s+|more than\s+)?$", re.I)


def degrees(text):
    t = _TAGS.sub(' ', text or '')
    out = []
    if BACHELOR.search(t) or _CI_B.search(t): out.append('bachelor')
    if ADVANCED.search(t) or _CI_A.search(t): out.append('advanced')
    return out


def years(text):
    t = text or ''
    found = []
    for m in YEARS.finditer(t):
        n = int(m[1] or m[2])
        if not 1 <= n <= 20: continue                              # "60 years of experience" describes the company
        if n >= 10 and _COMPANY.search(t[:m.start()][-30:]): continue
        found.append(n)
    return min(found) if found else None


def add_requirements(p, text):
    """Store what the text states on posting p; nothing is stored when it states nothing."""
    d, y = degrees(text), years(text)
    if d: p['degrees'] = d
    if y is not None: p['exp_years'] = y
