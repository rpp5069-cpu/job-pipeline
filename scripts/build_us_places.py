"""Build dashboard/geo/us_places.json: a "City, ST" -> [lat, lon] lookup for the city map.

The dashboard places each posting on the map by looking up its "City, ST" location in this
table, so the table must cover every US place a posting might name. It is built once from
public datasets and committed; it does not need rebuilding each week.

Sources (export each to JSON first, see README note at the bottom):
  - zips.json        [[city, state, lat, lon], ...]   from the `zipcodes` npm package (BSD-3)
  - geonames_us.json [[name, state, lat, lon, county_fips3], ...]
                                                       from `cities.json` (GeoNames, CC-BY 4.0)
  - counties.json    [[fips5, county_name], ...]      from `us-atlas` counties-10m (US Census)

Output format (compact):
  {"v": 1, "places": {"PA": {"pittsburgh": [40.44, -79.99], ...}, ...},
   "aliases": {...}, "attribution": "..."}
Keys are normalised with norm_city() below; the dashboard applies the same normalisation.

Usage:
  python scripts/build_us_places.py zips.json geonames_us.json counties.json dashboard/geo/us_places.json
"""
import json
import re
import sys
from collections import defaultdict

STATE_FIPS = {
    '01': 'AL', '02': 'AK', '04': 'AZ', '05': 'AR', '06': 'CA', '08': 'CO', '09': 'CT', '10': 'DE',
    '11': 'DC', '12': 'FL', '13': 'GA', '15': 'HI', '16': 'ID', '17': 'IL', '18': 'IN', '19': 'IA',
    '20': 'KS', '21': 'KY', '22': 'LA', '23': 'ME', '24': 'MD', '25': 'MA', '26': 'MI', '27': 'MN',
    '28': 'MS', '29': 'MO', '30': 'MT', '31': 'NE', '32': 'NV', '33': 'NH', '34': 'NJ', '35': 'NM',
    '36': 'NY', '37': 'NC', '38': 'ND', '39': 'OH', '40': 'OK', '41': 'OR', '42': 'PA', '44': 'RI',
    '45': 'SC', '46': 'SD', '47': 'TN', '48': 'TX', '49': 'UT', '50': 'VT', '51': 'VA', '53': 'WA',
    '54': 'WV', '55': 'WI', '56': 'WY', '72': 'PR',
}

# Military installations and other non-city names seen in USAJobs postings, placed by hand
# at the installation (coordinates rounded to 2 decimals, ~1 km).
MANUAL = {
    'VA': {'naval base': [36.95, -76.31], 'little creek amphibious base': [36.92, -76.18],
           'joint base langley-eustis': [37.08, -76.36], 'joint expeditionary base little creek-fort story': [36.92, -76.18],
           'fort belvoir': [38.71, -77.15], 'quantico': [38.52, -77.29], 'dahlgren': [38.33, -77.04],
           'pentagon': [38.87, -77.06]},
    'DC': {'joint base anacostia-bolling': [38.84, -77.01], 'washington navy yard': [38.87, -76.99],
           'washington': [38.90, -77.04]},
    'HI': {'pearl harbor naval base': [21.35, -157.95], 'camp h.m. smith marine corp base': [21.39, -157.90], 'pearl harbor': [21.35, -157.95], 'hickam afb': [21.33, -157.95],
           'joint base pearl harbor-hickam': [21.35, -157.95], 'schofield barracks': [21.50, -158.06]},
    'RI': {'naval base newport': [41.52, -71.32]},
    'PA': {'naval support activity': [40.23, -76.85], 'new cumberland defense logistics center': [40.23, -76.85],
           'naval support activity mechanicsburg': [40.23, -76.98], 'tobyhanna': [41.18, -75.42]},
    'MD': {'fort meade': [39.11, -76.74], 'fort george g meade': [39.11, -76.74], 'aberdeen proving ground': [39.47, -76.13],
           'joint base andrews': [38.81, -76.87], 'patuxent river': [38.28, -76.41]},
    'TX': {'joint base san antonio': [29.45, -98.46], 'fort cavazos': [31.13, -97.78], 'fort hood': [31.13, -97.78],
           'fort bliss': [31.81, -106.42]},
    'NC': {'fort liberty': [35.14, -79.00], 'fort bragg': [35.14, -79.00], 'camp lejeune': [34.68, -77.34]},
    'GA': {'fort eisenhower': [33.42, -82.14], 'fort gordon': [33.42, -82.14], 'fort moore': [32.36, -84.95]},
    'AL': {'redstone arsenal': [34.68, -86.65]},
    'OH': {'wright-patterson afb': [39.82, -84.05], 'wright patterson afb': [39.82, -84.05]},
    'CO': {'peterson sfb': [38.82, -104.70], 'schriever sfb': [38.80, -104.53], 'buckley sfb': [39.70, -104.75]},
    'NJ': {'joint base mcguire-dix-lakehurst': [40.02, -74.59], 'picatinny arsenal': [40.95, -74.56]},
    'NE': {'offutt afb': [41.12, -95.91]},
    'UT': {'hill afb': [41.12, -111.97], 'hill air force base': [41.12, -111.97]},
    'WA': {'joint base lewis-mcchord': [47.11, -122.56], 'bangor': [47.72, -122.71]},
}


# Second batch: the most common installation names still unmatched after the first build.
MANUAL_MORE = {
    'CA': {'foster': [37.56, -122.27], 'naval air station san diego': [32.70, -117.20], 'china lake': [35.69, -117.69],
           'naval station complex': [32.68, -117.12], 'mather afb': [38.56, -121.30], 'moffett field': [37.41, -122.05],
           'point loma complex': [32.70, -117.24]},
    'DC': {'district of columbia': [38.90, -77.04]},
    'CO': {'peterson afb': [38.82, -104.70]},
    'FL': {'macdill afb': [27.85, -82.52], 'naval air station jacksonville': [30.24, -81.68],
           'naval air station pensacola': [30.35, -87.29], 'kennedy space center': [28.57, -80.65]},
    'TX': {'fort sam houston': [29.46, -98.43], 'randolph afb': [29.53, -98.28], 'kelly afb': [29.38, -98.58]},
    'VA': {'langley afb': [37.08, -76.36], 'naval shipyard': [36.82, -76.30], 'tysons corner': [38.92, -77.23]},
    'GA': {'glynco': [31.25, -81.47], 'albany marine corps logistics base': [31.55, -84.06]},
    'AL': {'maxwell afb': [32.38, -86.36]},
    'MD': {'fort meade naval facilities': [39.11, -76.74], 'fort detrick': [39.44, -77.43],
           'national maritime intelligence center': [38.84, -76.93]},
    'PA': {'indiantown gap': [40.44, -76.59], 'naval business center': [39.89, -75.17], 'letterkenny army depot': [39.98, -77.70]},
    'OK': {'tinker afb': [35.42, -97.39]},
}
for _st, _m in MANUAL_MORE.items():
    MANUAL.setdefault(_st, {}).update(_m)


def norm_city(s):
    """Same normalisation as normCity() in dashboard/index.html. Keep them in step."""
    s = (s or '').lower()
    s = s.replace('&', ' and ')
    s = re.sub(r"[.'’]", '', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    s = re.sub(r'^st\b', 'saint', s)
    s = re.sub(r'^ft\b', 'fort', s)
    s = re.sub(r'^mt\b', 'mount', s)
    s = re.sub(r'\b(afb)\b', 'air force base', s)
    # Spaces are dropped so "Mc Lean" / "McLean" and "De Kalb" / "DeKalb" share one key.
    return re.sub(r'\s+', '', s)


def main(zips_path, geonames_path, counties_path, out_path):
    acc = defaultdict(lambda: [0.0, 0.0, 0])   # (state, city) -> sum lat, sum lon, n

    def add(state, city, lat, lon):
        k = (state, norm_city(city))
        if not k[1]:
            return
        a = acc[k]
        a[0] += lat; a[1] += lon; a[2] += 1

    for city, st, lat, lon in json.load(open(zips_path)):
        if st and lat is not None and lon is not None:
            add(st, city, float(lat), float(lon))

    # GeoNames fills places that have no ZIP of their own (e.g. many census-designated places).
    county_pts = defaultdict(list)
    for name, st, lat, lon, c3 in json.load(open(geonames_path)):
        if (st, norm_city(name)) not in acc:
            add(st, name, lat, lon)
        if c3:
            county_pts[(st, c3)].append((lat, lon))

    places = defaultdict(dict)
    for (st, c), (la, lo, n) in acc.items():
        places[st][c] = [round(la / n, 3), round(lo / n, 3)]

    # Counties: "Montgomery County, MD" -> mean of GeoNames places in that county.
    added_counties = 0
    for fips, name in json.load(open(counties_path)):
        st = STATE_FIPS.get(fips[:2])
        pts = county_pts.get((st, fips[2:]))
        if not st or not pts:
            continue
        key = norm_city(name + ' county')
        if key not in places[st]:
            places[st][key] = [round(sum(p[0] for p in pts) / len(pts), 3), round(sum(p[1] for p in pts) / len(pts), 3)]
            added_counties += 1

    for st, m in MANUAL.items():
        for c, ll in m.items():
            places[st][norm_city(c)] = ll

    out = {
        'v': 1,
        'attribution': 'Place coordinates: zipcodes (BSD-3), GeoNames (CC-BY 4.0), US Census counties via us-atlas.',
        'places': {st: dict(sorted(v.items())) for st, v in sorted(places.items())},
    }
    with open(out_path, 'w') as f:
        json.dump(out, f, separators=(',', ':'))
    total = sum(len(v) for v in places.values())
    print(f'{total} places in {len(places)} states (+{added_counties} counties) -> {out_path}')


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])

# README note — exporting the sources (Node, run once):
#   npm i zipcodes@8 cities.json us-atlas@3
#   node -e "const z=require('zipcodes');require('fs').writeFileSync('zips.json',JSON.stringify(Object.values(z.codes).filter(o=>o.country==='US').map(o=>[o.city,o.state,o.latitude,o.longitude])))"
#   node -e "require('fs').writeFileSync('geonames_us.json',JSON.stringify(require('cities.json').filter(x=>x.country==='US').map(x=>[x.name,x.admin1,+x.lat,+x.lng,x.admin2])))"
#   node -e "const t=require('us-atlas/counties-10m.json');require('fs').writeFileSync('counties.json',JSON.stringify(t.objects.counties.geometries.map(g=>[g.id,g.properties.name])))"
