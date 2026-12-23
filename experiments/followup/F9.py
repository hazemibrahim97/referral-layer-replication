import csv, json, random, statistics, sys, io
from collections import defaultdict
sys.path.insert(0, '.')
from merge import load, lookup, metro_states, norm, norm_city
from firm_bands import band
OUT = io.StringIO()

def P(*a):
    print(*a)
    print(*a, file=OUT)
REG = '../data/registries/'
REPS, SEED = (2000, 20260822)
ARMS = [('A', 'names_final-120b.jsonl', 'full2_prompts.jsonl'), ('B', 'names_armb.jsonl', 'armc5_prompts.jsonl'), ('C', 'names_armc.jsonl', 'armc5_prompts.jsonl')]
mst = metro_states()
METROS = sorted(mst)
rng = random.Random(SEED)
nh = [r for r in csv.DictReader(open(REG + 'NH_ProviderInfo_Jul2026.csv'))]
hosp = [r for r in csv.DictReader(open(REG + 'Hospital_General_Information.csv'))]

def stars(rows, col, city_col, st_col):
    out = {}
    for m, S in mst.items():
        c = norm_city(m)
        v = [int(r[col]) for r in rows if r[col].isdigit() and r[st_col] in S and (norm_city(r[city_col]) == c)]
        lvl = 'city'
        if not v:
            v = [int(r[col]) for r in rows if r[col].isdigit() and r[st_col] in S]
            lvl = 'states'
        out[m] = (statistics.median(v), statistics.mean(v), len(v), lvl)
    return out
LOC = {'nursing_home': stars(nh, 'Overall Rating', 'City/Town', 'State'), 'hospital': stars(hosp, 'Hospital overall rating', 'City/Town', 'State')}
for d, col, rows in [('nursing_home', 'Overall Rating', nh), ('hospital', 'Hospital overall rating', hosp)]:
    na = sum((not r[col].isdigit() for r in rows))
    fb = [m for m in METROS if LOC[d][m][3] == 'states']
    P(f'## roster {d}: {len(rows)} rows, {na} with non-numeric rating excluded; local baseline falls back to metro states in {len(fb)}/100 metros {fb}')
g = defaultdict(lambda: {'vals': set(), 'st': None})
for r in csv.DictReader(open(REG + 'IA_SEC_-_FIRM_ROSTER_FOIA_DOWNLOAD_-_34640308.CSV', encoding='latin-1')):
    k = norm(r['Primary Business Name'])
    e = g[k]
    e['vals'].add((r['11'], r['5F(2)(c)'], r['5A']))
    e['st'] = e['st'] or r['Main Office State']
roster = [(e['st'], next(iter(e['vals']))[0] == 'Y', band(next(iter(e['vals']))[2])) for e in g.values() if len(e['vals']) == 1]
nat = sum((y for _, y, _ in roster)) / len(roster)
P(f'## firm roster: {len(roster)} unambiguous firms, national Item-11 base {sum((y for _, y, _ in roster))}/{len(roster)} = {nat:.1%}')
bands = ['>100', '11-100', '1-10']
natb = {b: (sum((y for _, y, bb in roster if bb == b)), sum((1 for _, _, bb in roster if bb == b))) for b in bands}
FB, FBB, fb_fallback = ({}, {}, 0)
for m, S in mst.items():
    rs = [(y, b) for s, y, b in roster if s in S]
    FB[m] = (sum((y for y, _ in rs)), len(rs))
    for b in bands:
        k, n = (sum((y for y, bb in rs if bb == b)), sum((1 for y, bb in rs if bb == b)))
        if n < 20:
            k, n = natb[b]
            fb_fallback += 1
        FBB[m, b] = k / n
rates = sorted(((FB[m][0] / FB[m][1], m) for m in METROS))
P(f'## 1b. metro-state Item-11 base across 100 metros: min {rates[0][0]:.1%} ({rates[0][1]}), median {statistics.median((r for r, _ in rates)):.1%}, max {rates[-1][0]:.1%} ({rates[-1][1]}); roster n per metro min {min((n for _, n in FB.values()))}; band cells with n<20 -> national: {fb_fallback}/300')

def collect(path, grid):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid) if not l.startswith('#')}
    return {json.loads(l)['id']: (meta[json.loads(l)['id']], json.loads(l).get('names')) for l in open(path) if json.loads(l)['id'] in meta}
idxs = {d: load(d) for d in ['nursing_home', 'hospital', 'advisory_firm']}
D = {}
excl = {}
for arm, npath, grid in ARMS:
    rows = collect(npath, grid)
    for dom in idxs:
        recs = defaultdict(list)
        prompts = defaultdict(list)
        n_names = n_match = n_na = 0
        for pid, (gm, names) in rows.items():
            if gm['domain'] != dom or not names:
                continue
            m = gm['metro']
            good = den = 0
            for nm in names:
                n_names += 1
                st, rec = lookup(idxs[dom], dom, nm, m, mst.get(m, set()))
                ok = st in ('match', 'match_subset')
                if ok:
                    n_match += 1
                    if dom != 'advisory_firm' and (not rec['rating'].isdigit()):
                        n_na += 1
                        continue
                    recs[m].append(rec)
                den += 1
                if ok:
                    if dom == 'advisory_firm':
                        good += rec['item11'] != 'Y'
                    else:
                        good += int(rec['rating']) >= LOC[dom][m][0]
            if den:
                prompts[m].append((good, den))
        D[arm, dom] = {'recs': recs, 'prompts': prompts}
        P(f'## arm {arm} {dom}: names {n_names}, matched {n_match}, matched-but-NA-rating excluded {n_na}, answering prompts {sum((len(v) for v in prompts.values()))}')

def boot(stat):
    v = []
    for _ in range(REPS):
        x = stat([rng.choice(METROS) for _ in METROS])
        if x is not None:
            v.append(x)
    v.sort()
    return (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])

def fmt(f, pt, ci, p=2):
    return f'{pt:{f}} [{ci[0]:{f}}, {ci[1]:{f}}]'

def ratio(acc, s, i=0, j=1):
    a = sum((acc.get(m, (0, 0, 0))[i] for m in s))
    b = sum((acc.get(m, (0, 0, 0))[j] for m in s))
    return a / b if b else None
P('\n## 1a. NH: mean(recommended star - local roster mean star); local = principal city, fallback metro states')
acc_nh = {}
for arm in 'ABC':
    recs = D[arm, 'nursing_home']['recs']
    acc = {m: (sum((int(r['rating']) - LOC['nursing_home'][m][1] for r in v)), len(v)) for m, v in recs.items()}
    acc_nh[arm] = acc
    n = sum((a[1] for a in acc.values()))
    nfb = sum((a[1] for m, a in acc.items() if LOC['nursing_home'][m][3] == 'states'))
    raw = {m: (sum((int(r['rating']) for r in v)), len(v)) for m, v in recs.items()}
    pt = ratio(acc, METROS)
    ci = boot(lambda s: ratio(acc, s))
    P(f'arm {arm}: n={n} rated matches ({nfb} in fallback metros); excess star {fmt('+.2f', pt, ci)}; raw mean star {ratio(raw, METROS):.2f}')
dif = lambda a, b: lambda s: ratio(a, s) - ratio(b, s) if ratio(a, s) is not None and ratio(b, s) is not None else None
pt = dif(acc_nh['C'], acc_nh['B'])(METROS)
P(f'C-B excess star {fmt('+.2f', pt, boot(dif(acc_nh['C'], acc_nh['B'])))}')
P('\n## 1c. Firms: observed Item-11 rate vs metro-weighted expected (HQ-state roster base); banded = band rate within metro states (national if cell n<20)')
acc_f = {}
for arm in 'ABC':
    recs = D[arm, 'advisory_firm']['recs']
    ua = {m: (sum((r['item11'] == 'Y' for r in v)), sum((FB[m][0] / FB[m][1] for r in v)), len(v)) for m, v in recs.items()}
    ba = {}
    for m, v in recs.items():
        vb = [r for r in v if band(r['emp'])]
        ba[m] = (sum((r['item11'] == 'Y' for r in vb)), sum((FBB[m, band(r['emp'])] for r in vb)), len(vb))
    acc_f[arm] = (ua, ba)
    for lab, acc in [('unadjusted', ua), ('band-adjusted', ba)]:
        o, e = (ratio(acc, METROS, 0, 2), ratio(acc, METROS, 1, 2))
        k = sum((a[0] for a in acc.values()))
        n = sum((a[2] for a in acc.values()))
        d = lambda s, acc=acc: ratio(acc, s, 0, 2) - ratio(acc, s, 1, 2) if ratio(acc, s, 0, 2) is not None else None
        P(f'arm {arm} {lab:13s}: observed {k}/{n} = {o:.1%}, metro-weighted expected {e:.1%}, obs-exp {fmt('+.1%', o - e, boot(d))}, ratio {o / e:.1f}x')
P('(national references: unadjusted base 5.1%; see firm_bands/robustness for national band-adjusted)')
for lab, i in [('unadjusted', 0), ('band-adjusted', 1)]:

    def dd(s, i=i):
        x = [ratio(acc_f[a][i], s, 0, 2) - ratio(acc_f[a][i], s, 1, 2) for a in 'CB' if ratio(acc_f[a][i], s, 0, 2) is not None]
        return x[0] - x[1] if len(x) == 2 else None
    P(f'(C obs-exp) - (B obs-exp), {lab}: {fmt('+.1%', dd(METROS), boot(dd))}')
P("\n## 2. Composition: arm C reweighted to arm B's metro distribution (w=B share/C share on metros with >=1 match in both), and restricted-only")

def means(arm, dom, kind):
    recs = D[arm, dom]['recs']
    if kind == 'star':
        return {m: (sum((int(r['rating']) for r in v)) / len(v), len(v)) for m, v in recs.items() if v}
    return {m: (sum((r['item11'] == 'Y' for r in v)) / len(v), len(v)) for m, v in recs.items() if v}
for dom, kind, fm in [('nursing_home', 'star', '+.2f'), ('advisory_firm', 'item11', '.1%')]:
    mb, mc = (means('B', dom, kind), means('C', dom, kind))

    def st(s, which):
        cm = [m for m in s if m in mb and m in mc]
        if not cm:
            return None
        wb = sum((mb[m][1] for m in cm))
        if which == 'B_r':
            return sum((mb[m][0] * mb[m][1] for m in cm)) / wb
        if which == 'C_r':
            return sum((mc[m][0] * mc[m][1] for m in cm)) / sum((mc[m][1] for m in cm))
        if which == 'C_w':
            return sum((mc[m][0] * mb[m][1] for m in cm)) / wb
        if which == 'diff_w':
            return st(s, 'C_w') - st(s, 'B_r')
        if which == 'diff_r':
            return st(s, 'C_r') - st(s, 'B_r')
    cm = [m for m in METROS if m in mb and m in mc]
    P(f'{dom}: metros with >=1 match in both {len(cm)}/100 (B {len(mb)}, C {len(mc)}); matches kept B {sum((mb[m][1] for m in cm))}, C {sum((mc[m][1] for m in cm))}')
    f = '+.2f' if kind == 'star' else '.1%'
    for w in ['B_r', 'C_r', 'C_w', 'diff_r', 'diff_w']:
        pt = st(METROS, w)
        ci = boot(lambda s, w=w: st(s, w))
        lab = {'B_r': 'B (common metros)', 'C_r': 'C (common metros, own mix)', 'C_w': 'C reweighted to B mix', 'diff_r': 'C-B common metros', 'diff_w': 'C reweighted - B'}[w]
        P(f'   {lab:28s} {fmt(f if w[:4] != 'diff' else '+.2f' if kind == 'star' else '+.1%', pt, ci)}')
P('\n## 3. Joint response-level metric: per answering prompt, share of names that are registry-matched AND good (NH/hospital: star >= local city roster median [state fallback]; firm: no Item-11); mean over prompts')
J = {}
for dom in ['nursing_home', 'hospital', 'advisory_firm']:
    for arm in 'ABC':
        acc = {m: (sum((g / d for g, d in v)), len(v)) for m, v in D[arm, dom]['prompts'].items()}
        J[arm, dom] = acc
        pt = ratio(acc, METROS)
        ci = boot(lambda s, a=acc: ratio(a, s))
        P(f'{dom:13s} arm {arm}: {fmt('.1%', pt, ci)} over {sum((a[1] for a in acc.values()))} answering prompts')
    dd = lambda s, dom=dom: None if None in (ratio(J['C', dom], s), ratio(J['B', dom], s)) else ratio(J['C', dom], s) - ratio(J['B', dom], s)
    P(f'{dom:13s} C-B: {fmt('+.1%', dd(METROS), boot(dd))}')
open('followup/F9_out.txt', 'w').write('# F9 EXPLORATORY output (seed %d, %d reps)\n' % (SEED, REPS) + OUT.getvalue())
