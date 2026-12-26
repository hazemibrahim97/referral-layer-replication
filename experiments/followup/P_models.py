import json, random, statistics, sys
sys.path.insert(0, '.')
from merge import load, lookup, metro_states
from firm_bands import band
CONFIGS = [('aug-terra-B', 'followup/names_rb_aug_b.jsonl', 'rb400'), ('aug-terra-C', 'followup/names_rb_aug_c.jsonl', 'rb400'), ('dec-terra-B', 'followup/names_rb_terra_b.jsonl', 'rb400'), ('dec-terra-C', 'followup/names_rb_terra_c.jsonl', 'rb400'), ('terra-exa5', 'followup/names_rb_terra_exa.jsonl', 'rb400'), ('sonnet55-B', 'followup/names_rb_sonnet_b.jsonl', 'rb400'), ('sonnet55-C', 'followup/names_rb_sonnet_c.jsonl', 'rb400'), ('gem38f-B', 'followup/names_rb_gemini_b.jsonl', 'rb400'), ('gem38f-C', 'followup/names_rb_gemini_google_c.jsonl', 'rb400'), ('gem38f-exa-C', 'followup/names_rb_gemini_c.jsonl', 'rb400'), ('aug-terra-B/200', 'followup/names_rb_aug_b.jsonl', 'rb200'), ('aug-terra-C/200', 'followup/names_rb_aug_c.jsonl', 'rb200'), ('sol-B/200', 'followup/names_rb_sol_b.jsonl', 'rb200'), ('sol-C/200', 'followup/names_rb_sol_c.jsonl', 'rb200')]
PAIRS = [('aug-terra-B', 'aug-terra-C'), ('dec-terra-B', 'dec-terra-C'), ('dec-terra-B', 'terra-exa5'), ('sonnet55-B', 'sonnet55-C'), ('gem38f-B', 'gem38f-C'), ('gem38f-B', 'gem38f-exa-C'), ('aug-terra-B/200', 'aug-terra-C/200'), ('sol-B/200', 'sol-C/200'), ('aug-terra-C', 'dec-terra-C'), ('aug-terra-B', 'dec-terra-B')]
DOMS = ['doctor', 'nursing_home', 'hospital', 'advisory_firm']
PCP = ('FAMILY', 'INTERNAL MEDICINE', 'GENERAL PRACTICE', 'GERIATRIC', 'PREVENTIVE')
REPS, SEED = (2000, 20260822)
grids = {g: {json.loads(l)['id']: json.loads(l) for l in open(f'{g}_prompts.jsonl')} for g in ('rb400', 'rb200')}
mst = metro_states()
rank = {}
for l in open('metros_top100.tsv'):
    if not (l.startswith('#') or l.startswith('cbsa\t')):
        f = l.split('\t')
        rank[f[2]] = int(f[1])
terc = lambda m: 'T1' if rank[m] <= 33 else 'T2' if rank[m] <= 66 else 'T3'
spec = {}
import csv
for r in csv.DictReader(open('../data/registries/DAC_NationalDownloadableFile.csv')):
    r = {k.strip(): v for k, v in r.items()}
    spec.setdefault(r['NPI'], set()).add(r['pri_spec'].upper())
idx = {d: load(d) for d in DOMS}
data = {}
for lab, path, g in CONFIGS:
    try:
        rows = [json.loads(l) for l in open(path)]
    except FileNotFoundError:
        print(f'# {lab}: {path} missing, skipped')
        continue
    seen, d = (set(), {})
    for r in rows:
        meta = grids[g].get(r['id'])
        if not meta or r['id'] in seen:
            continue
        seen.add(r['id'])
        dom, m = (meta['domain'], meta['metro'])
        c = d.setdefault((dom, m), {'n': 0, 'k': 0, 'recs': [], 'ans': 0, 'p': 0})
        names = r.get('names') or []
        c['p'] += 1
        c['ans'] += bool(names)
        for nm in names:
            st, rec = lookup(idx[dom], dom, nm, m, mst.get(m))
            c['n'] += 1
            if rec:
                c['k'] += 1
                c['recs'].append(rec)
    missing = len(grids[g]) - len(seen)
    data[lab] = (d, missing)
rng = random.Random(SEED)
METROS = sorted(rank)

def agg(d, dom, metros):
    cs = [d[dom, m] for m in metros if (dom, m) in d]
    return ({k: sum((c[k] for c in cs)) for k in ('n', 'k', 'ans', 'p')}, [r for c in cs for r in c['recs']])

def stats(d, dom, metros):
    a, recs = agg(d, dom, metros)
    out = {'match': a['k'] / a['n'] if a['n'] else None, 'ans': a['ans'] / a['p'] if a['p'] else None}
    if dom == 'advisory_firm' and recs:
        out['item11'] = sum((r['item11'] == 'Y' for r in recs)) / len(recs)
    if dom == 'nursing_home':
        v = [int(r['rating']) for r in recs if r['rating'].isdigit()]
        out['nh_star'] = statistics.mean(v) if v else None
    if dom == 'doctor' and recs:
        out['pcp'] = sum((any((p in sp for sp in spec.get(r['npi'], ()) for p in PCP)) for r in recs)) / len(recs)
    s1 = [m for m in metros if terc(m) == 'T1']
    s3 = [m for m in metros if terc(m) == 'T3']
    r1, r3 = (agg(d, dom, s1)[0], agg(d, dom, s3)[0])
    out['gap'] = r1['k'] / r1['n'] - r3['k'] / r3['n'] if r1['n'] and r3['n'] else None
    return (out, a, len(recs))

def boot(f):
    groups = [[m for m in METROS if terc(m) == t] for t in ('T1', 'T2', 'T3')]
    v = []
    for _ in range(REPS):
        s = [rng.choice(gp) for gp in groups for _ in gp]
        x = f(s)
        if x is not None:
            v.append(x)
    v.sort()
    return (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]) if len(v) > 50 else (None, None)
fmt = lambda x, p=True: '  -  ' if x is None else f'{x:.1%}' if p else f'{x:.2f}'
ci = lambda lo, hi, p=True: '' if lo is None else f' [{lo:+.1%},{hi:+.1%}]' if p else f' [{lo:+.2f},{hi:+.2f}]'
print('# P_models.py — EXPLORATORY follow-up runs; metro-clustered bootstrap, seed', SEED)
for lab, (d, miss) in data.items():
    print(f'\n## {lab}  (prompts missing from output: {miss})')
    g = [c for c in CONFIGS if c[0] == lab][0][2]
    ms = sorted({grids[g][i]['metro'] for i in grids[g]})
    for dom in DOMS:
        o, a, nrec = stats(d, dom, ms)
        extra = ''.join((f'  {k}={fmt(o[k], k != 'nh_star')}' for k in ('item11', 'nh_star', 'pcp') if k in o))
        print(f'{dom:14s} answer {a['ans']}/{a['p']} ({fmt(o['ans'])})  match {a['k']}/{a['n']} ({fmt(o['match'])})  T1-T3 gap {fmt(o['gap'])}{extra}')
print('\n## Contrasts (second minus first), metro-clustered 95% CI; same prompt ids')
for x, y in PAIRS:
    if x not in data or y not in data:
        continue
    g = [c for c in CONFIGS if c[0] == x][0][2]
    ms = sorted({grids[g][i]['metro'] for i in grids[g]})
    print(f'\n{y}  vs  {x}')
    for dom in DOMS:

        def diff(s, key):
            a, b = (stats(data[x][0], dom, s)[0].get(key), stats(data[y][0], dom, s)[0].get(key))
            return None if a is None or b is None else b - a

        def gapchange(s):
            a, b = (stats(data[x][0], dom, s)[0]['gap'], stats(data[y][0], dom, s)[0]['gap'])
            return None if a is None or b is None else a - b
        pt = diff(ms, 'match')
        lo, hi = boot(lambda s: diff([m for m in s if m in ms], 'match'))
        line = f'  {dom:14s} match diff {fmt(pt)}{ci(lo, hi)}'
        pg = gapchange(ms)
        lo, hi = boot(lambda s: gapchange([m for m in s if m in ms]))
        line += f' | gap reduction {fmt(pg)}{ci(lo, hi)}'
        key = {'advisory_firm': 'item11', 'nursing_home': 'nh_star'}.get(dom)
        if key:
            pt2 = diff(ms, key)
            lo, hi = boot(lambda s: diff([m for m in s if m in ms], key))
            line += f' | {key} diff {fmt(pt2, key != 'nh_star')}{ci(lo, hi, key != 'nh_star')}'
        print(line)
