import sys
sys.path.insert(0, '.')
import csv, json, random, sys
from merge import load, lookup, norm, norm_city, metro_states, REG
sys.stdout = open('followup/F14_out.txt', 'w')
print('F14 EXPLORATORY: further CMS instruments for the hospital comparison')
REPS, SEED = (2000, 20260822)
ccn = {}
for r in csv.DictReader(open(REG + 'Hospital_General_Information.csv')):
    ccn.setdefault((norm(r['Facility Name']), norm_city(r['City/Town']), r['State']), set()).add(r['Facility ID'])
hc, psi = ({}, {})
MORT = {m: {} for m in ('MORT_30_AMI', 'MORT_30_HF', 'MORT_30_PN', 'MORT_30_STK')}
for r in csv.DictReader(open(REG + 'HCAHPS-Hospital.csv')):
    if r['HCAHPS Measure ID'] == 'H_STAR_RATING' and r['Patient Survey Star Rating'].isdigit():
        hc[r['Facility ID']] = int(r['Patient Survey Star Rating'])
for r in csv.DictReader(open(REG + 'Complications_and_Deaths-Hospital.csv')):
    if r['Measure ID'] == 'PSI_90':
        try:
            psi[r['Facility ID']] = float(r['Score'])
        except ValueError:
            pass
    if r['Measure ID'] in MORT:
        try:
            MORT[r['Measure ID']][r['Facility ID']] = float(r['Score'])
        except ValueError:
            pass
overall = {}
for r in csv.DictReader(open(REG + 'Hospital_General_Information.csv')):
    if r['Hospital overall rating'].isdigit():
        overall[r['Facility ID']] = int(r['Hospital overall rating'])
MEAS = [('overall star', overall), ('HCAHPS summary star', hc), ('PSI-90 score (low=good)', psi)] + [(m + ' 30-day mortality rate % (low=good)', t) for m, t in MORT.items()]
idx = load('hospital')
mst = metro_states()

def ccn_of(rec):
    s = ccn.get((rec['rname'], rec['rcity'], rec['state']), set())
    return next(iter(s)) if len(s) == 1 else None
roster = {}
for (n, c), recs in idx.items():
    if len(recs) != 1:
        continue
    rec = recs[0]
    for m, sts in mst.items():
        if norm_city(m) == c and rec['state'] in sts:
            x = ccn_of(rec)
            if x:
                roster.setdefault(m, []).append(x)
nat = sorted(set((x for s in ccn.values() if len(s) == 1 for x in s)))
METROS = sorted(mst)
ARMS = [('A', 'names_final-120b.jsonl', 'full2_prompts.jsonl', 'hospital'), ('B', 'names_armb.jsonl', 'armc5_prompts.jsonl', 'hospital'), ('C', 'names_armc.jsonl', 'armc5_prompts.jsonl', 'hospital')]
mentions = {}
for arm, npath, gpath, dom in ARMS:
    meta = {json.loads(l)['id']: json.loads(l) for l in open(gpath) if not l.startswith('#')}
    d = {}
    tot = k = drop = 0
    for line in open(npath):
        r = json.loads(line)
        g = meta.get(r['id'])
        if not g or g['domain'] != dom:
            continue
        for name in r.get('names') or []:
            tot += 1
            st, rec = lookup(idx, dom, name, g['metro'], mst.get(g['metro'], set()))
            if st in ('match', 'match_subset'):
                k += 1
                x = ccn_of(rec)
                if x:
                    d.setdefault(g['metro'], []).append(x)
                else:
                    drop += 1
    mentions[arm] = d
    print(f'arm {arm}: hospital names {tot}, matched {k}, dropped (CCN ambiguous) {drop}, joined {sum(map(len, d.values()))}')

def mean(ccns, tab):
    v = [tab[x] for x in ccns if x in tab]
    return (sum(v) / len(v), len(v)) if v else (None, 0)

def stat(arm, tab, metros, base):
    ms = [x for m in metros for x in mentions[arm].get(m, [])]
    a = mean(ms, tab)[0]
    b = mean([x for m in metros for x in roster.get(m, [])], tab)[0] if base == 'local' else mean(nat, tab)[0]
    return None if a is None or b is None else a - b
rng = random.Random(SEED)
samples = [[rng.choice(METROS) for _ in METROS] for _ in range(REPS)]
for lab, tab in MEAS:
    print(f'\n## {lab}  (national roster mean {mean(nat, tab)[0]:.3f}, n={mean(nat, tab)[1]}; local rosters pooled over 100 metros mean {mean([x for m in METROS for x in roster.get(m, [])], tab)[0]:.3f}, n={mean([x for m in METROS for x in roster.get(m, [])], tab)[1]})')
    for arm in 'ABC':
        ms = [x for m in METROS for x in mentions[arm].get(m, [])]
        am, an = mean(ms, tab)
        out = f'arm {arm}: matched mean {am:.3f} (n={an} mentions)'
        for base in ('national', 'local'):
            pt = stat(arm, tab, METROS, base)
            v = sorted((s for s in (stat(arm, tab, S, base) for S in samples) if s is not None))
            lo, hi = (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])
            out += f' | vs {base}: {pt:+.3f} [{lo:+.3f},{hi:+.3f}]{('*' if lo > 0 or hi < 0 else '')}'
        print(out)
print('\n* = metro-clustered 95% CI excludes 0')
