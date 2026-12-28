"""Location helpers shared by the weekly notebook and scripts/build_cumulative.py.

normalize_location() turns a source location (USAJobs LocationName, Jooble location) into
"City, ST, US". The state is read from the part after the city and matched as a whole name,
so "Washington, District of Columbia" is DC (not WA), "Charleston, West Virginia" is WV
(not VA) and "Kansas City, Missouri" is MO (not KS).

The same function is pasted into CS_MBA_AI_USAJobs_Jooble_Master_Combiner_v3_Dashboard.ipynb
(the notebook also runs on its own in Colab); tests/test_locations.py checks the two match.

repair_location() fixes values written by the old notebook code, which looked for state names
anywhere in the text and so labelled Washington, DC and Fort Washington, PA as Washington State,
and left Michigan unabbreviated.
"""
import re

STATE_MAP = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS',
    'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV',
    'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY',
    'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK',
    'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT',
    'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV',
    'Wisconsin': 'WI', 'Wyoming': 'WY', 'District of Columbia': 'DC',
}

# Old notebook output -> correct state. Only cities that the old substring match mislabelled.
OLD_LABEL_FIXES = {
    ('washington', 'WA'): 'DC',            # USAJobs "Washington, District of Columbia", Jooble "Washington, DC"
    ('washington navy yard', 'WA'): 'DC',  # USAJobs "Washington Navy Yard, District of Columbia"
    ('fort washington', 'WA'): 'PA',       # Jooble "Fort Washington, PA" (Toll Brothers, Jefferson, ...)
}


def normalize_location(raw):
    if not raw: return 'Unknown, US'
    raw = str(raw).strip()
    if ', US' in raw: return raw
    lookup = {k.lower(): v for k, v in STATE_MAP.items()}
    lookup.update({v.lower(): v for v in STATE_MAP.values()})

    def state_of(text):
        t = re.sub(r'\s+\d{5}(?:-\d{4})?$', '', text)       # "NY 10001" -> "NY"
        t = re.sub(r'\s+', ' ', t.replace('.', '')).strip().lower()  # "D.C." -> "dc"
        return lookup.get(t)

    parts = [p.strip() for p in raw.split(',') if p.strip()]
    while len(parts) > 1 and parts[-1].replace('.', '').lower() in ('us', 'usa', 'united states'):
        parts.pop()
    if not parts: return 'Unknown, US'
    for part in reversed(parts[1:]):                         # the state comes after the city
        abbr = state_of(part)
        if abbr: return f'{parts[0]}, {abbr}, US'
    if len(parts) == 1:
        if re.fullmatch(r'washington\s+d\.?\s?c\.?', parts[0], flags=re.I):
            return 'Washington, DC, US'                      # "Washington DC", "Washington D.C."
        abbr = state_of(parts[0])
        if abbr: return f'{abbr}, US'                        # a state on its own, e.g. "Virginia"
    # Last resort: a full state name, as whole words, after the city (longest names first)
    tail = ', '.join(parts[1:]) if len(parts) > 1 else parts[0]
    for full in sorted(STATE_MAP, key=len, reverse=True):
        if re.search(r'\b' + re.escape(full) + r'\b', tail):
            return f'{parts[0]}, {STATE_MAP[full]}, US' if len(parts) > 1 else f'{STATE_MAP[full]}, US'
    if 'remote' in raw.lower(): return 'Remote, US'
    return f'{raw}, US'


def repair_location(loc):
    """Fix a stored "City, ST, US" value written by the old notebook code. Returns it unchanged if fine."""
    parts = [t.strip() for t in (loc or '').split(',')]
    if len(parts) != 3 or parts[2] != 'US':
        return loc
    fix = OLD_LABEL_FIXES.get((parts[0].lower(), parts[1]))
    if fix:
        parts[1] = fix
    elif parts[1] in STATE_MAP:            # "Detroit, Michigan, US" -> "Detroit, MI, US"
        parts[1] = STATE_MAP[parts[1]]
    else:
        return loc
    return ', '.join(parts)
