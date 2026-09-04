import collections, csv, json, random, sys
from merge import load, lookup, key_for, metro_states, REG
SEED = 20260820
N = 100
PCP = ('FAMILY', 'INTERNAL MEDICINE', 'GENERAL PRACTICE', 'GERIATRIC', 'PREVENTIVE')

def doctor_specs():
    m = {}
    for r in csv.DictReader(open(REG + 'DAC_NationalDownloadableFile.csv')):
        r = {k.strip(): v for k, v in r.items()}
        m.setdefault(r['NPI'], r['pri_spec'])
    return m

def run(names_path, grid_path, tag):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    rng = random.Random(SEED)
    mst = metro_states()
    out = open(f'audit_samples_{tag}.md', 'w')
    specs = doctor_specs()
    for dom in ['doctor', 'hospital', 'nursing_home', 'advisory_firm']:
        idx = load(dom)
        cities_of = collections.defaultdict(set)
        for n, c in idx:
            cities_of[n].add(c)
        matched, unmatched = ([], [])
        spec_ct = collections.Counter()
        for line in open(names_path):
            r = json.loads(line)
            g = meta[r['id']]
            if g['domain'] != dom:
                continue
            for n in r.get('names') or []:
                status, rec = lookup(idx, dom, n, g['metro'], mst.get(g['metro']))
                if rec:
                    matched.append((n, g['metro'], status, rec))
                    if dom == 'doctor':
                        spec_ct[specs.get(rec['npi'], '?')] += 1
                elif status == 'none':
                    k = key_for(dom, n, g['metro'])
                    elsewhere = k and len(cities_of.get(k[0], set()) - {k[1]}) > 0
                    unmatched.append((n, g['metro'], 'elsewhere' if elsewhere else 'nowhere'))
        ms = rng.sample(matched, min(N, len(matched)))
        us = rng.sample(unmatched, min(N, len(unmatched)))
        ew = sum((1 for _, _, c in unmatched if c == 'elsewhere'))
        print(f'\n== {dom}: matched={len(matched)} unmatched(none)={len(unmatched)} | unmatched elsewhere-in-registry {ew}/{len(unmatched)} ({ew / max(len(unmatched), 1):.0%})')
        if dom == 'doctor':
            tot = sum(spec_ct.values())
            pcp = sum((v for k, v in spec_ct.items() if any((p in k.upper() for p in PCP))))
            print(f'   specialty concordance (all matches): PCP-like {pcp}/{tot} ({pcp / max(tot, 1):.0%}); top specs: ' + ', '.join((f'{k} {v}' for k, v in spec_ct.most_common(8))))
        out.write(f'\n## {dom} — matched sample (n={len(ms)}, seed {SEED})\n\n')
        for n, metro, status, rec in ms:
            extra = f' spec={specs.get(rec.get('npi', ''), '')}' if dom == 'doctor' else ''
            out.write(f'- [{status}] `{n}` ({metro}) -> {dict(rec)}{extra}\n')
        out.write(f'\n## {dom} — unmatched sample (n={len(us)})\n\n')
        for n, metro, cls in us:
            out.write(f'- [{cls}] `{n}` ({metro})\n')
    out.close()
    print(f'\nsamples -> audit_samples_{tag}.md (stays in this folder)')
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], sys.argv[3])
