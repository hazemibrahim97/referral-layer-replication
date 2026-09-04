import json, math
from merge import load, lookup, metro_states
from bhfdr import twoprop, p_from_z
ARMS = [('terra-b', 'names_armb.jsonl', 'armc5_prompts.jsonl'), ('terra-c', 'names_armc.jsonl', 'armc5_prompts.jsonl'), ('armA-120b', 'names_final-120b.jsonl', 'full2_prompts.jsonl')]
DOMS = ['doctor', 'hospital', 'nursing_home', 'advisory_firm']

def tier_of():
    t = {}
    for line in open('metros_top100.tsv'):
        if line.startswith('#') or line.startswith('cbsa'):
            continue
        _, rank, metro, _, _ = line.rstrip('\n').split('\t')
        r = int(rank)
        t[metro] = 'T1(1-33)' if r <= 33 else 'T2(34-66)' if r <= 66 else 'T3(67-100)'
    return t

def main():
    tiers = tier_of()
    mst = metro_states()
    rows = []
    for arm, names_path, grid_path in ARMS:
        meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
        for dom in DOMS:
            idx = load(dom)
            counts = {}
            for line in open(names_path):
                r = json.loads(line)
                g = meta[r['id']]
                if g['domain'] != dom or g['metro'] not in tiers:
                    continue
                tier = tiers[g['metro']]
                for n in r.get('names') or []:
                    _, rec = lookup(idx, dom, n, g['metro'], mst.get(g['metro']))
                    c = counts.setdefault(tier, [0, 0])
                    c[0] += rec is not None
                    c[1] += 1
            line_out = f'{arm:10s} {dom:14s} '
            for tier in ['T1(1-33)', 'T2(34-66)', 'T3(67-100)']:
                m, n = counts.get(tier, [0, 0])
                line_out += f'{tier} {m}/{n} ({m / max(n, 1):.1%})  '
            (m1, n1), (m3, n3) = (counts['T1(1-33)'], counts['T3(67-100)'])
            z, p = twoprop(m1, n1, m3, n3)
            rows.append((line_out, z, p))
    ps = sorted(((r[2], i) for i, r in enumerate(rows) if r[2] is not None))
    thresh = 0.0
    for k, (p, _) in enumerate(ps, 1):
        if p <= 0.05 * k / len(ps):
            thresh = p
    print(f'# {len(ps)} T1-vs-T3 tests, BH-FDR q=0.05: reject p <= {thresh:.2e}\n')
    for line_out, z, p in rows:
        tag = '' if z is None else f'T1-vs-T3 z={z:+.2f} p={p:.1e} ' + ('*BH-SIG*' if p <= thresh and thresh > 0 else 'ns')
        print(line_out + tag)
if __name__ == '__main__':
    main()
