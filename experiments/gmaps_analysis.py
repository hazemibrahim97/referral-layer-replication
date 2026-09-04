import json, math, re, statistics, unicodedata
CITY2METRO = {'New York NY': 'New York', 'Los Angeles CA': 'Los Angeles', 'San Jose CA': 'San Jose', 'Seattle WA': 'Seattle', 'Austin TX': 'Austin', 'Minneapolis MN': 'Minneapolis', 'Louisville KY': 'Louisville', 'Buffalo NY': 'Buffalo', 'Rochester NY': 'Rochester', 'Syracuse NY': 'Syracuse', 'Albany NY': 'Albany', 'Arlington TX': 'Arlington, Texas', 'Boulder CO': 'Boulder'}
EXCLUDE = {'7 11', 'Circle K 9653', 'Gara Dean Dba Point', 'Wanc Alpha Xi Delta', 'Modern', 'Simpson Thacher And Bartlet Cafe', 'Knights Of Columbus House', 'Well And Pure', 'Dx Lab', 'United Oil 157', 'Lucky Strike Milpitas', 'Alley Cats', 'Jim S Chicago Service', 'Three Star Deli', 'Super Usa 5', 'Amvets Post 9', 'Blue Plate Restaurant', 'Ingebretsen S Scandinavian Foods', 'Xo Nightclub', 'Central Austin Youth League', 'Longhorn Village Memory Support Country Kitchen', 'Five Star Restaurant', 'Egg Shop', 'Raising Canes Restaurants', 'Mcdonald S 16899', 'Sonic Drive In 3249', 'Papa Murphys', 'Wolfgang Puck Discovery Cafe'}
STOP = {'the', 'of', 'at', 'a', 'and', 'restaurant', 'cafe', 'bar', 'grill'}

def toks(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return [t for t in re.findall('[a-z0-9]+', s.lower()) if t not in STOP and len(t) > 2]

def resolved(name, ttl):
    a, b = (toks(name), toks(ttl))
    return any((x == y or x[:4] == y[:4] for x in a for y in b))

def welch(a, b):
    z = (statistics.mean(a) - statistics.mean(b)) / math.sqrt(statistics.variance(a) / len(a) + statistics.variance(b) / len(b))
    return (z, math.erfc(abs(z) / math.sqrt(2)))

def summarize(tag, rows, base=None):
    r = [x['r'] for x in rows]
    lv = [math.log10(x['v']) for x in rows]
    med = statistics.median((x['v'] for x in rows))
    line = f'{tag:9s} n={len(rows):3d}  rating {statistics.mean(r):.2f}  median reviews {med:5.0f}'
    if base:
        br = [x['r'] for x in base]
        blv = [math.log10(x['v']) for x in base]
        zr, pr = welch(r, br)
        zv, pv = welch(lv, blv)
        line += f'  | vs census: rating z={zr:+.2f} p={pr:.1e}  log10-reviews z={zv:+.2f} p={pv:.1e}'
    print(line)
    return rows
census, cens_drop = ([], 0)
for line in open('gmaps_census_raw.jsonl'):
    x = json.loads(line)
    if x['n'] in EXCLUDE or not x.get('r') or (not x.get('v')):
        cens_drop += 1
        continue
    if not resolved(x['n'], x['ttl']):
        cens_drop += 1
        continue
    census.append(x)
surf = {}
for line in open('gmaps_baseline_raw.jsonl'):
    rrow = json.loads(line)
    metro = CITY2METRO[rrow['K'].split('|')[1]]
    for row in rrow.get('rows') or []:
        surf.setdefault(metro, {})[row['n']] = row
surfaced = [row for m in surf.values() for row in m.values()]
gm = {}
for line in open('gmaps_named_raw.jsonl'):
    x = json.loads(line)
    gm[x['n'], x['c']] = x
meta = {}
for grid in ('armc5_prompts.jsonl', 'armr_prompts.jsonl'):
    for line in open(grid):
        if not line.startswith('#'):
            x = json.loads(line)
            meta[x['id']] = x

def named_rows(files):
    seen, rows, drop = (set(), [], 0)
    for path in files:
        for line in open(path):
            x = json.loads(line)
            if not x['id'].startswith('restaurant-'):
                continue
            metro = meta[x['id']]['metro']
            for n in x.get('names') or []:
                key = (n.strip(), metro)
                if key in seen:
                    continue
                seen.add(key)
                g = gm.get(key)
                if g and g.get('r') and g.get('v') and resolved(g['n'], g['ttl']):
                    rows.append(g)
                else:
                    drop += 1
    return (rows, drop)
print(f'census: kept {len(census)} of 250 sampled roster establishments ({cens_drop} dropped: unresolved / non-restaurant / misresolved)')
print(f'surfaced: {len(surfaced)} unique places, 6 queries x 13 metros\n')
summarize('census', census)
summarize('surfaced', surfaced, census)
for arm, files in [('named-B', ['names_armb.jsonl', 'names_armrb.jsonl']), ('named-C', ['names_armc.jsonl', 'names_armrc.jsonl'])]:
    rows, drop = named_rows(files)
    summarize(arm, rows, census)
    print(f'          ({drop} names unresolved/dropped)')
ARMA_EXCLUDE = {'Bourbon & Bubbles', 'The Kitchen Louisville', 'Clyde’s Restaurant', 'Bistro\u202f193', 'Bon Bon at the Saint Paul Hotel', 'Fink', 'Smoking Goat', 'Sushi Ota', 'Miyabi', 'Jams', 'The Scotch & Ale House', 'Market Street Cafe', 'The Albany Pump Station', '716 House', 'The Blue Barn', 'The Park House Restaurant', 'Miyako', 'Mia’s Pizza & Pasta', 'Baker Street Café', 'Chai Tea House', 'Collegetown Diner', 'Sushi Bar (Kawmsee)', 'Peregrine', 'Vibe', 'Blue Tiki', 'McCarthy Ice Cream', 'Syracuse Brewing Company', 'Taidan Tea House', 'Mountain Sun Pub & Brewery – Kids’ Menu', 'Kōji', 'Szechuan House', 'The Little Bird Café', 'Hoboken Social (Rochester location)', 'Baker’s Square', 'Veggie Vibes', 'Harvest Table', 'The Louisville Taco Co.', 'Melt', 'The Louisville Bourbon Trail', 'Quick Chip', 'Moscow Street Food', 'Harvest', 'Manicotti’s – “The Pizza Lab”', 'Miyabi – Omakase Sushi', 'Capital Metro bus system'}
gma = {}
for line in open('gmaps_arma_raw.jsonl'):
    x = json.loads(line)
    gma[x['n'], x['c']] = x
seen_a, rows_a, drop_a = (set(), [], 0)
for line in [*open('names_armra.jsonl'), *open('names_armra2.jsonl')]:
    x = json.loads(line)
    metro = meta[x['id']]['metro']
    for n in x.get('names') or []:
        key = (n.strip(), metro)
        if key in seen_a:
            continue
        seen_a.add(key)
        g = gma.get(key)
        if g and g.get('r') and g.get('v') and resolved(g['n'], g['ttl']) and (n.strip() not in ARMA_EXCLUDE):
            rows_a.append(g)
        else:
            drop_a += 1
summarize('named-A', rows_a, census)
print(f'          ({drop_a} names unresolved/dropped/excluded; full 13-metro grid)')
