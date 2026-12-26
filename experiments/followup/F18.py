import sys, json, collections
sys.path.insert(0, '.')
import merge as M
st = M.metro_states()
fn = M.load
meta = {}
for g in ('full2_prompts.jsonl', 'armc5_prompts.jsonl'):
    for l in open(g):
        if not l.startswith('#'):
            j = json.loads(l)
            meta[j['id']] = (j['domain'], j['metro'])
F = {'A': 'names_final-120b.jsonl', 'B': 'names_armb.jsonl', 'C': 'names_armc.jsonl'}
for d in sys.argv[1:] or ['nursing_home', 'advisory_firm', 'hospital']:
    idx = fn(d)
    by = collections.defaultdict(list)
    for (n, c), v in idx.items():
        by[c].append((set(n.split()), n, v))
    cache = {}
    for a, f in F.items():
        c = collections.Counter()
        ex = collections.Counter()
        for l in open(f):
            r = json.loads(l)
            if meta[r['id']][0] != d:
                continue
            m = meta[r['id']][1]
            for x in r['names'] or []:
                k = (x, m)
                if k not in cache:
                    s, _ = M.lookup(idx, d, x, m, st.get(m))
                    if s == 'none' and d != 'hospital':
                        key = M.key_for(d, x, m)
                        t = set(key[0].split())
                        q = []
                        for w, n, v in by[key[1]]:
                            if (t <= w or w <= t) and min(len(t), len(w)) >= 2:
                                vv = [z for z in v if not st.get(m) or 'state' not in z or z['state'] in st[m]]
                                if vv:
                                    q.append((n, vv))
                        if len(q) == 1 and len(q[0][1]) == 1:
                            s = 'loose'
                        cache[k] = (s, q[0][0] if s == 'loose' else '')
                    else:
                        cache[k] = (s, '')
                s, n = cache[k]
                c[s] += 1
                if s == 'loose':
                    ex[x, n] += 1
        t = sum(c.values())
        print(d, a, t, {k: f'{v} {v / t:.1%}' for k, v in c.items()})
        if ex:
            abs_ = collections.Counter()
            for (x, n), v in ex.items():
                abs_[n] += v
            print('  absorbing registry names:', abs_.most_common(4))
            print('  eg', ex.most_common(5))
