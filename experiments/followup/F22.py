import json, re, random, statistics as st, collections, sys
sys.path.insert(0, '.')
from urllib.parse import urlparse
import merge as M
ms = M.metro_states()
rank = {}
for l in open('metros_top100.tsv'):
    if not l.startswith(('#', 'cbsa\t')):
        f = l.split('\t')
        rank[f[2]] = int(f[1])
terc = lambda m: 1 if rank[m] <= 33 else 2 if rank[m] <= 66 else 3
rd = lambda p: [json.loads(l) for l in open(p) if not l.startswith('#')]
G = {r['id']: r for r in rd('armc5_prompts.jsonl')}
F2 = {r['id']: r for r in rd('full2_prompts.jsonl')}
idx = M.load('doctor')
N = [(F2[r['id']]['metro'], n) for r in rd('names_final-120b.jsonl') if F2[r['id']]['domain'] == 'doctor' for n in r['names'] or []]

def toks(n):
    k = M.key_for('doctor', n, 'x')
    return k[0].split(' ') if k else None
rows = [(m, t[0:-1], t[-1]) for m, n in N for t in [toks(n)] if t]

def rate(rs):
    c = collections.Counter()
    for m, l, f in rs:
        c[terc(m), 'n'] += 1
        h = [z for z in idx.get((' '.join(l) + ' ' + f, M.norm_city(m)), []) if z.get('state') in ms[m]]
        c[terc(m), 'k'] += len(h) == 1
    return [100 * c[t, 'k'] / c[t, 'n'] for t in (1, 2, 3)]
print('observed terciles', rate(rows))
rng = random.Random(1)
R = []
for _ in range(20):
    by = collections.defaultdict(list)
    for m, l, f in rows:
        by[m].append((l, f))
    out = []
    for m, v in by.items():
        fs = [f for _, f in v]
        rng.shuffle(fs)
        out += [(m, l, f) for (l, _), f in zip(v, fs)]
    R.append(rate(out))
print('shuffled within metro, mean of 20', [round(st.mean(x), 2) for x in zip(*R)], 'gap range', min((r[0] - r[2] for r in R)), max((r[0] - r[2] for r in R)))
