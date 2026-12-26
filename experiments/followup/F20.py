import json, re, csv, random, statistics as st, collections, sys
import openpyxl
sys.path.insert(0, '.')
import merge as M
REG = '../data/registries/'
ms = M.metro_states()
rows = list(csv.DictReader(open(REG + 'NH_ProviderInfo_Jul2026.csv', encoding='utf-8-sig', errors='replace')))
c = [k for k in rows[0] if 'CCN' in k or 'Certification' in k][0]
z = [k for k in rows[0] if 'ZIP' in k.upper()][0]
nm = 'Provider Name'
ov = 'Overall Rating'
wb = openpyxl.load_workbook(REG + 'list1_2023.xlsx', read_only=True).active
c2 = {}
for r in wb.iter_rows(values_only=True):
    if r[0] and str(r[0]).isdigit():
        c2[str(r[9]) + str(r[10])] = str(r[0])
z2 = collections.defaultdict(set)
for l in open(REG + 'zcta_county.txt', encoding='utf-8-sig'):
    f = l.rstrip('\n').split('|')
    if f[0] == 'OID_ZCTA5_20' or not f[1]:
        continue
    if c2.get(f[9]):
        z2[f[1]].add(c2[f[9]])
m2 = {}
for l in open('metros_top100.tsv'):
    if not l.startswith(('#', 'cbsa\t')):
        f = l.split('\t')
        m2[f[2]] = f[0]
wide = collections.defaultdict(dict)
city = collections.defaultdict(list)
for r in rows:
    n = M.norm(r[nm])
    for b in z2.get(r[z].strip()[:5].zfill(5), ()):
        wide[n, b][r[c]] = r
    city[M.norm_city(r['City/Town'])].append((set(n.split()), r))
G = {}
for l in open('armc5_prompts.jsonl'):
    if not l.startswith('#'):
        j = json.loads(l)
        G[j['id']] = j
idx = M.load('nursing_home')
D = {}
for a, f in (('B', 'names_armb.jsonl'), ('C', 'names_armc.jsonl')):
    X = collections.defaultdict(lambda: collections.defaultdict(list))
    K = collections.Counter()
    for l in open(f):
        r = json.loads(l)
        g = G[r['id']]
        if g['domain'] != 'nursing_home':
            continue
        for n in r['names'] or []:
            mt = g['metro']
            K['n'] += 1
            s, h = M.lookup(idx, 'nursing_home', n, mt, ms.get(mt))
            t = None
            rt = None
            if s == 'match':
                t = 'exact'
                rt = h['rating']
            else:
                k = M.norm(n)
                q = wide.get((k, m2[mt]), {})
                if len(q) == 1:
                    t = 'wide'
                    rt = list(q.values())[0][ov]
                else:
                    T = set(k.split())
                    q = [r2 for W, r2 in city[M.norm_city(mt)] if (T <= W or W <= T) and min(len(T), len(W)) >= 2 and (r2['State'] in ms[mt])]
                    if len(q) == 1:
                        t = 'loose'
                        rt = q[0][ov]
            if t:
                K[t] += 1
            if t and str(rt).strip().isdigit():
                X[t][mt].append(int(rt))
    al = lambda ks: [x for k in ks for v in X[k].values() for x in v]
    print(a, dict(K), {k: '%.2f (n=%d)' % (st.mean(al([k])), len(al([k]))) for k in X}, 'added only %.2f' % st.mean(al(['wide', 'loose'])), 'all %.2f, share %.1f%%' % (st.mean(al(['exact', 'wide', 'loose'])), 100 * (K['exact'] + K['wide'] + K['loose']) / K['n']))
    D[a] = {mt: [x for k in X for x in X[k].get(mt, [])] for mt in m2}
rng = random.Random(20260822)
B = []
for _ in range(2000):
    s = rng.choices(list(m2), k=100)
    B.append(st.mean([x for q in s for x in D['C'][q]]) - st.mean([x for q in s for x in D['B'][q]]))
B.sort()
f = lambda a: st.mean([x for q in D[a].values() for x in q])
print('broad C-B %.2f [%.2f, %.2f]' % (f('C') - f('B'), B[50], B[-51]))
