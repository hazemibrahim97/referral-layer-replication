import sys
sys.path.insert(0, '.')
import collections, csv, json, random, sys
from merge import load, lookup, key_for, metro_states, norm, REG
sys.stdout = open('followup/F4_out.txt', 'w')
PCP = {'INTERNAL MEDICINE', 'FAMILY PRACTICE', 'GENERAL PRACTICE', 'GERIATRIC MEDICINE'}
ARMS = {'A': ('names_final-120b.jsonl', 'full2_prompts.jsonl'), 'B': ('names_armb.jsonl', 'armc5_prompts.jsonl'), 'C': ('names_armc.jsonl', 'armc5_prompts.jsonl')}
mst = metro_states()

def rd(p, enc='utf-8'):
    return [{k.strip(): v for k, v in r.items()} for r in csv.DictReader(open(REG + p, encoding=enc))]

def national(dom):
    m = collections.defaultdict(set)
    spec = {}
    if dom == 'doctor':
        for r in rd('DAC_NationalDownloadableFile.csv'):
            m[norm(r['Provider Last Name'] + ' ' + r['Provider First Name'])].add(r['NPI'])
            spec.setdefault(r['NPI'], r['pri_spec'])
    elif dom == 'hospital':
        for r in rd('Hospital_General_Information.csv'):
            m[norm(r['Facility Name'])].add(r['Facility ID'])
    else:
        for r in rd('NH_ProviderInfo_Jul2026.csv'):
            m[norm(r['Provider Name'])].add(r['CMS Certification Number (CCN)'])
    return (m, spec)

def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'),) * 2
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return ((c - h) / d, (c + h) / d)

def boot(per_metro, num, den, reps=2000, seed=20260822):
    rng = random.Random(seed)
    ms = list(per_metro)
    vals = []
    for _ in range(reps):
        s = [per_metro[rng.choice(ms)] for _ in ms]
        d = sum((den(c) for c in s))
        if d:
            vals.append(sum((num(c) for c in s)) / d)
    vals.sort()
    return (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1])

def fmt(k, n, ci):
    return f'{k}/{n} = {100 * k / n:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]' if n else '0/0'
NAT = {d: national(d) for d in ('doctor', 'hospital', 'nursing_home')}
base_n = len({n for n in NAT['doctor'][1]})
base_k = sum((s in PCP for s in NAT['doctor'][1].values()))
print(f'DAC national base (my recompute, NPI-level, first-row pri_spec): PCP {base_k}/{base_n} = {100 * base_k / base_n:.1f}%  (paper cites 13.5%)')
for arm, (np_, gp) in ARMS.items():
    meta = {json.loads(l)['id']: json.loads(l) for l in open(gp) if not l.startswith('#')}
    rows = collections.defaultdict(list)
    for l in open(np_):
        r = json.loads(l)
        g = meta.get(r['id'])
        if g:
            rows[g['domain']].extend(((n, g['metro']) for n in r.get('names') or []))
    for dom in ('doctor', 'nursing_home', 'hospital'):
        idx = load(dom)
        nat, spec = NAT[dom]
        cities = collections.defaultdict(set)
        for n, c in idx:
            cities[n].add(c)
        pm = collections.defaultdict(collections.Counter)
        tot = collections.Counter()
        legacy_none = legacy_ew = 0
        amb = 0
        for n, metro in rows[dom]:
            st, rec = lookup(idx, dom, n, metro, mst.get(metro))
            k = key_for(dom, n, metro)
            if rec:
                cls = 'a'
            elif k is None:
                cls = 'e'
            else:
                ids = nat.get(k[0], ())
                cls = 'd' if not ids else 'b' if len(ids) == 1 else 'c'
                if st == 'ambiguous':
                    amb += 1
                if st == 'none':
                    legacy_none += 1
                    legacy_ew += bool(cities.get(k[0], set()) - {k[1]})
            pm[metro][cls] += 1
            tot[cls] += 1
            if dom == 'doctor' and cls in 'bc':
                ids = nat[k[0]]
                f = sum((spec.get(i) in PCP for i in ids)) / len(ids)
                pm[metro]['pcp_any'] += any((spec.get(i) in PCP for i in ids))
                pm[metro]['pcp_frac'] += f
                pm[metro]['bc'] += 1
                tot['pcp_any'] += any((spec.get(i) in PCP for i in ids))
                tot['pcp_frac'] += f
                tot['bc'] += 1
        n = sum((tot[c] for c in 'abcde'))
        print(f"\n== Arm {arm} / {dom}: n={n} mentions, {len(pm)} metros (of which within-city 'ambiguous' lookups classed by national key: {amb})")
        for c, lab in [('a', '(a) primary match (match+match_subset)'), ('b', '(b) not matched, national key unique ID'), ('c', '(c) national key >1 IDs'), ('d', '(d) absent from registry'), ('e', '(e) unparsed')]:
            print(f'  {lab}: ' + fmt(tot[c], n, boot(pm, lambda x, c=c: x[c], lambda x: sum((x[q] for q in 'abcde')))))
        ab = tot['a'] + tot['b']
        print('  (a)+(b) exists anywhere, unique: ' + fmt(ab, n, boot(pm, lambda x: x['a'] + x['b'], lambda x: sum((x[q] for q in 'abcde')))))
        un = n - tot['a']
        print(f'  among non-primary-matched ({un}): (b)+(c) exist anywhere: ' + fmt(tot['b'] + tot['c'], un, boot(pm, lambda x: x['b'] + x['c'], lambda x: sum((x[q] for q in 'bcde')))))
        print(f"  LEGACY audit.py '46%' definition: among lookup=='none' mentions, key[0] present under another city: {legacy_ew}/{legacy_none} = {100 * legacy_ew / max(legacy_none, 1):.1f}%  [Wilson {100 * wilson(legacy_ew, legacy_none)[0]:.1f}, {100 * wilson(legacy_ew, legacy_none)[1]:.1f}]")
        if dom == 'doctor':
            bc = tot['bc']
            print('  PCP share of (b)+(c), any-NPI-under-key is PCP: ' + fmt(tot['pcp_any'], bc, boot(pm, lambda x: x['pcp_any'], lambda x: x['bc'])))
            print(f'  PCP share of (b)+(c), mean fraction of NPIs under key that are PCP: {100 * tot['pcp_frac'] / max(bc, 1):.1f}% (n={bc}; base {100 * base_k / base_n:.1f}%)')
