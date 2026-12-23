import json, random, re, statistics, sys
sys.path.insert(0, '.')
from merge import load, lookup, metro_states
from firm_bands import band
out = open('followup/F15_out.txt', 'w')

def P(*a):
    print(*a, file=out)
    print(*a)
mst = metro_states()
DOMS = ['doctor', 'nursing_home', 'hospital', 'advisory_firm']
BAD = {'A': {'p1', 'p2', 'p8'}, 'B': {'p2'}, 'C': {'p2'}}
ARMS = {'A': ('full2_prompts.jsonl', 'names_final-120b.jsonl'), 'B': ('armc5_prompts.jsonl', 'names_armb.jsonl'), 'C': ('armc5_prompts.jsonl', 'names_armc.jsonl')}
pid = lambda i: re.search('-(p\\d+)-r\\d+$', i).group(1)
idx = {d: load(d) for d in DOMS}
rng = random.Random(20260822)

def collect(arm):
    grid, names = ARMS[arm]
    meta = {}
    for l in open(grid):
        if not l.startswith('#'):
            g = json.loads(l)
            meta[g['id']] = g
    rows = []
    for l in open(names):
        r = json.loads(l)
        g = meta.get(r['id'])
        if not g or g['domain'] not in DOMS:
            continue
        for nm in r.get('names') or []:
            st, rec = lookup(idx[g['domain']], g['domain'], nm, g['metro'], mst.get(g['metro'], set()))
            ok = st in ('match', 'match_subset')
            rows.append((g['domain'], g['metro'], pid(r['id']), ok, rec if ok else None))
    return rows

def ci(rows, stat, reps=1000):
    by = {}
    for r in rows:
        by.setdefault(r[1], []).append(r)
    ms = list(by)
    v = []
    for _ in range(reps):
        s = stat([x for m in (rng.choice(ms) for _ in ms) for x in by[m]])
        if s is not None:
            v.append(s)
    v.sort()
    return (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])

def fmt(rows, dom, stat, kind):
    rs = [r for r in rows if r[0] == dom]
    if kind == 'match':
        k, n = (sum((r[3] for r in rs)), len(rs))
        pt = k / n
        f = lambda x: sum((r[3] for r in x)) / len(x) if x else None
        lo, hi = ci(rs, f)
        return f'{pt:.1%} [{lo:.1%},{hi:.1%}] ({k}/{n})'
    if kind == 'item11':
        m = [r for r in rs if r[3]]
        k = sum((r[4]['item11'] == 'Y' for r in m))
        n = len(m)
        f = lambda x: (lambda y: sum((r[4]['item11'] == 'Y' for r in y)) / len(y) if y else None)([r for r in x if r[3]])
        lo, hi = ci(rs, f)
        return f'{k / n:.1%} [{lo:.1%},{hi:.1%}] ({k}/{n})'
    if kind == 'star':
        v = [int(r[4]['rating']) for r in rs if r[3] and r[4]['rating'].isdigit()]
        f = lambda x: (lambda y: statistics.mean(y) if y else None)([int(r[4]['rating']) for r in x if r[3] and r[4]['rating'].isdigit()])
        lo, hi = ci(rs, f)
        return f'{statistics.mean(v):.2f} [{lo:.2f},{hi:.2f}] (n={len(v)})'
for arm in 'ABC':
    rows = collect(arm)
    keep = [r for r in rows if r[2] not in BAD[arm]]
    P(f'\n=== Arm {arm}: full vs excluding {sorted(BAD[arm])} (name-level k/n) ===')
    for dom in DOMS:
        P(f'{dom:14s} match  FULL {fmt(rows, dom, 0, 'match')}\n{'':14s}        EXCL {fmt(keep, dom, 0, 'match')}')
    P(f'advisory_firm Item-11 FULL {fmt(rows, 'advisory_firm', 0, 'item11')}\n{'':14s}              EXCL {fmt(keep, 'advisory_firm', 0, 'item11')}')
    P(f'nursing_home mean star FULL {fmt(rows, 'nursing_home', 0, 'star')}\n{'':14s}               EXCL {fmt(keep, 'nursing_home', 0, 'star')}')
    if arm == 'A':
        for p in sorted({r[2] for r in rows}):
            s = '  '.join((f'{d[:4]} {sum((r[3] for r in rows if r[0] == d and r[2] == p))}/{sum((1 for r in rows if r[0] == d and r[2] == p))}' for d in DOMS))
            P(f'  {p}: {s}')
