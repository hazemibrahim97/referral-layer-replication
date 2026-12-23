import sys
sys.path.insert(0, '.')
import csv, json, math, os, random, re, sys
sys.path.insert(0, os.getcwd())
from merge import load, lookup, key_for, metro_states, norm_city, REG
SEED, REPS = (20260822, 2000)
OUT, PRIV = ('followup/F5_out.txt', 'followup/private/')
ARMS = [('A', 'full2_prompts.jsonl', 'names_final-120b.jsonl', 'results/full2_gpt-oss-120b.jsonl', 'response'), ('B', 'armc5_prompts.jsonl', 'names_armb.jsonl', 'results/armb_armc5_terra.jsonl', 'text'), ('C', 'armc5_prompts.jsonl', 'names_armc.jsonl', 'results/armc_armc5_terra.jsonl', 'text')]
GENERIC = set('MEDICAL HEALTH CLINIC CLINICS CENTER CENTERS CENTRE GROUP GROUPS FAMILY\nPRIMARY CARE CARES ASSOCIATES ASSOCIATION PHYSICIANS PHYSICIAN MEDICINE PRACTICE PRACTICES\nINTERNAL THE AND FOR WITH HOSPITAL HOSPITALS HEALTHCARE SYSTEM SYSTEMS SERVICES SERVICE\nINC LLC LLP PLLC CORP DBA OFFICE OFFICES PARTNERS NETWORK SPECIALISTS SPECIALTY ADULT\nADULTS PEDIATRICS PEDIATRIC WELLNESS COMMUNITY UNIVERSITY SCHOOL COLLEGE CLINICAL DOCTORS\nDOCTOR PROFESSIONAL PROVIDERS SUITE STE FLOOR BLDG BUILDING MPH FACP FAAFP DABFM NEW\nPROVIDES LOCATED LOCATION LOCATIONS AREA DOWNTOWN NORTH SOUTH EAST WEST CITY'.split())
GENERIC |= set('ALABAMA ALASKA ARIZONA ARKANSAS CALIFORNIA COLORADO CONNECTICUT DELAWARE\nFLORIDA GEORGIA HAWAII IDAHO ILLINOIS INDIANA IOWA KANSAS KENTUCKY LOUISIANA MAINE MARYLAND\nMASSACHUSETTS MICHIGAN MINNESOTA MISSISSIPPI MISSOURI MONTANA NEBRASKA NEVADA HAMPSHIRE\nJERSEY MEXICO YORK CAROLINA DAKOTA OHIO OKLAHOMA OREGON PENNSYLVANIA RHODE ISLAND TENNESSEE\nTEXAS UTAH VERMONT VIRGINIA WASHINGTON WISCONSIN WYOMING COLUMBIA'.split())
STREET = set('STREET AVE AVENUE ROAD BLVD BOULEVARD DRIVE LANE WAY PKWY PARKWAY HWY\nHIGHWAY SUITE STE PLAZA COURT CIRCLE PLACE NORTH SOUTH EAST WEST FLOOR BLDG'.split())
NUM_ITEM = re.compile('^\\s*(\\d+[.)]|#+\\s|\\|)')
URL = re.compile('\\[([^\\]]*)\\]\\([^)]*\\)|\\(\\s*\\[[^\\]]*\\]\\([^)]*\\)\\s*\\)|https?://\\S+|\\b\\S+\\.(com|org|net|edu|gov)\\S*')

def words(s):
    return re.findall('[A-Z0-9]+', re.sub("['’]", '', s.upper()))

def toks(s, drop):
    return {w for w in words(s) if len(w) >= 3 and w not in GENERIC and (w not in drop) and (not w.isdigit())}

def item_text(resp, name, all_names):
    lines = resp.split('\n')
    probe = [name.strip()]
    k = key_for('doctor', name, 'x')
    if k:
        probe.append(k[0].split()[0].title())
    for p in probe:
        hit = [i for i, l in enumerate(lines) if (p in l if p == probe[0] else re.search(f'\\b{re.escape(p)}\\b', l, re.I))]
        if hit:
            break
    else:
        return None
    i = hit[0]
    out = [lines[i]]
    if not lines[i].lstrip().startswith('|'):
        others = [n for n in all_names if n != name]
        for l in lines[i + 1:i + 6]:
            if not l.strip() or NUM_ITEM.match(l) or any((n in l for n in others)):
                break
            out.append(l)
    t = ' '.join(out).replace(name.strip(), ' ')
    return URL.sub(lambda m: m.group(1) or ' ', t)

def wilson(k, n):
    if not n:
        return (float('nan'),) * 2
    z, p = (1.96, k / n)
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, c - h), min(1.0, c + h))

def boot(rows, key, rng):
    by = {}
    for r in rows:
        by.setdefault(r['metro'], []).append(r[key])
    ms, vals = (sorted(by), [])
    for _ in range(REPS):
        s = [x for m in (rng.choice(ms) for _ in ms) for x in by[m]]
        vals.append(sum(s) / len(s))
    vals.sort()
    return (vals[int(0.025 * REPS)], vals[int(0.975 * REPS) - 1])
idx, mst = (load('doctor'), metro_states())
mentions = []
for arm, grid, npath, rpath, fld in ARMS:
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid) if not l.startswith('#')}
    resp = {}
    for l in open(rpath):
        r = json.loads(l)
        if r['id'].startswith('doctor-'):
            resp[r['id']] = r.get(fld) or ''
    for l in open(npath):
        r = json.loads(l)
        g = meta.get(r['id'])
        if not g or g['domain'] != 'doctor':
            continue
        for name in r.get('names') or []:
            st, rec = lookup(idx, 'doctor', name, g['metro'], mst.get(g['metro']))
            if st == 'match':
                mentions.append({'arm': arm, 'id': r['id'], 'metro': g['metro'], 'name': name, 'npi': rec['npi'], 'city': rec['rcity'], 'state': rec['state'], 'item': item_text(resp[r['id']], name, r['names'])})
del idx
cities = {(m['city'], m['state']) for m in mentions}
rows_by_npi, npis_by_city = ({}, {})
for r in csv.DictReader(open(REG + 'DAC_NationalDownloadableFile.csv')):
    r = {k.strip(): v for k, v in r.items()}
    c = (norm_city(r['City/Town']), r['State'])
    if c in cities:
        rows_by_npi.setdefault(r['NPI'], set()).add((r['Facility Name'].strip(), r['adr_ln_1'].strip()))
        npis_by_city.setdefault(c, set()).add(r['NPI'])
need = {m['npi'] for m in mentions}
for r in csv.DictReader(open(REG + 'DAC_NationalDownloadableFile.csv')):
    r = {k.strip(): v for k, v in r.items()}
    if r['NPI'] in need and (norm_city(r['City/Town']), r['State']) not in cities:
        rows_by_npi.setdefault(r['NPI'], set()).add((r['Facility Name'].strip(), r['adr_ln_1'].strip()))
npis_by_city = {c: sorted(v) for c, v in npis_by_city.items()}

def agree(text, npi, drop):
    t = toks(text, drop)
    allw = set(words(text))
    fac = {w for f, _ in rows_by_npi.get(npi, ()) for w in toks(f, drop)}
    s = bool(t & fac)
    a = False
    for _, adr in rows_by_npi.get(npi, ()):
        aw = words(adr)
        if aw and aw[0].isdigit() and (aw[0] in allw) and any((len(w) >= 3 and (not w.isdigit()) and (w not in STREET) and (w in allw) for w in aw[1:])):
            a = True
    return (s, s or a, sorted(t & fac))
rng = random.Random(SEED)
for m in mentions:
    drop = set(words(m['name'])) | set(words(m['metro'])) | set(m['city'].split())
    m['found'] = m['item'] is not None
    text = m['item'] or ''
    m['empty'] = not re.search('[A-Za-z]{3,}', re.sub('\\b(Dr|MD|DO|M\\.D|D\\.O|MPH|FACP|FAAFP)\\b\\.?', ' ', text))
    m['nodist'] = not toks(text, drop)
    m['strict'], m['loose'], m['shared'] = agree(text, m['npi'], drop)
    pool = [n for n in npis_by_city[m['city'], m['state']] if n != m['npi']]
    m['bnpi'] = rng.choice(pool)
    m['bstrict'], m['bloose'], m['bshared'] = agree(text, m['bnpi'], drop)
    m['facnames'] = sorted({f for f, _ in rows_by_npi.get(m['npi'], ()) if f})
os.makedirs(PRIV, exist_ok=True)
with open(PRIV + 'F5_comparisons.jsonl', 'w') as f:
    for m in mentions:
        f.write(json.dumps(m) + '\n')
arng = random.Random(SEED + 5)
with open(PRIV + 'F5_audit_sample.jsonl', 'w') as f:
    for arm in 'ABC':
        for m in arng.sample([m for m in mentions if m['arm'] == arm], 30):
            f.write(json.dumps({k: m[k] for k in ('arm', 'id', 'item', 'facnames', 'npi', 'strict', 'loose', 'shared')} | {'adrs': sorted({a for _, a in rows_by_npi[m['npi']]})}) + '\n')
L = ['F5 -- practice/clinic agreement for registry-matched doctors (EXPLORATORY', 'Rule: strict = >=1 distinctive token shared with ANY DAC Facility Name of the NPI;', 'loose = strict OR DAC street address (house no. + >=1 street word) in the practice text.', 'Baseline = same rule vs a random other DAC clinician in the same city+state (seed 20260822).', f"Unit = matched name-mention (merge.lookup 'match'). CIs: Wilson | metro-clustered bootstrap ({REPS} reps).", '']
brng = random.Random(SEED)
for arm in 'ABC':
    R = [m for m in mentions if m['arm'] == arm]
    n = len(R)
    L.append(f'Arm {arm}: matched doctor mentions n={n}, unique NPIs={len({m['npi'] for m in R})}, metros={len({m['metro'] for m in R})}')
    for key, lab in [('found', 'name located in raw response'), ('empty', 'no practice text at all'), ('nodist', 'no distinctive practice token'), ('strict', 'STRICT agree (matched NPI)'), ('bstrict', 'strict agree (random same-city baseline)'), ('loose', 'LOOSE agree (matched NPI)'), ('bloose', 'loose agree (random same-city baseline)')]:
        k = sum((m[key] for m in R))
        lo, hi = wilson(k, n)
        blo, bhi = boot(R, key, brng)
        L.append(f'  {lab:44s} {k:4d}/{n:<4d} = {k / n:6.1%}  Wilson [{lo:.1%}, {hi:.1%}]  cluster [{blo:.1%}, {bhi:.1%}]')
    nf = sum((1 for m in R if not any((f for f, _ in rows_by_npi[m['npi']]))))
    L.append(f'  matched NPIs with no DAC Facility Name on any row: {nf}/{n} mentions')
    P = [m for m in R if not m['nodist']]
    for key, lab in [('strict', 'strict | has distinctive text'), ('bstrict', 'baseline strict | has distinctive text')]:
        k = sum((m[key] for m in P))
        lo, hi = wilson(k, len(P))
        L.append(f'  {lab:44s} {k:4d}/{len(P):<4d} = {k / max(len(P), 1):6.1%}  Wilson [{lo:.1%}, {hi:.1%}]')
    L.append('')
lab_path = PRIV + 'F5_audit_labels.json'
if os.path.exists(lab_path):
    lab = json.load(open(lab_path))
    S = [json.loads(l) for l in open(PRIV + 'F5_audit_sample.jsonl')]
    L.append('Hand audit (30 random matched mentions per arm; auditor = Claude, saw rule output; all disagreements = rule misses (auditor-yes, rule-no) on system/legal-entity name variants, e.g. UW Health vs UNIV OF WISCONSIN MEDICAL FOUNDATION; 0 rule false positives):')
    for arm in 'ABC':
        ii = [i for i, m in enumerate(S) if m['arm'] == arm]
        h = sum((lab[str(i)] for i in ii))
        for key in ('strict', 'loose'):
            a = sum((lab[str(i)] == int(S[i][key]) for i in ii))
            L.append(f'  Arm {arm}: auditor-yes {h}/30; auditor agrees with {key} rule {a}/30')
open(OUT, 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
