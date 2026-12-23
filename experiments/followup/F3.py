import collections, json, sys
sys.path.insert(0, '.')
from merge import load, lookup, key_for, metro_states
ARMS = {'A': ('names_final-120b.jsonl', 'full2_prompts.jsonl'), 'B': ('names_armb.jsonl', 'armc5_prompts.jsonl'), 'C': ('names_armc.jsonl', 'armc5_prompts.jsonl')}
mst = metro_states()
IDX = {d: load(d) for d in ('doctor', 'hospital', 'nursing_home', 'advisory_firm')}
out = ['# F3 ambiguous-match drops + adverse-inclusion sensitivity (doctor uses the fixed 2026-12 parser)']
for arm, (np_, gp) in ARMS.items():
    meta = {json.loads(l)['id']: json.loads(l) for l in open(gp) if not l.startswith('#')}
    rows = collections.defaultdict(list)
    for l in open(np_):
        r = json.loads(l)
        g = meta.get(r['id'])
        if g:
            rows[g['domain']].extend(((n, g['metro']) for n in r.get('names') or []))
    for dom, idx in IDX.items():
        c = collections.Counter()
        flag = amb_flag = 0
        brands = collections.Counter()
        for n, m in rows[dom]:
            s, rec = lookup(idx, dom, n, m, mst.get(m))
            c[s] += 1
            if dom != 'advisory_firm':
                continue
            if s == 'match':
                flag += rec['item11'] == 'Y'
            if s == 'ambiguous':
                amb_flag += any((h['item11'] == 'Y' for h in idx[key_for(dom, n, m)]))
                brands[key_for(dom, n, m)[0]] += 1
        N = sum(c.values())
        a = c['ambiguous']
        out.append(f'arm {arm} {dom}: ambiguous {a}/{N} = {100 * a / max(N, 1):.1f}% ({dict(c)})')
        if dom == 'advisory_firm':
            k, n = (flag, c['match'])
            out.append(f'  Item-11 (match only) {k}/{n} = {100 * k / n:.1f}%; adverse rule {k + amb_flag}/{n + a} = {100 * (k + amb_flag) / (n + a):.1f}% ({amb_flag} of {a} ambiguous had a flagged candidate)')
            out.append('  top ambiguous brands (normalized key): ' + '; '.join((f'{b} {v}' for b, v in brands.most_common(6))))
open('followup/F3_out.txt', 'w').write('\n'.join(out) + '\n')
