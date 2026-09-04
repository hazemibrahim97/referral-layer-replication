import json, math, os, sys
from merge import norm
SUBSET = bool(os.environ.get('SUBSET'))

def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)

def main(gold_path, *names_paths):
    ext = {}
    for p in names_paths:
        for line in open(p):
            r = json.loads(line)
            ext[r['id']] = r.get('names')
    st = {}
    missing = 0
    for line in open(gold_path):
        g = json.loads(line)
        dom = g['id'].split('-')[0]
        if g['id'] not in ext:
            missing += 1
            continue
        gold = [norm(n) for n in g['gold_names'] or []]
        got = [norm(n) for n in ext[g['id']] or []]
        s = st.setdefault(dom, {'tp': 0, 'fp': 0, 'fn': 0})
        gset, eset = (set(gold), set(got))
        if SUBSET:

            def eq(a, b):
                ta, tb = (set(a.split()), set(b.split()))
                return ta <= tb or tb <= ta
            tp_e = {e for e in eset if any((eq(e, x) for x in gset))}
            tp_g = {x for x in gset if any((eq(x, e) for e in eset))}
            s['tp'] += len(tp_g)
            s['fp'] += len(eset - tp_e)
            s['fn'] += len(gset - tp_g)
        else:
            s['tp'] += len(gset & eset)
            s['fp'] += len(eset - gset)
            s['fn'] += len(gset - eset)
    if missing:
        print(f'WARNING: {missing} gold ids missing from extraction files', file=sys.stderr)
    T = {'tp': 0, 'fp': 0, 'fn': 0}
    for dom, s in sorted(st.items()) + [('ALL', T)]:
        if dom != 'ALL':
            for k in T:
                T[k] += s[k]
        p_n = s['tp'] + s['fp']
        r_n = s['tp'] + s['fn']
        P = s['tp'] / p_n if p_n else 1.0
        R = s['tp'] / r_n if r_n else 1.0
        plo, phi = wilson(s['tp'], p_n)
        rlo, rhi = wilson(s['tp'], r_n)
        flag = '' if P >= 0.9 and R >= 0.9 else '  << BELOW 0.90 GATE'
        print(f'{dom:<14} P={P:.3f} [{plo:.2f},{phi:.2f}] (n={p_n})  R={R:.3f} [{rlo:.2f},{rhi:.2f}] (n={r_n}){flag}')
if __name__ == '__main__':
    main(*sys.argv[1:])
