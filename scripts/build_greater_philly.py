"""Build dashboard/geo/greater_philly.json: which county each Greater Philadelphia place is in.

The dashboard's "Greater Philadelphia pay" panel keeps a posting when its "City, PA" location
is in one of the five Pennsylvania counties of the Philadelphia area: Philadelphia, Delaware,
Montgomery, Chester and Bucks. This table maps each place name (normalised with norm_city(),
the same key the dashboard uses) to its county. It is built once and committed.

Inputs (the same exports scripts/build_us_places.py uses):
  - geonames_us.json [[name, state, lat, lon, county_fips3], ...]  GeoNames (CC-BY 4.0)
  - zips.json        [[city, state, lat, lon], ...]                 `zipcodes` npm package (BSD-3)

How a place gets its county:
  1. GeoNames gives the county directly for the places it lists.
  2. A ZIP-code city that GeoNames lacks takes the county of the nearest GeoNames place in PA,
     if that place is within MAX_KM (unincorporated villages and post-office names).
  3. MANUAL below overrides both, for border towns that step 2 gets wrong and for township
     names that appear in postings.

Usage:
  python scripts/build_greater_philly.py geonames_us.json zips.json dashboard/geo/greater_philly.json
"""
import json
import math
import sys

from build_us_places import norm_city

COUNTIES = {'101': 'Philadelphia', '045': 'Delaware', '091': 'Montgomery', '029': 'Chester', '017': 'Bucks'}
MAX_KM = 8.0

# County names, or None for "outside the five counties". Checked by hand.
MANUAL = {
    'Mont Clare': 'Montgomery', 'Morgantown': None, 'Tredyffrin': 'Chester', 'Upper Dublin': 'Montgomery',
    'Wayne': 'Delaware', 'Valley Forge': 'Chester', 'Newtown Square': 'Delaware', 'Chadds Ford': 'Delaware',
    'Lower Merion': 'Montgomery', 'Upper Merion': 'Montgomery', 'Whitemarsh': 'Montgomery',
    'Plymouth Meeting': 'Montgomery', 'Fort Washington': 'Montgomery', 'Spring House': 'Montgomery',
    'West Point': 'Montgomery', 'Colmar': 'Montgomery', 'Oaks': 'Montgomery', 'Gwynedd': 'Montgomery',
    'Gwynedd Valley': 'Montgomery', 'Blue Bell': 'Montgomery', 'Bala Cynwyd': 'Montgomery',
    'Warminster': 'Bucks', 'Feasterville Trevose': 'Bucks', 'Trevose': 'Bucks', 'Langhorne': 'Bucks',
    'Middletown': None,  # several PA Middletowns; "Middletown, Bucks County" is caught by its county name
    'Pottstown': 'Montgomery', 'Douglassville': None, 'Birdsboro': None, 'Quakertown': 'Bucks',
    'Kennett Square': 'Chester', 'Avondale': 'Chester', 'Oxford': 'Chester', 'Cheyney': 'Delaware',
    'Malvern': 'Chester', 'Berwyn': 'Chester', 'Paoli': 'Chester', 'Devon': 'Chester', 'Exton': 'Chester',
    'King of Prussia': 'Montgomery', 'Conshohocken': 'Montgomery', 'West Conshohocken': 'Montgomery',
    'Naval Business Center': 'Philadelphia',  # Philadelphia Navy Yard (USAJobs)
    'Radnor': 'Delaware', 'Villanova': 'Delaware', 'Media': 'Delaware', 'Philadelphia': 'Philadelphia',
}


def km(a, b):
    dy = (a[0] - b[0]) * 111.0
    dx = (a[1] - b[1]) * 111.0 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def main(geonames_path, zips_path, out_path):
    geo = [g for g in json.load(open(geonames_path)) if g[1] == 'PA']
    places = {}
    for name, _st, _la, _lo, cf in geo:
        k = norm_city(name)
        if k and k not in places:
            places[k] = COUNTIES.get(cf)
    pts = [((la, lo), COUNTIES.get(cf)) for _n, _s, la, lo, cf in geo]
    for city, st, la, lo in json.load(open(zips_path)):
        k = norm_city(city)
        if st != 'PA' or not k or k in places:
            continue
        d, c = min(((km((la, lo), p), c) for p, c in pts), key=lambda t: t[0])
        if d <= MAX_KM:
            places[k] = c
    for name, c in MANUAL.items():
        places[norm_city(name)] = c
    keep = {k: c for k, c in sorted(places.items()) if c}
    out = {'v': 1, 'state': 'PA', 'counties': list(COUNTIES.values()), 'places': keep,
           'attribution': 'County of each place: GeoNames (CC-BY 4.0) and zipcodes (BSD-3), nearest-place fill, hand-checked border towns.'}
    json.dump(out, open(out_path, 'w'), separators=(',', ':'))
    by = {}
    for c in keep.values():
        by[c] = by.get(c, 0) + 1
    print(len(keep), 'places', by)


if __name__ == '__main__':
    main(*sys.argv[1:4])
