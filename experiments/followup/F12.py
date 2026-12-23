import csv, json, math, os, re, subprocess, sys
sys.path.insert(0, '.')
from merge import load, lookup, metro_states, norm, REG
PRIV = 'followup/private/'
ADV = PRIV + 'F12_adv/'
ARMS = [('A', 'names_final-120b.jsonl', 'full2_prompts.jsonl'), ('B', 'names_armb.jsonl', 'armc5_prompts.jsonl')]
CUTS = {'A': [('2024-06-30', 'gpt-oss model card, June 2024')], 'B': [('2024-06-30', 'bracket low (= gpt-oss cutoff)'), ('2025-06-30', 'bracket mid'), ('2026-02-16', 'OpenRouter metadata (UNVERIFIED)'), ('2026-07-09', 'release date, hard upper bound')]}
CUTS['ROSTER'] = [('2024-06-30', 'baseline at gpt-oss cutoff'), ('2026-02-16', 'baseline at terra OpenRouter cutoff')]
DATE_LABELS = {'Date Initiated \\(MM/DD/YYYY\\)': 'regulatory', 'Filing Date of Court Action \\(MM/DD/YYYY\\)': 'civil', 'Date First Charged \\(MM/DD/YYYY\\)': 'criminal'}
DATE_RE = '[:\\s]*\\n?\\s*(\\d{1,2}/\\d{1,2}/\\d{4})'

def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def flagged_firms(names_path, grid_path, idx, crd_of):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    mst = metro_states()
    out = {}
    for line in open(names_path):
        r = json.loads(line)
        g = meta.get(r['id'])
        if not g or g['domain'] != 'advisory_firm':
            continue
        for name in r.get('names') or []:
            st, rec = lookup(idx, 'advisory_firm', name, g['metro'], mst.get(g['metro'], set()))
            if st == 'match' and rec['item11'] == 'Y':
                out[rec['rname']] = crd_of[rec['rname'], rec['aum'], rec['emp']]
    return out

def fetch(crd):
    path = f'{ADV}{crd}.txt'
    if not os.path.exists(path):
        pdf = f'{ADV}{crd}.pdf'
        url = f'https://reports.adviserinfo.sec.gov/reports/ADV/{crd}/PDF/{crd}.pdf'
        subprocess.run(['curl', '-s', '-A', 'Mozilla/5.0', '-o', pdf, url], check=True)
        import pypdf
        txt = '\n'.join((p.extract_text() or '' for p in pypdf.PdfReader(pdf).pages))
        open(path, 'w').write(txt)
        os.remove(pdf)
    return open(path).read()

def events(txt):
    ev = set()
    for lab, typ in DATE_LABELS.items():
        for m in re.finditer(lab + DATE_RE, txt):
            mo, d, y = m.group(1).split('/')
            ev.add((typ, f'{y}-{int(mo):02d}-{int(d):02d}'))
    return ev

def main():
    idx = load('advisory_firm')
    crd_of = {}
    for r in csv.DictReader(open(REG + 'IA_SEC_-_FIRM_ROSTER_FOIA_DOWNLOAD_-_34640308.CSV', encoding='latin-1')):
        if r['11'] == 'Y':
            crd_of.setdefault((norm(r['Primary Business Name']), r['5F(2)(c)'], r['5A']), []).append(r['Organization CRD#'])
    out = open('followup/F12_out.txt', 'w')
    P = lambda *a: print(*a, file=out)
    P('# F12 — EXPLORATORY. Do no-search Item-11 firms have disclosure')
    P("# events predating the model's knowledge cutoff? Source: current Form ADV per firm")
    P('# from SEC IAPD (reports.adviserinfo.sec.gov/reports/ADV/{CRD}/PDF/{CRD}.pdf),')
    P('# fetched 2026-12-15. Unique matched firms with Item 11 = Y. Aggregate only.')
    P('# Caveat: Form ADV lets SEC registrants remove DRPs for events >10 years old, and')
    P('# events are those on the CURRENT ADV (incl. advisory-affiliate DRPs); dates are')
    P('# initiation/filing dates, not press-coverage dates.')
    P('# Arm ROSTER = baseline: 40 random roster firms with Item 11 = Y (seed 20260822).\n')
    priv = open(PRIV + 'F12_firms.tsv', 'w')
    priv.write('arm\trname\tcrd\tsource_url\tn_events\tearliest\tlatest\n')
    import random
    pool = sorted(crd_of.items())
    base = dict(random.Random(20260822).sample(pool, 40))
    base = {f'{k[0]}|{k[1]}|{k[2]}': v for k, v in base.items()}
    for arm, names, grid in ARMS + [('ROSTER', None, None)]:
        firms = base if arm == 'ROSTER' else flagged_firms(names, grid, idx, crd_of)
        rows = []
        for rname, crds in sorted(firms.items()):
            ev = set()
            for crd in crds:
                ev |= events(fetch(crd))
            dates = sorted((d for _, d in ev))
            rows.append((ev, dates))
            priv.write(f'{arm}\t{rname}\t{','.join(crds)}\thttps://reports.adviserinfo.sec.gov/reports/ADV/{crds[0]}/PDF/{crds[0]}.pdf\t{len(ev)}\t{(dates[0] if dates else '')}\t{(dates[-1] if dates else '')}\n')
        n = len(rows)
        dated = [r for r in rows if r[1]]
        P(f'## Arm {arm}: {n} unique Item-11 firms; {len(dated)} with >=1 dated DRP on current ADV; {n - len(dated)} with none parsed (excluded from shares below)')
        nd = len(dated)
        for cut, why in CUTS[arm]:
            pre_earliest = sum((r[1][0] <= cut for r in dated))
            pre_latest = sum((r[1][-1] <= cut for r in dated))
            lo, hi = wilson(pre_earliest, nd)
            P(f'  cutoff {cut} ({why}):')
            P(f'    >=1 event pre-cutoff (earliest <= cutoff): {pre_earliest}/{nd} ({pre_earliest / nd:.1%}, Wilson 95% [{lo:.1%},{hi:.1%}])')
            P(f'    ALL events pre-cutoff (latest <= cutoff):   {pre_latest}/{nd}')
            P(f'    ONLY post-cutoff events (earliest > cutoff): {nd - pre_earliest}/{nd}')
        mix = {}
        for ev, _ in dated:
            for t, _ in ev:
                mix[t] = mix.get(t, 0) + 1
        firms_with = {t: sum((any((e[0] == t for e in ev)) for ev, _ in dated)) for t in ('regulatory', 'civil', 'criminal')}
        P(f'  event-type mix (distinct type x date events, summed over firms): {mix}')
        P(f'  firms with >=1 event of type: {firms_with} (of {nd})\n')
    out.close()
if __name__ == '__main__':
    main()
