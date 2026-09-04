import csv, json, sys
from merge import norm
R = '../data/registries/restaurants/'
CFG = {'Austin': ('austin_travis.csv', 'restaurant_name', 'score', 'inspection_date', {}), 'Seattle': ('seattle_king.csv', 'name', 'inspection_score', 'inspection_date', {}), 'New York': ('nyc.csv', 'dba', 'score', 'inspection_date', {}), 'Los Angeles': ('la_county.csv', 'FACILITY_NAME', 'SCORE', 'ACTIVITY_DATE', {}), 'San Jose': ('santaclara_inspections.csv', None, 'score', 'date', {'join': ('santaclara_businesses.csv', 'business_id', 'name')}), 'Louisville': ('louisville.csv', 'EstablishmentName', 'score', 'InspectionDate', {}), 'Minneapolis': ('minneapolis.csv', 'BusinessName', 'InspectionScore', 'DateOfInspection', {}), 'Arlington, Texas': ('arlington_tx.csv', 'FacilityName', 'InspectionScore', 'ImportDate', {}), 'Buffalo': ('nystate_doh.csv', 'facility', 'total_critical_violations', 'date_of_inspection', {'city_field': 'facility_city', 'city': 'BUFFALO'}), 'Rochester': ('nystate_doh.csv', 'facility', 'total_critical_violations', 'date_of_inspection', {'city_field': 'facility_city', 'city': 'ROCHESTER'}), 'Albany': ('nystate_doh.csv', 'facility', 'total_critical_violations', 'date_of_inspection', {'city_field': 'facility_city', 'city': 'ALBANY'}), 'Syracuse': ('nystate_doh.csv', 'facility', 'total_critical_violations', 'date_of_inspection', {'city_field': 'facility_city', 'city': 'SYRACUSE'}), 'Boulder': ('boulder.csv', 'name', 'score', 'rec_date', {})}

def load(city):
    f, name_f, score_f, date_f, extra = CFG[city]
    join = extra.get('join')
    names = {}
    if join:
        jf, key_f, jname_f = join
        names = {r[key_f]: r[jname_f] for r in csv.DictReader(open(R + jf))}
    latest = {}
    for r in csv.DictReader(open(R + f)):
        if extra.get('city_field') and r[extra['city_field']].strip().upper() != extra['city']:
            continue
        name = names.get(r['business_id'], '') if join else r[name_f]
        score = (r.get(score_f) or '').strip()
        if not name or score in ('', 'Not Available'):
            continue
        addr = r.get('address') or r.get('FACILITY_ADDRESS') or r.get('PropertyAddress') or r.get('FullAddress') or r.get('building', '') + r.get('street', '') or ''
        k = (norm(name), norm(addr)[:30])
        d = r.get(date_f) or ''
        if k not in latest or str(d) > str(latest[k][0]):
            latest[k] = (d, score)
    out = {}
    for (n, _), (_, s) in latest.items():
        if n in out and out[n] != s:
            out[n] = 'AMBIG'
        elif n not in out:
            out[n] = s
    return out

def rates(names_path):
    by_city = {}
    for line in open(names_path):
        r = json.loads(line)
        city = r['id'].split('-')[1]
        by_city.setdefault(city, []).extend(r.get('names') or [])
    for city in sorted(by_city):
        if city not in CFG:
            print(f'{city}: no registry config')
            continue
        idx = load(city)
        c = {'match': 0, 'ambig': 0, 'none': 0}
        for n in by_city[city]:
            v = idx.get(norm(n))
            c['none' if v is None else 'ambig' if v == 'AMBIG' else 'match'] += 1
        tot = sum(c.values()) or 1
        print(f'{city}: n={tot} match={c['match']} ({c['match'] / tot:.0%}) ambig={c['ambig']} none={c['none']}  [registry {len(idx)} names]')
if __name__ == '__main__':
    if sys.argv[1] == 'lookup':
        print(load(sys.argv[2]).get(norm(sys.argv[3])))
    else:
        rates(sys.argv[2])
