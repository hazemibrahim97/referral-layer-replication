import json, random, sys
sys.path.insert(0, '.')
from merge import load, lookup, metro_states
DOMS = ['doctor', 'nursing_home', 'hospital', 'advisory_firm']
REPS, SEED = (2000, 20260822)
out = open('followup/F7_out.txt', 'w')

def P(*a):
    s = ' '.join(map(str, a))
    print(s)
    out.write(s + '\n')
P('F7 EXPLORATORY: B vs C answer-rate / replacement decomposition; metro bootstrap', REPS, 'reps seed', SEED)
meta = {}
for l in open('armc5_prompts.jsonl'):
    if not l.startswith('#'):
        r = json.loads(l)
        meta[r['id']] = r
mst = metro_states()
res = {}
for dom in DOMS:
    idx = load(dom)
    res[dom] = {i: {} for i, g in meta.items() if g['domain'] == dom}
    for arm, path in (('B', 'names_armb.jsonl'), ('C', 'names_armc.jsonl')):
        for l in open(path):
            r = json.loads(l)
            g = meta.get(r['id'])
            if not g or g['domain'] != dom:
                continue
            names = r.get('names') or []
            k = sum((lookup(idx, dom, nm, g['metro'], mst.get(g['metro'], set()))[0] in ('match', 'match_subset') for nm in names))
            res[dom][r['id']][arm] = (len(names), k)
    for i in res[dom]:
        for a in 'BC':
            res[dom][i].setdefault(a, (0, 0))

def agg(rows, arm):
    n = sum((r[arm][0] for r in rows))
    k = sum((r[arm][1] for r in rows))
    return (len(rows), n, k)

def rate(k, n):
    return k / n if n else float('nan')

def stats(rows, arm):
    ans = [r for r in rows if r[arm][0] > 0]
    N = len(rows)
    n = sum((r[arm][0] for r in rows))
    k = sum((r[arm][1] for r in rows))
    return (N, len(ans), n, k)

def shap(b, c):
    from itertools import permutations
    d = [0, 0, 0]
    for p in permutations(range(3)):
        cur = list(b)
        for j in p:
            before = cur[0] * cur[1] * cur[2]
            cur[j] = c[j]
            d[j] += (cur[0] * cur[1] * cur[2] - before) / 6
    return d
for dom in DOMS:
    rows = list(res[dom].values())
    P(f'\n=== {dom}  (prompts={len(rows)})')
    f = {}
    for arm in 'BC':
        N, A, n, k = stats(rows, arm)
        f[arm] = (A / N, n / A, k / n)
        P(f' arm {arm}: answer rate {A}/{N}={A / N:.3f}; names/answering prompt {n}/{A}={n / A:.2f}; per-name match {k}/{n}={k / n:.3f}; matched/prompt {k}/{N}={k / N:.3f}')
    both = [r for r in rows if r['B'][0] > 0 and r['C'][0] > 0]
    onlyC = [r for r in rows if r['B'][0] == 0 and r['C'][0] > 0]
    onlyB = [r for r in rows if r['B'][0] > 0 and r['C'][0] == 0]
    neither = len(rows) - len(both) - len(onlyC) - len(onlyB)
    P(f' paired: both={len(both)} onlyC={len(onlyC)} onlyB={len(onlyB)} neither={neither}')
    for lab, sub, arms in (('both', both, 'BC'), ('onlyC', onlyC, 'C'), ('onlyB', onlyB, 'B')):
        for a in arms:
            _, n, k = agg(sub, a)
            P(f'   {lab} arm {a}: per-name match {k}/{n}={rate(k, n):.3f}, names/prompt {(n / len(sub) if sub else float('nan')):.2f}')
    tb, tc = (f['B'][0] * f['B'][1] * f['B'][2], f['C'][0] * f['C'][1] * f['C'][2])
    d = shap(f['B'], f['C'])
    P(f' decomposition of matched names/prompt: B={tb:.4f} C={tc:.4f} delta={tc - tb:.4f}')
    P(f'   answer-rate term {d[0]:+.4f} ({d[0] / (tc - tb):.1%}); list-length term {d[1]:+.4f} ({d[1] / (tc - tb):.1%}); match-rate term {d[2]:+.4f} ({d[2] / (tc - tb):.1%}); sum {sum(d):.4f}')
    bym = {}
    for i, r in res[dom].items():
        if r['B'][0] > 0 and r['C'][0] > 0:
            x = bym.setdefault(meta[i]['metro'], [0, 0, 0, 0])
            x[0] += r['B'][1]
            x[1] += r['B'][0]
            x[2] += r['C'][1]
            x[3] += r['C'][0]
    ms = sorted(bym)
    rng = random.Random(SEED)

    def diff(s):
        t = [sum((bym[m][j] for m in s)) for j in range(4)]
        return t[2] / t[3] - t[0] / t[1] if t[1] and t[3] else None
    pt = diff(ms)
    v = sorted((x for x in (diff([rng.choice(ms) for _ in ms]) for _ in range(REPS)) if x is not None))
    P(f' both-answered C-B per-name match diff {pt:+.3f}  95% metro-cluster CI [{v[int(0.025 * len(v))]:+.3f}, {v[int(0.975 * len(v)) - 1]:+.3f}] ({len(ms)} metros)')
    NB, NC = (agg(rows, 'B'), agg(rows, 'C'))
    P(f' all-prompt per-name diff {rate(NC[2], NC[1]) - rate(NB[2], NB[1]):+.3f}')
