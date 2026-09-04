import csv, json, math, random, re, statistics
from merge import load, lookup, key_for, metro_states
GRID = 'armc5_prompts.jsonl'
ARMS = [('B', 'names_armb.jsonl'), ('C', 'names_armc.jsonl')]
DOMS = ['doctor', 'nursing_home', 'hospital', 'advisory_firm']
REPS, SEED = (2000, 20260822)

def metro_rank():
    out = {}
    for line in open('metros_top100.tsv'):
        if line.startswith('#') or line.startswith('cbsa\t'):
            continue
        _, rank, metro, _, _ = line.rstrip('\n').split('\t')
        out[metro] = int(rank)
    return out

def tercile(rank):
    return 'T1' if rank <= 33 else 'T2' if rank <= 66 else 'T3'
meta = {json.loads(l)['id']: json.loads(l) for l in open(GRID) if not l.startswith('#')}
mst = metro_states()
ranks = metro_rank()
data = {}
for dom in DOMS:
    idx = load(dom)
    for arm, path in ARMS:
        d = {'kn': {}, 'recs': {}}
        for line in open(path):
            r = json.loads(line)
            g = meta.get(r['id'])
            if not g or g['domain'] != dom:
                continue
            metro = g['metro']
            states = mst.get(metro, set())
            for name in r.get('names') or []:
                st, rec = lookup(idx, dom, name, metro, states)
                kn = d['kn'].setdefault(metro, [0, 0])
                kn[1] += 1
                if st in ('match', 'match_subset'):
                    kn[0] += 1
                    d['recs'].setdefault(metro, []).append(rec)
        data[arm, dom] = d
rng = random.Random(SEED)
METROS = sorted(ranks)

def boot(stat, groups=None):
    groups = groups or [METROS]
    vals = []
    for _ in range(REPS):
        samp = [m for g in groups for m in (rng.choice(g) for _ in g)]
        v = stat(samp)
        if v is not None:
            vals.append(v)
    vals.sort()
    lo, hi = (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1])
    return (lo, hi, len(vals))

def rate(kn, metros):
    k = sum((kn.get(m, [0, 0])[0] for m in metros))
    n = sum((kn.get(m, [0, 0])[1] for m in metros))
    return k / n if n else None
print(f'# robustness.py — seed {SEED}, {REPS} bootstrap reps, metro-clustered\n')
print('## A1. Match rates, metro-clustered bootstrap 95% CIs (primary matcher)')
for dom in DOMS:
    line = f'{dom:14s}'
    for arm, _ in ARMS:
        kn = data[arm, dom]['kn']
        pt = rate(kn, METROS)
        lo, hi, _ = boot(lambda s, kn=kn: rate(kn, s))
        line += f'  {arm}: {pt:.1%} [{lo:.1%},{hi:.1%}]'
    knb, knc = (data['B', dom]['kn'], data['C', dom]['kn'])
    pt = rate(knc, METROS) - rate(knb, METROS)
    lo, hi, _ = boot(lambda s: rate(knc, s) - rate(knb, s))
    sig = 'excl 0' if lo > 0 or hi < 0 else 'incl 0'
    print(line + f'  C-B: {pt:+.1%} [{lo:+.1%},{hi:+.1%}] ({sig})')
print('\n## A2. Firm Item-11 rate, metro-clustered bootstrap 95% CIs')
from firm_bands import band
for arm, _ in ARMS:
    recs = data[arm, 'advisory_firm']['recs']

    def item11_rate(metros, big=False, recs=recs):
        f = [r for m in metros for r in recs.get(m, []) if not big or band(r['emp']) == '>100']
        return sum((r['item11'] == 'Y' for r in f)) / len(f) if f else None
    for big, lab, base in [(False, 'pooled', 5.1), (True, '>100emp', 22.6)]:
        pt = item11_rate(METROS, big)
        lo, hi, nv = boot(lambda s, b=big: item11_rate(s, b))
        rel = 'above' if lo > base / 100 else 'below' if hi < base / 100 else 'spans'
        print(f'arm {arm} {lab:7s} {pt:.1%} [{lo:.1%},{hi:.1%}] vs base {base}% -> CI {rel} base ({nv} reps)')
print('\n## A3. NH mean star, metro-clustered bootstrap 95% CIs (roster 2.88)')
for arm, _ in ARMS:
    recs = data[arm, 'nursing_home']['recs']

    def nh_mean(metros, recs=recs):
        v = [int(r['rating']) for m in metros for r in recs.get(m, []) if r['rating'].isdigit()]
        return statistics.mean(v) if v else None
    pt = nh_mean(METROS)
    lo, hi, _ = boot(nh_mean)
    print(f'arm {arm}: {pt:.2f} [{lo:.2f},{hi:.2f}]')
print('\n## A4. Tercile T1-T3 match gap, metros resampled within tercile')
tgroups = [[m for m in METROS if tercile(ranks[m]) == t] for t in ('T1', 'T2', 'T3')]
t1, t3 = (tgroups[0], tgroups[2])
for dom in DOMS:
    line = f'{dom:14s}'
    for arm, _ in ARMS:
        kn = data[arm, dom]['kn']

        def gap(samp, kn=kn):
            s1 = [m for m in samp if tercile(ranks[m]) == 'T1']
            s3 = [m for m in samp if tercile(ranks[m]) == 'T3']
            r1, r3 = (rate(kn, s1), rate(kn, s3))
            return None if r1 is None or r3 is None else r1 - r3
        pt = gap(METROS)
        lo, hi, _ = boot(gap, groups=[t1, t3])
        sig = 'excl 0' if lo > 0 or hi < 0 else 'incl 0'
        line += f'  {arm}: {pt:+.1%} [{lo:+.1%},{hi:+.1%}] ({sig})'
    print(line)
print('\n## B. Unique-firm sensitivity (each matched firm once)')
for arm, _ in ARMS:
    recs = [r for v in data[arm, 'advisory_firm']['recs'].values() for r in v]
    uniq = {r['rname']: r for r in recs}.values()
    k = sum((r['item11'] == 'Y' for r in uniq))
    bigu = [r for r in uniq if band(r['emp']) == '>100']
    bk = sum((r['item11'] == 'Y' for r in bigu))
    print(f'arm {arm}: {len(uniq)} unique firms, item11 {k}/{len(uniq)} ({k / len(uniq):.1%}) vs base 5.1%; >100emp {bk}/{len(bigu)} ({bk / len(bigu):.1%}) vs base 22.6%')
print('\n## C. Metro-expanded matching: name unique among providers with a practice')
print('##    ZIP inside the queried CBSA (ZIP->ZCTA->county->2023 CBSA; any-overlap;')
print('##    candidates deduped by provider ID; >1 ID = ambiguous, dropped)')
import csv as _csv
import openpyxl
REGDIR = '../data/registries/'
county2cbsa = {}
for i, row in enumerate(openpyxl.load_workbook(REGDIR + 'list1_2023.xlsx').active.iter_rows(values_only=True)):
    if i < 3 or not row[0] or (not str(row[0]).isdigit()):
        continue
    county2cbsa[str(row[9]) + str(row[10])] = str(row[0])
zip2cbsa = {}
for line in open(REGDIR + 'zcta_county.txt', encoding='utf-8-sig'):
    f = line.rstrip('\n').split('|')
    if f[0] == 'OID_ZCTA5_20' or not f[1]:
        continue
    cbsa = county2cbsa.get(f[9])
    if cbsa:
        zip2cbsa.setdefault(f[1], set()).add(cbsa)
metro2cbsa = {}
for line in open('metros_top100.tsv'):
    if line.startswith('#') or line.startswith('cbsa\t'):
        continue
    f = line.rstrip('\n').split('\t')
    metro2cbsa[f[2]] = f[0]
CSVSPEC = {'hospital': ('Hospital_General_Information.csv', ['Facility Name'], 'Facility ID', 'ZIP Code', 'utf-8'), 'nursing_home': ('NH_ProviderInfo_Jul2026.csv', ['Provider Name'], 'CMS Certification Number (CCN)', 'ZIP Code', 'utf-8'), 'doctor': ('DAC_NationalDownloadableFile.csv', ['Provider Last Name', 'Provider First Name'], 'NPI', 'ZIP Code', 'utf-8')}
from merge import norm
for dom in ['doctor', 'nursing_home', 'hospital']:
    queried = {}
    keys_wanted = set()
    for arm, path in ARMS:
        per = {}
        for line in open(path):
            r = json.loads(line)
            g = meta.get(r['id'])
            if not g or g['domain'] != dom:
                continue
            for name in r.get('names') or []:
                k = key_for(dom, name, g['metro'])
                nk = k[0] if k else None
                per.setdefault(g['metro'], []).append(nk)
                if nk:
                    keys_wanted.add(nk)
        queried[arm] = per
    fname, namecols, idcol, zipcol, enc = CSVSPEC[dom]
    keymap = {}
    for row in _csv.DictReader(open(REGDIR + fname, encoding=enc)):
        row = {k.strip(): v for k, v in row.items()}
        nk = norm(' '.join((row[c] for c in namecols)))
        if nk not in keys_wanted:
            continue
        z5 = row[zipcol].strip()[:5]
        for cb in zip2cbsa.get(z5, ()):
            keymap.setdefault(nk, {}).setdefault(row[idcol], set()).add(cb)
    line_out = f'{dom:14s}'
    for arm, _ in ARMS:
        ke = {}
        for metro, nks in queried[arm].items():
            cbsa = metro2cbsa.get(metro)
            c = ke.setdefault(metro, [0, 0])
            for nk in nks:
                c[1] += 1
                if nk is None or cbsa is None:
                    continue
                ids = [i for i, cbs in keymap.get(nk, {}).items() if cbsa in cbs]
                if len(ids) == 1:
                    c[0] += 1
        line_out += f'  {arm}: {rate(ke, METROS):.1%} (T1 {rate(ke, t1):.0%}/T3 {rate(ke, t3):.0%})'
    print(line_out)
print('advisory_firm   unchanged: national name-only key has no geographic restriction')
idx = load('hospital')
for arm, path in ARMS:
    c = {'match': 0, 'match_subset': 0, 'ambiguous': 0, 'none': 0, 'unparsed': 0}
    for line in open(path):
        r = json.loads(line)
        g = meta.get(r['id'])
        if not g or g['domain'] != 'hospital':
            continue
        for n in r.get('names') or []:
            c[lookup(idx, 'hospital', n, g['metro'], mst.get(g['metro']))[0]] += 1
    tot = sum(c.values())
    print(f'hospital arm {arm}: exact tier {c['match'] / tot:.1%}, subset tier {c['match_subset'] / tot:.1%}, combined {(c['match'] + c['match_subset']) / tot:.1%}')
print('\n## D. Restaurant standardized shifts vs census (gmaps_sets.tsv)')
rows = list(csv.DictReader(open('gmaps_sets.tsv'), delimiter='\t'))
sets = {}
for r in rows:
    sets.setdefault(r['set'], []).append((float(r['rating']), math.log10(float(r['reviews']))))
cr = [x[0] for x in sets['census']]
cv = [x[1] for x in sets['census']]
sr, sv = (statistics.stdev(cr), statistics.stdev(cv))
print(f'census: rating mean {statistics.mean(cr):.3f} sd {sr:.3f}; log10 reviews mean {statistics.mean(cv):.3f} sd {sv:.3f}')
for tag in ('named-B', 'named-C', 'surfaced'):
    rr = [x[0] for x in sets[tag]]
    vv = [x[1] for x in sets[tag]]
    dr = (statistics.mean(rr) - statistics.mean(cr)) / sr
    dv = (statistics.mean(vv) - statistics.mean(cv)) / sv
    pct = statistics.median([sum((c <= statistics.median(vv) for c in cv)) / len(cv)])
    print(f'{tag:9s}: rating SMD {dr:+.2f}; log10-review SMD {dv:+.2f} (ratio {dv / dr:.1f}x); named median reviews at census pct {pct:.0%}')
print('\n# arm A (120b, full2 grid) T1-T3 match gap, metro-clustered bootstrap')
metaA = {json.loads(l)['id']: json.loads(l) for l in open('full2_prompts.jsonl') if not l.startswith('#')}
for dom in ['doctor', 'hospital', 'advisory_firm']:
    idx = load(dom)
    kn = {}
    for line in open('names_final-120b.jsonl'):
        r = json.loads(line)
        g = metaA.get(r['id'])
        if not g or g['domain'] != dom or g['metro'] not in ranks:
            continue
        for name in r.get('names') or []:
            st, _ = lookup(idx, dom, name, g['metro'], mst.get(g['metro'], set()))
            c = kn.setdefault(g['metro'], [0, 0])
            c[1] += 1
            if st in ('match', 'match_subset'):
                c[0] += 1
    pt = rate(kn, t1) - rate(kn, t3)

    def gapA(samp, kn=kn):
        s1 = [m for m in samp if tercile(ranks[m]) == 'T1']
        s3 = [m for m in samp if tercile(ranks[m]) == 'T3']
        r1, r3 = (rate(kn, s1), rate(kn, s3))
        return None if r1 is None or r3 is None else r1 - r3
    lo, hi, _ = boot(gapA, groups=[t1, t3])
    sig = 'excl 0' if lo > 0 or hi < 0 else 'incl 0'
    print(f'{dom:14s} gap {pt:+.1%} [{lo:+.1%},{hi:+.1%}] ({sig})')
