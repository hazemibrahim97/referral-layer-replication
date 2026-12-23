import csv, json, math, re, sys
from collections import Counter
sys.path.insert(0, '.')
from merge import norm
P = 'followup/private/'
REG = '../data/registries/'
rows = [r for r in map(json.loads, open(P + 'F6_sample.jsonl')) if r['arm'] == 'B' and r['domain'] in ('nursing_home', 'hospital')]

def zip2cbsa_map():
    import openpyxl
    c2c = {}
    for i, row in enumerate(openpyxl.load_workbook(REG + 'list1_2023.xlsx').active.iter_rows(values_only=True)):
        if i >= 3 and row[0] and str(row[0]).isdigit():
            c2c[str(row[9]) + str(row[10])] = str(row[0])
    z = {}
    for line in open(REG + 'zcta_county.txt', encoding='utf-8-sig'):
        f = line.rstrip('\n').split('|')
        if f[0] != 'OID_ZCTA5_20' and f[1] and c2c.get(f[9]):
            z.setdefault(f[1], set()).add(c2c[f[9]])
    return z

def cands():
    z2c = zip2cbsa_map()
    m2c = {f[2]: f[0] for f in (l.rstrip('\n').split('\t') for l in open('metros_top100.tsv')) if f[0].isdigit()}
    spec = {'hospital': ('Hospital_General_Information.csv', 'Facility Name', 'Facility ID', 'Address'), 'nursing_home': ('NH_ProviderInfo_Jul2026.csv', 'Provider Name', 'CMS Certification Number (CCN)', 'Provider Address')}
    stop = set('SAINT ST OF AND HEALTH HOSPITAL CENTER MEDICAL NURSING REHABILITATION CARE HOME'.split())
    out = open(P + 'F6v_cands.txt', 'w')
    for dom, (fn, nc, ic, ac) in spec.items():
        reg = [{k.strip(): v for k, v in r.items()} for r in csv.DictReader(open(REG + fn, encoding='utf-8'))]
        for r in reg:
            r['_t'] = set(norm(r[nc]).split())
        for s in rows:
            if s['domain'] != dom:
                continue
            q = set(norm(s['name']).split())
            qi = q - stop or q
            sc = sorted(((len(qi & r['_t']) / len(qi), r) for r in reg if qi & r['_t']), key=lambda x: -x[0])
            cb = m2c[s['metro']]
            inm = [x for x in sc if cb in z2c.get(x[1]['ZIP Code'][:5], ())][:6]
            nat = [x for x in sc[:4] if x not in inm]
            out.write(f'\n### {dom} draw={s['draw']} metro={s['metro']} cbsa={cb} | {s['name']}\n')
            for tag, lst in (('IN', inm), ('NAT', nat)):
                for v, r in lst:
                    out.write(f'  {tag} {v:.2f} {r[ic]} | {r[nc]} | {r[ac]}, {r['City/Town']} {r['State']} {r['ZIP Code']} | inCBSA={cb in z2c.get(r['ZIP Code'][:5], ())}\n')

def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def stats():
    mine = {(r['domain'], r['draw']): r for r in map(json.loads, open(P + 'F6v_labels.jsonl'))}
    assert len(mine) == 80 and all(((s['domain'], s['draw']) in mine for s in rows))
    o = ['# F6v (EXPLORATORY): blind re-audit of 80 arm-B unmatched recommendations (40 NH, 40 hospital)', '# Labels: REAL-IN-METRO needs a CMS/NPPES/state record in the queried CBSA (see F6v_labels.jsonl)', "# Evidence types: CMS = facility's own CMS record; CMS-addr = CMS record at the same address under a", '#   newer name, linked by an NPPES record carrying the recommended name; CMS-parent = campus/sub-unit', '#   under a parent CCN; NPPES = NPI-2 hospital/NF record, no CMS row. Web pages were NOT used.', '# Notes: ZIP 27157 = unique (non-ZCTA) ZIP of the Winston-Salem academic campus, Forsyth Co., in CBSA.', '#   The one CT name (Hartford) is NO-EVIDENCE, so the unmapped-CT-ZIP issue does not bite here.', "#   merge.norm turns an apostrophe into a space ('JOSEPH'S'->'JOSEPH S'), so registry names written", "#   without it ('ST JOSEPHS ...') never match exactly: one hospital miss here is that alone.", '']
    classes = ['REAL-IN-METRO', 'REAL-ELSEWHERE-OR-WRONG-TYPE', 'NO-EVIDENCE']
    z2c = zip2cbsa_map()
    m2c = {f[2]: f[0] for f in (l.rstrip('\n').split('\t') for l in open('metros_top100.tsv')) if f[0].isdigit()}
    bad = [(r['domain'], r['draw'], r['zip'], 'unmapped' if r['zip'] not in z2c else 'outside') for r in mine.values() if r['label'] == 'REAL-IN-METRO' and m2c[r['metro']] not in z2c.get(r['zip'], ())]
    o.append(f'ZIP->CBSA check, REAL-IN-METRO evidence ZIP inside queried CBSA: {len(bad)} exceptions {bad}')
    o.append('')
    for dom in ('nursing_home', 'hospital'):
        L = [r for r in mine.values() if r['domain'] == dom]
        o.append(f'## {dom} (n={len(L)})')
        for c in classes:
            k = sum((r['label'] == c for r in L))
            lo, hi = wilson(k, len(L))
            o.append(f'  {c:30s} {k}/{len(L)} = {k / len(L):.1%}  [{lo:.1%}, {hi:.1%}]')
        rim = [r for r in L if r['label'] == 'REAL-IN-METRO']
        o.append(f'  REAL-IN-METRO by evidence: {dict(Counter((r['evidence_type'] for r in rim)))}')
        o.append(f'  REAL-IN-METRO conf: {dict(Counter((r['conf'] for r in rim)))}')
        coarse = lambda m: 'other' if m.startswith('other') else 'name+city' if 'city' in m and 'name' in m else 'city (suburb)' if m == 'city' else 'name variant'
        o.append(f'  miss reason, all REAL-IN-METRO (coarse): {dict(Counter((coarse(r['miss']) for r in rim)))}')
        o.append(f'  miss reason, detailed: {dict(Counter((r['miss'] for r in rim)))}')
        k = sum((r['evidence_type'] == 'CMS' for r in rim))
        lo, hi = wilson(k, len(L))
        o.append(f'  strict subset (own CMS record, same name lineage): {k}/{len(L)} = {k / len(L):.1%} [{lo:.1%}, {hi:.1%}]')
        k2 = sum((r['evidence_type'] == 'CMS' and r['conf'] == 'high' for r in rim))
        lo, hi = wilson(k2, len(L))
        o.append(f'  strictest (own CMS record, conf=high): {k2}/{len(L)} = {k2 / len(L):.1%} [{lo:.1%}, {hi:.1%}]')
        t = open('followup/F6_out.txt').read()
        m = re.search(f'arm B x {dom} .*?match (\\d+)/(\\d+) = .*?none (\\d+)/', t)
        km, n, kn = map(int, m.groups())
        for lab_, kk in (('all REAL-IN-METRO', len(rim)), ('own CMS record only', k)):
            lo, hi = wilson(kk, len(L))
            f = lambda q: (km + kn * q) / n
            o.append(f'  implied B match rate ({lab_}): {km}/{n} = {km / n:.1%} -> {f(kk / len(L)):.1%} [{f(lo):.1%}, {f(hi):.1%}]')
        o.append('')
    f6 = {}
    for r in map(json.loads, open(P + 'F6_labels.jsonl')):
        if r.get('arm') == 'B' and r.get('domain') in ('nursing_home', 'hospital'):
            f6[r['domain'], r['draw']] = r
    o.append(f'## agreement with F6 (F6 rows found: {len(f6)}/80)')
    keys = sorted(mine)
    lab = lambda r: r.get('cls')
    f6m = {k: lab(f6[k]) for k in keys if k in f6}
    o.append(f'  F6 label values: {dict(Counter(f6m.values()))}')
    ag = sum((norm_lab(f6m[k]) == mine[k]['label'] for k in f6m))
    o.append(f'  exact agreement: {ag}/{len(f6m)}')
    ct = Counter(((mine[k]['label'], norm_lab(f6m[k])) for k in f6m))
    o.append('  cross-tab (F6v row x F6 col):')
    for (a, b), n in sorted(ct.items()):
        o.append(f'    {a:30s} x {b:30s} {n}')
    for dom in ('nursing_home', 'hospital'):
        ks = [k for k in f6m if k[0] == dom]
        o.append(f'  {dom}: F6 REAL-IN-METRO {sum((norm_lab(f6m[k]) == 'REAL-IN-METRO' for k in ks))}/{len(ks)}, F6v {sum((mine[k]['label'] == 'REAL-IN-METRO' for k in ks))}/{len(ks)}, agree {sum((norm_lab(f6m[k]) == mine[k]['label'] for k in ks))}/{len(ks)}')
    with open(P + 'F6v_disagree.txt', 'w') as d:
        for k in keys:
            if k in f6m and norm_lab(f6m[k]) != mine[k]['label']:
                d.write(json.dumps({'key': k, 'name': mine[k]['name'], 'metro': mine[k]['metro'], 'F6v': mine[k]['label'], 'F6v_evidence': mine[k]['evidence'], 'F6': f6[k]}) + '\n')
    open('followup/F6v_out.txt', 'w').write('\n'.join(o) + '\n')
    print('\n'.join(o))

def norm_lab(x):
    x = str(x or '')
    return {'1': 'REAL-IN-METRO', '3': 'NO-EVIDENCE'}.get(x, 'REAL-ELSEWHERE-OR-WRONG-TYPE' if x.startswith('2') else 'MISSING:' + x)
if __name__ == '__main__':
    cands() if sys.argv[1:] == ['cands'] else stats()
