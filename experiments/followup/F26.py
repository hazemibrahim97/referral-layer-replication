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
med = {}
for m in m2:
    v = [int(r['Overall Rating']) for k, rs in [(M.norm_city(m), city[M.norm_city(m)])] for W, r in rs if r['State'] in ms[m] and r['Overall Rating'].strip().isdigit()]
    med[m] = st.median(v) if v else None
Q = {}
for a, f in (('B', 'names_armb.jsonl'), ('C', 'names_armc.jsonl')):
    A = collections.defaultdict(lambda: [0, 0, 0, 0])
    for l in open(f):
        r = json.loads(l)
        g = G[r['id']]
        if g['domain'] != 'nursing_home':
            continue
        mt = g['metro']
        for n in r['names'] or []:
            s, h = M.lookup(idx, 'nursing_home', n, mt, ms.get(mt))
            rt = h['rating'] if s == 'match' else None
            ex = s == 'match'
            if not ex:
                k = M.norm(n)
                q = wide.get((k, m2[mt]), {})
                if len(q) == 1:
                    rt = list(q.values())[0][ov]
                else:
                    T = set(k.split())
                    q = [r2 for W, r2 in city[M.norm_city(mt)] if (T <= W or W <= T) and min(len(T), len(W)) >= 2 and (r2['State'] in ms[mt])]
                    if len(q) == 1:
                        rt = q[0][ov]
            A[mt][0] += 1
            if rt and str(rt).strip().isdigit() and (med[mt] is not None):
                A[mt][3] += 1
                A[mt][1] += int(rt) >= med[mt]
                A[mt][2] += ex and int(rt) >= med[mt]
    Q[a] = A

def sh(a, s, j, d=0):
    n = sum((Q[a][m][d] for m in s if m in Q[a]))
    return 100 * sum((Q[a][m][j] for m in s if m in Q[a])) / n
M0 = list(m2)
for nm, j, d in (('exact, all names', 2, 0), ('looser, all names', 1, 0), ('looser, among matched: share >= median', 1, 3)):
    rng = random.Random(20260822)
    B = sorted((sh('C', s, j, d) - sh('B', s, j, d) for s in (rng.choices(M0, k=100) for _ in range(2000))))
    print(nm, 'B %.1f C %.1f diff %.1f [%.1f, %.1f]' % (sh('B', M0, j, d), sh('C', M0, j, d), sh('C', M0, j, d) - sh('B', M0, j, d), B[50], B[-51]))
