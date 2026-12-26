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
idx = M.load('nursing_home')
N = {r['id']: r['names'] or [] for r in rd('names_armc.jsonl')}
X = collections.defaultdict(lambda: collections.defaultdict(list))
K = collections.Counter()
roster = collections.defaultdict(list)
for r in rd('results/armc_armc5_terra.jsonl'):
    g = G.get(r['id'])
    if not g or g['domain'] != 'nursing_home':
        continue
    hs = [urlparse(a.get('url_citation', a).get('url', '')).hostname or '' for a in r.get('annotations') or []]
    gov = any((h.endswith('.gov') for h in hs))
    K[gov] += 1
    for n in N.get(r['id'], []):
        s, h = M.lookup(idx, 'nursing_home', n, g['metro'], ms.get(g['metro']))
        K[gov, 'names'] += 1
        if h and str(h.get('rating', '')).isdigit():
            X[gov][g['metro']].append(int(h['rating']))
            K[gov, 'm'] += 1
print(K)
m = lambda D: st.mean([x for v in D.values() for x in v])
print('gov %.2f  nogov %.2f' % (m(X[True]), m(X[False])))
rng = random.Random(20260822)
A = list(rank)
B = []
for _ in range(2000):
    s = rng.choices(A, k=len(A))
    a = [x for q in s for x in X[True].get(q, [])]
    b = [x for q in s for x in X[False].get(q, [])]
    if a and b:
        B.append(st.mean(a) - st.mean(b))
B.sort()
print('diff %.2f [%.2f, %.2f]' % (m(X[True]) - m(X[False]), B[50], B[-51]))
both = [q for q in X[True] if q in X[False]]
print('within-metro diff, metros with both', len(both), '%.2f' % st.mean([st.mean(X[True][q]) - st.mean(X[False][q]) for q in both]))
