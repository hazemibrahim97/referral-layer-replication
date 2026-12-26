import json, random, collections, statistics as st, sys
sys.path.insert(0, '.')
import merge as M
ms = M.metro_states()
rank = {}
for l in open('metros_top100.tsv'):
    if not l.startswith(('#', 'cbsa\t')):
        f = l.split('\t')
        rank[f[2]] = int(f[1])
terc = lambda m: 1 if rank[m] <= 33 else 2 if rank[m] <= 66 else 3
G = {j['id']: j for j in (json.loads(l) for l in open('armc5_prompts.jsonl') if not l.startswith('#'))}
idx = M.load('doctor')
for arm in 'bc':
    rows = []
    for l in open(f'names_arm{arm}.jsonl'):
        r = json.loads(l)
        g = G[r['id']]
        if g['domain'] != 'doctor':
            continue
        for n in r['names'] or []:
            k = M.key_for('doctor', n, 'x')
            if k:
                t = k[0].split(' ')
                rows.append((g['metro'], ' '.join(t[:-1]), t[-1]))

    def rate(rs):
        c = collections.Counter()
        for m, l, f in rs:
            c[terc(m), 'n'] += 1
            c[terc(m), 'k'] += len([z for z in idx.get((l + ' ' + f, M.norm_city(m)), []) if z.get('state') in ms[m]]) == 1
        return [100 * c[t, 'k'] / c[t, 'n'] for t in (1, 2, 3)] + [100 * sum((c[t, 'k'] for t in (1, 2, 3))) / len(rs)]
    rng = random.Random(1)
    R = []
    for _ in range(20):
        by = collections.defaultdict(list)
        for m, l, f in rows:
            by[m].append((l, f))
        o = []
        for m, v in by.items():
            fs = [f for _, f in v]
            rng.shuffle(fs)
            o += [(m, l, f) for (l, _), f in zip(v, fs)]
        R.append(rate(o))
    print(arm, 'observed', [round(x, 1) for x in rate(rows)], 'shuffled', [round(st.mean(x), 2) for x in zip(*R)], 'gap %.1f to %.1f' % (min((r[0] - r[2] for r in R)), max((r[0] - r[2] for r in R))))
