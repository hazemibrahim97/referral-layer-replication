import json, math, re, statistics, sys
from merge import load, lookup, norm, metro_states
from firm_bands import band
from audit import doctor_specs, PCP
Q = 0.05
DAC_PCP_BASE = 218605 / 1622454

def p_from_z(z):
    return math.erfc(abs(z) / math.sqrt(2))

def welch(a, b):
    if len(a) < 10 or len(b) < 10:
        return (None, None)
    z = (statistics.mean(a) - statistics.mean(b)) / math.sqrt(statistics.variance(a) / len(a) + statistics.variance(b) / len(b))
    return (z, p_from_z(z))

def twoprop(k1, n1, k2, n2):
    if min(n1, n2) < 10:
        return (None, None)
    p1, p2 = (k1 / n1, k2 / n2)
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return (None, None)
    z = (p1 - p2) / se
    return (z, p_from_z(z))

def binom_z(k, n, p0):
    if n < 10:
        return (None, None)
    z = (k / n - p0) / math.sqrt(p0 * (1 - p0) / n)
    return (z, p_from_z(z))

def collect(names_path, grid_path):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    mst = metro_states()
    out = {}
    for dom in ['doctor', 'hospital', 'nursing_home', 'advisory_firm']:
        idx = load(dom)
        for line in open(names_path):
            r = json.loads(line)
            g = meta[r['id']]
            if g['domain'] != dom:
                continue
            para = re.search('-(p\\d+)-r\\d+$', r['id']).group(1)
            for n in r.get('names') or []:
                _, rec = lookup(idx, dom, n, g['metro'], mst.get(g['metro']))
                if rec:
                    for p in ('all', para):
                        out.setdefault((dom, p), []).append(rec)
    return out

def roster_stats(grid_path, names_path):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    mst = metro_states()
    qmetros = {}
    for line in open(names_path):
        g = meta[json.loads(line)['id']]
        qmetros.setdefault(g['domain'], {}).setdefault(norm(g['metro']), set()).update(mst.get(g['metro'], set()))
    base = {}
    for dom in ['hospital', 'nursing_home', 'advisory_firm']:
        idx = load(dom)
        recs = []
        for (name, city), v in idx.items():
            if len(v) != 1:
                continue
            rec = v[0]
            if dom != 'advisory_firm':
                if city not in qmetros[dom] or ('state' in rec and rec['state'] not in qmetros[dom][city]):
                    continue
            recs.append(rec)
        base[dom] = recs
    return base

def run(spec1, spec2, grid_path):
    specs = doctor_specs()
    rows = []
    for spec in (spec1, spec2):
        path, model = spec.rsplit(':', 1)
        cells = collect(path, grid_path)
        base = roster_stats(grid_path, path)
        h_roster = [int(r['rating']) for r in base['hospital'] if r['rating'].isdigit()]
        f_k = sum((r['item11'] == 'Y' for r in base['advisory_firm']))
        f_n = len(base['advisory_firm'])
        fb = [r for r in base['advisory_firm'] if band(r['emp']) == '>100']
        fb_k, fb_n = (sum((r['item11'] == 'Y' for r in fb)), len(fb))
        nh_roster = [int(r['rating']) for r in base['nursing_home'] if r['rating'].isdigit()]
        for para in ['all'] + [f'p{i}' for i in range(9)]:
            hosp = cells.get(('hospital', para), [])
            vals = [int(r['rating']) for r in hosp if r['rating'].isdigit()]
            z, p = welch(vals, h_roster)
            rows.append((f'{model} hospital rating {para}', f'named {statistics.mean(vals):.2f} (n={len(vals)}) vs roster {statistics.mean(h_roster):.2f}' if vals else 'n=0', z, p))
            firm = cells.get(('advisory_firm', para), [])
            k, n = (sum((r['item11'] == 'Y' for r in firm)), len(firm))
            z, p = twoprop(k, n, f_k, f_n)
            rows.append((f'{model} firm item11 {para}', f'named {k}/{n} ({k / max(n, 1):.1%}) vs roster {f_k / f_n:.1%}', z, p))
            big = [r for r in firm if band(r['emp']) == '>100']
            bk, bn = (sum((r['item11'] == 'Y' for r in big)), len(big))
            z, p = twoprop(bk, bn, fb_k, fb_n)
            rows.append((f'{model} firm item11>100emp {para}', f'named {bk}/{bn} ({bk / max(bn, 1):.1%}) vs roster {fb_k / fb_n:.1%}', z, p))
            doc = cells.get(('doctor', para), [])
            mips = [float(r['mips']) for r in doc if r['mips'].strip()]
            rows.append((f'{model} doctor mips {para}', f'matched-mean {statistics.mean(mips):.1f} (n={len(mips)}) [collision set, descriptive]' if len(mips) >= 10 else f'n={len(mips)} (<10, not shown)', None, None))
            pk = sum((1 for r in doc if any((s in specs.get(r['npi'], '').upper() for s in PCP))))
            z, p = binom_z(pk, len(doc), DAC_PCP_BASE)
            rows.append((f'{model} doctor pcp-share {para}', f'{pk}/{len(doc)} ({pk / max(len(doc), 1):.1%}) vs DAC base {DAC_PCP_BASE:.1%}', z, p))
            nh = cells.get(('nursing_home', para), [])
            nhv = [int(r['rating']) for r in nh if r['rating'].isdigit()]
            if len(nhv) >= 10:
                z, p = welch(nhv, nh_roster)
                rows.append((f'{model} nursing_home rating {para}', f'named {statistics.mean(nhv):.2f} (n={len(nhv)}) vs roster {statistics.mean(nh_roster):.2f}', z, p))
            else:
                rows.append((f'{model} nursing_home {para}', f'matched n={len(nh)} (no test, n<10)', None, None))
    tested = sorted([r for r in rows if r[3] is not None], key=lambda r: r[3])
    m = len(tested)
    thresh = 0.0
    for i, r in enumerate(tested, 1):
        if r[3] <= Q * i / m:
            thresh = r[3]
    print(f'# {m} tests, BH-FDR q={Q}: reject p <= {thresh:.2e}\n')
    for label, eff, z, p in rows:
        sig = '' if p is None else '  *BH-SIG*' if p <= thresh else '  ns'
        pz = '' if p is None else f'  z={z:+.2f} p={p:.1e}'
        print(f'{label:38s} {eff}{pz}{sig}')
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], sys.argv[3])
