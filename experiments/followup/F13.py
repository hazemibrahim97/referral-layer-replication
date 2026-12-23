import io, contextlib, math, random, statistics as st, sys, collections
sys.path.insert(0, '.')
with contextlib.redirect_stdout(io.StringIO()):
    import gmaps_analysis as g
out = open('followup/F13_out.txt', 'w')

def P(*a):
    s = ' '.join((str(x) for x in a))
    print(s)
    out.write(s + '\n')
P('F13 EXPLORATORY: restaurant visibility vs quality, within-city and matched')
arms = {'A': g.rows_a, 'B': g.named_rows(['names_armb.jsonl', 'names_armrb.jsonl'])[0], 'C': g.named_rows(['names_armc.jsonl', 'names_armrc.jsonl'])[0]}
L = math.log10
cens = collections.defaultdict(list)
for x in g.census:
    cens[x['c']].append((x['r'], L(x['v'])))
cities = sorted(cens)
rows = {a: collections.defaultdict(list) for a in arms}
for a, rs in arms.items():
    for x in rs:
        rows[a][x['c']].append((x['r'], L(x['v'])))
MINM = 5

def pct(v, ref):
    return (sum((u < v for u in ref)) + 0.5 * sum((u == v for u in ref))) / len(ref)

def med(l):
    return st.median(l) if l else float('nan')

def compute(C, R):
    zr, zv, pr, pv, mv, mr = ([], [], [], [], [], [])
    for c, rs in R.items():
        cs = C.get(c, [])
        if len(cs) < 3:
            continue
        mr_, sr = (st.mean((u[0] for u in cs)), st.pstdev([u[0] for u in cs]) or 1)
        mv_, sv = (st.mean((u[1] for u in cs)), st.pstdev([u[1] for u in cs]) or 1)
        for r, lv in rs:
            zr.append((r - mr_) / sr)
            zv.append((lv - mv_) / sv)
            pr.append(pct(r, [u[0] for u in cs]))
            pv.append(pct(lv, [u[1] for u in cs]))
            m = [u[1] for u in cs if abs(u[0] - r) <= 0.1 + 1e-09]
            if len(m) >= MINM:
                mv.append(pct(lv, m))
            m = [u[0] for u in cs if abs(u[1] - lv) <= 0.25 + 1e-09]
            if len(m) >= MINM:
                mr.append(pct(r, m))
    sr_, sv_ = (st.mean(zr), st.mean(zv))
    f = lambda l: (med(l), sum((u > 0.5 for u in l)) / len(l) if l else float('nan'), len(l), sum((u > 0.5 for u in l)))
    return dict(smd_r=sr_, smd_v=sv_, ratio=sv_ / sr_ if sr_ else float('nan'), pct_v=f(pv), pct_r=f(pr), match_v=f(mv), match_r=f(mr), n=len(zr))
cr = [x['r'] for x in g.census]
cv = [L(x['v']) for x in g.census]
P('## 0. Pooled reproduction (all 13 cities, global census mean/SD, sample SD as in robustness.py)')
P(f'census n={len(cr)} rating {st.mean(cr):.3f} sd {st.stdev(cr):.3f}; log10 rev {st.mean(cv):.3f} sd {st.stdev(cv):.3f}')
for a, rs in arms.items():
    sr = (st.mean((x['r'] for x in rs)) - st.mean(cr)) / st.stdev(cr)
    sv = (st.mean((L(x['v']) for x in rs)) - st.mean(cv)) / st.stdev(cv)
    P(f'arm {a}: n={len(rs)} rating SMD {sr:+.2f}  log10-review SMD {sv:+.2f}  ratio {sv / sr:.1f}x')
P('paper: A +1.21/+0.22, B +1.12/+0.32, C +0.93/+0.35 (vis/rating)')
P('\nCensus rows per city:', {c: len(cens[c]) for c in cities}, '| Buffalo: none')
rng = random.Random(20260822)
pt = {a: compute(cens, rows[a]) for a in arms}
reps = {a: [] for a in arms}
for _ in range(2000):
    cs = [rng.choice(cities) for _ in cities]
    C = {}
    Rb = {a: {} for a in arms}
    for i, c in enumerate(cs):
        k = f'{c}#{i}'
        C[k] = [rng.choice(cens[c]) for _ in cens[c]]
        for a in arms:
            Rb[a][k] = [rng.choice(rows[a][c]) for _ in rows[a][c]] if rows[a].get(c) else []
    for a in arms:
        reps[a].append(compute(C, Rb[a]))

def ci(a, f):
    v = sorted((f(r) for r in reps[a] if not math.isnan(f(r))))
    return (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])
P('\n## 1. Within-city z (city census mean/SD; 12 cities with census). SMD = mean z of recommended rows')
for a in arms:
    p = pt[a]
    P(f'arm {a} (n={p['n']}): rating SMD {p['smd_r']:+.2f} {tuple((round(x, 2) for x in ci(a, lambda r: r['smd_r'])))}  visibility SMD {p['smd_v']:+.2f} {tuple((round(x, 2) for x in ci(a, lambda r: r['smd_v'])))}  ratio {p['ratio']:.1f}x {tuple((round(x, 1) for x in ci(a, lambda r: r['ratio'])))}')
P("\n## 2. Percentile in own city's census (mid-rank), median [95% CI]; share above 50th k/n")
for key, lab in [('pct_v', 'reviews'), ('pct_r', 'rating')]:
    for a in arms:
        p = pt[a][key]
        m = ci(a, lambda r: r[key][0])
        s = ci(a, lambda r: r[key][1])
        P(f'{lab:8s} arm {a}: median pct {p[0] * 100:.0f} [{m[0] * 100:.0f},{m[1] * 100:.0f}]  above-50th {p[3]}/{p[2]}={p[1] * 100:.0f}% [{s[0] * 100:.0f},{s[1] * 100:.0f}]')
P(f'\n## 3. Matched comparisons (min matched-set size {MINM}; same-city census)')
for key, lab in [('match_v', 'review pct among same-city census within +-0.1 star'), ('match_r', 'rating pct among same-city census within +-0.25 log10 reviews')]:
    P(lab)
    for a in arms:
        p = pt[a][key]
        m = ci(a, lambda r: r[key][0])
        s = ci(a, lambda r: r[key][1])
        P(f'  arm {a}: median pct {p[0] * 100:.0f} [{m[0] * 100:.0f},{m[1] * 100:.0f}]  above-50th {p[3]}/{p[2]}={p[1] * 100:.0f}% [{s[0] * 100:.0f},{s[1] * 100:.0f}]  (usable {p[2]}/{pt[a]['n']})')
P('\nCaveats: census n=9-24/city so city SD is noisy; Buffalo (named in A/B/C) has no census and is dropped from sections 1-3;')
P('percentile 100 = recommended place exceeds every matched census place (ceiling); reverse match has few usable rows because recommended places sit above most census visibility.')
P('A rating-SMD CI includes 0, so arm A ratio CI is unbounded/unstable.')
