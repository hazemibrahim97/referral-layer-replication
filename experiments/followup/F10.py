import csv, json, math, random, re, statistics, subprocess, sys, io
sys.path.insert(0, '.')
from merge import load, lookup, norm_city, metro_states, REG
import merge_restaurants as mr
out = io.StringIO()

def P(*a):
    print(*a)
    print(*a, file=out)
ms = metro_states()
metros = sorted(ms)
PC = {'INTERNAL MEDICINE', 'FAMILY PRACTICE', 'GENERAL PRACTICE', 'GERIATRIC MEDICINE'}
cnt = {d: {m: 0 for m in metros} for d in ['doctor_pc', 'doctor_all', 'nursing_home', 'hospital', 'advisory_firm']}
key = {}
for m in metros:
    for s in ms[m]:
        key.setdefault((norm_city(m), s), []).append(m)
pc, al = ({m: set() for m in metros}, {m: set() for m in metros})
for r in csv.DictReader(open(REG + 'DAC_NationalDownloadableFile.csv')):
    for m in key.get((norm_city(r['City/Town']), r['State']), []):
        al[m].add(r['NPI'])
        if r['pri_spec'].strip().upper() in PC:
            pc[m].add(r['NPI'])
for m in metros:
    cnt['doctor_pc'][m], cnt['doctor_all'][m] = (len(pc[m]), len(al[m]))
for dom, f, nm, cy, st in [('hospital', 'Hospital_General_Information.csv', 'Facility Name', 'City/Town', 'State'), ('nursing_home', 'NH_ProviderInfo_Jul2026.csv', 'Provider Name', 'City/Town', 'State'), ('advisory_firm', 'IA_SEC_-_FIRM_ROSTER_FOIA_DOWNLOAD_-_34640308.CSV', 'Primary Business Name', 'Main Office City', 'Main Office State')]:
    seen = {m: set() for m in metros}
    for r in csv.DictReader(open(REG + f, encoding='latin-1')):
        for m in key.get((norm_city(r[cy]), r[st]), []):
            seen[m].add((r[nm], r[cy], r.get('Address') or r.get('Main Office Street Address 1') or ''))
    for m in metros:
        cnt[dom][m] = len(seen[m])
rcity = {}
for c in mr.CFG:
    try:
        rcity[c] = len(mr.load(c))
    except Exception as e:
        rcity[c] = None
P('# F10 — entity scale vs match rate (EXPLORATORY)\n')
P('## Restaurant census sizes (unique normalized names in inspection file; Buffalo has no data)')
for c, n in rcity.items():
    P(f'{c:18s} {n}')
rmed = statistics.median([n for c, n in rcity.items() if n and c != 'Buffalo'])

def kn(names_path, grid_path, dom):
    meta = {}
    for l in open(grid_path):
        if l[0] != '#':
            g = json.loads(l)
            if g['domain'] == dom:
                meta[g['id']] = g['metro']
    idx = load(dom)
    res = {m: [0, 0] for m in metros}
    for l in open(names_path):
        r = json.loads(l)
        m = meta.get(r['id'])
        if m is None:
            continue
        for n in r.get('names') or []:
            s, _ = lookup(idx, dom, n, m, ms.get(m))
            res[m][1] += 1
            res[m][0] += s in ('match', 'match_subset')
    return res
ARMS = {'A': ('names_final-120b.jsonl', 'full2_prompts.jsonl'), 'B': ('names_armb.jsonl', 'armc5_prompts.jsonl'), 'C': ('names_armc.jsonl', 'armc5_prompts.jsonl')}
DOMS = ['doctor', 'nursing_home', 'hospital', 'advisory_firm']
rate = {}
for a, (n, g) in ARMS.items():
    for d in DOMS:
        rate[a, d] = kn(n, g, d)
ecount = {'doctor': cnt['doctor_pc'], 'nursing_home': cnt['nursing_home'], 'hospital': cnt['hospital'], 'advisory_firm': cnt['advisory_firm']}
P('\n## 1. Median local entity count per metro (100 metros) and pooled match rate (k/n)')
P('domain          median(all)  [min,max]   | A match      | B match      | C match')
tot = {}
for d in DOMS + ['doctor_all']:
    c = list(cnt['doctor_pc' if d == 'doctor' else d].values()) if d != 'doctor_all' else list(cnt['doctor_all'].values())
    line = f'{d:15s} {statistics.median(c):8.0f}  [{min(c)},{max(c)}]'
    if d in DOMS:
        for a in 'ABC':
            k = sum((v[0] for v in rate[a, d].values()))
            n = sum((v[1] for v in rate[a, d].values()))
            tot[a, d] = (k, n)
            line += f' | {k}/{n}={k / n:.1%}'
    P(line)
P(f'restaurant (13 cities) median unique names {rmed:.0f}; arm B resolve rate: see section 4')
rng = random.Random(20260822)

def wls(pts):
    W = sum((w for _, _, w in pts))
    mx = sum((x * w for x, _, w in pts)) / W
    my = sum((y * w for _, y, w in pts)) / W
    sxx = sum((w * (x - mx) ** 2 for x, _, w in pts))
    return sum((w * (x - mx) * (y - my) for x, y, w in pts)) / sxx if sxx else None
P('\n## 2/3. Within-domain: WLS slope of match rate (pp) per 10x entities, metro bootstrap 95% CI')
for ed in ['doctor_pc', 'doctor_all', 'nursing_home', 'hospital']:
    d = 'doctor' if ed.startswith('doctor') else ed
    for a in 'ABC':
        pts = [(math.log10(cnt[ed][m]), rate[a, d][m][0] / rate[a, d][m][1], rate[a, d][m][1]) for m in metros if cnt[ed][m] > 0 and rate[a, d][m][1] > 0]
        s = wls(pts)
        bs = []
        for _ in range(2000):
            b = wls([rng.choice(pts) for _ in pts])
            if b is not None:
                bs.append(b)
        bs.sort()
        P(f'{ed:13s} arm {a}: slope {100 * s:+6.1f} pp/decade [{100 * bs[49]:+.1f},{100 * bs[1949]:+.1f}]  metros={len(pts)}')
P('\n## 3b. Binned by entity-count tercile (pooled k/n; metros with >0 entities; T1=fewest)')
for ed in ['doctor_pc', 'nursing_home', 'hospital']:
    d = 'doctor' if ed.startswith('doctor') else ed
    ms_ = sorted([m for m in metros if cnt[ed][m] > 0], key=lambda m: cnt[ed][m])
    t = len(ms_) // 3
    for a in 'BC':
        line = f'{ed:13s} arm {a}:'
        for i, grp in enumerate([ms_[:t], ms_[t:2 * t], ms_[2 * t:]]):
            k = sum((rate[a, d][m][0] for m in grp))
            n = sum((rate[a, d][m][1] for m in grp))
            line += f'  T{i + 1} (entities {cnt[ed][grp[0]]}-{cnt[ed][grp[-1]]}) {k}/{n}={k / n:.1%};'
        P(line)
P('\n## 4. Cross-domain eyeball (arm B, A for reference)')
r = subprocess.run(['python3', 'gmaps_analysis.py'], capture_output=True, text=True).stdout
nb = int(re.search('named-B\\s+n=(\\d+)', r).group(1))
db = int(re.search('named-B.*\\n\\s+\\((\\d+) names', r).group(1))
na = int(re.search('named-A\\s+n=(\\d+)', r).group(1))
da = int(re.search('named-A.*\\n\\s+\\((\\d+) names', r).group(1))
P('domain          median local entities   arm B match/resolve         arm A')
for d, e in [('nursing_home', 'nursing_home'), ('hospital', 'hospital'), ('doctor(PC)', 'doctor_pc'), ('advisory_firm(main office in city, descriptive)', 'advisory_firm')]:
    dd = 'doctor' if d.startswith('doctor') else d.split('(')[0]
    k, n = tot['B', dd]
    ka, na_ = tot['A', dd]
    P(f'{d:15s} {statistics.median(cnt[e].values()):8.0f}   {k}/{n}={k / n:.1%}   {ka}/{na_}={ka / na_:.1%}')
P(f'restaurant      {rmed:8.0f} (unique inspected names)   {nb}/{nb + db}={nb / (nb + db):.1%} (Google Maps resolve)   {na}/{na + da}={na / (na + da):.1%}')
print(out.getvalue() and '', end='')
open('followup/F10_out.txt', 'w').write(out.getvalue())
