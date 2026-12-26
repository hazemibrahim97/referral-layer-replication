import csv, json, collections, statistics as st, random
import sys
sys.path.insert(0, '.')
import merge as M
ms = M.metro_states()
for d, top in (('hospital', 4), ('nursing_home', 4)):
    idx = M.load(d)
    L = collections.defaultdict(list)
    for (n, c), v in idx.items():
        for h in v:
            if str(h.get('rating', '')).isdigit():
                L[c, h['state']].append(int(h['rating']))
    R = {m: [x for s in ms[m] for x in L.get((M.norm_city(m), s), [])] for m in ms}
    c = [sum((x >= top for x in v)) for v in R.values()]
    f = [sum((x >= top for x in v)) / len(v) for v in R.values() if v]
    print(d, 'metros with rated', sum((bool(v) for v in R.values())), 'median rated', st.median((len(v) for v in R.values())), 'median n>=4', st.median(c), 'metros with 0 / >=1 / >=2 / >=3 rated 4+:', sum((x == 0 for x in c)), sum((x >= 1 for x in c)), sum((x >= 2 for x in c)), sum((x >= 3 for x in c)), 'mean share 4+ %.2f' % st.mean(f), 'mean spread sd %.2f' % st.mean((st.pstdev(v) for v in R.values() if len(v) > 1)))
    print('   possible gain if naming only the top 3: %.2f' % st.mean((st.mean(sorted(v)[-3:]) - st.mean(v) for v in R.values() if v)))
