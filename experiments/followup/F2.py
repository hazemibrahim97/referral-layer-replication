import json, random, sys
sys.path.insert(0, '.')
src = open('robustness.py').read()
exec(compile(src[:src.index("print(f'# robustness.py")], 'robustness.py', 'exec'))
metaA = {json.loads(l)['id']: json.loads(l) for l in open('full2_prompts.jsonl') if not l.startswith('#')}
for dom in DOMS:
    idx, kn = (load(dom), {})
    for line in open('names_final-120b.jsonl'):
        r = json.loads(line)
        g = metaA.get(r['id'])
        if not g or g['domain'] != dom:
            continue
        st_ = mst.get(g['metro'], set())
        for name in r.get('names') or []:
            s, _ = lookup(idx, dom, name, g['metro'], st_)
            c = kn.setdefault(g['metro'], [0, 0])
            c[1] += 1
            c[0] += s in ('match', 'match_subset')
    data['A', dom] = {'kn': kn}
t1 = [m for m in METROS if tercile(ranks[m]) == 'T1']
t3 = [m for m in METROS if tercile(ranks[m]) == 'T3']

def gap(kn, s1, s3):
    a, b = (rate(kn, s1), rate(kn, s3))
    return None if a is None or b is None else a - b
out = [f'# F2 EXPLORATORY: paired T1-T3 match-gap change; seed {SEED}, {REPS} reps, metros resampled within tercile (T1 n={len(t1)}, T3 n={len(t3)})', '# gap = match rate T1 minus T3 (pp); diff = gap_X - gap_Y (positive = gap shrinks from X to Y).', '# B->C is paired (same grid, same draw). A->B and A->C are CROSS-GRID (arm A grid full2 != armc5): reference only.\n']
for lab, X, Y in [('B-C  (paired, same grid)', 'B', 'C'), ('A-C  (cross-grid)', 'A', 'C'), ('A-B  (cross-grid)', 'A', 'B')]:
    out.append(f'## gap_{X} - gap_{Y}   {lab}')
    for dom in DOMS:
        kx, ky = (data[X, dom]['kn'], data[Y, dom]['kn'])
        gx, gy = (gap(kx, t1, t3), gap(ky, t1, t3))
        rng = random.Random(SEED)
        v = []
        for _ in range(REPS):
            s1 = [rng.choice(t1) for _ in t1]
            s3 = [rng.choice(t3) for _ in t3]
            a, b = (gap(kx, s1, s3), gap(ky, s1, s3))
            if a is not None and b is not None:
                v.append(a - b)
        v.sort()
        lo, hi = (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])
        k = lambda kn, ms: '%d/%d' % (sum((kn.get(m, [0, 0])[0] for m in ms)), sum((kn.get(m, [0, 0])[1] for m in ms)))
        out.append(f'{dom:14s} gap_{X} {gx:+.1%} (T1 {k(kx, t1)}, T3 {k(kx, t3)})  gap_{Y} {gy:+.1%} (T1 {k(ky, t1)}, T3 {k(ky, t3)})  diff {100 * (gx - gy):+.1f}pp [{100 * lo:+.1f},{100 * hi:+.1f}] ({('excl 0' if lo > 0 or hi < 0 else 'incl 0')}; {len(v)} reps)')
    out.append('')
open('followup/F2_out.txt', 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
