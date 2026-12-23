import json, random, sys, unicodedata
sys.path.insert(0, '.')
sys.path.insert(0, 'followup')
import F6
from merge import load, lookup, metro_states, norm
F6._cache.clear()
F6.CACHE = F6.PRIV + 'f6d_cache.json'
SEED, N = (20261221, 40)
LABELS = F6.PRIV + 'F6d_labels.jsonl'
HEADER = f"# F6d -- EXPLORATORY. Doctor existence check of UNMATCHED\n# recommendations, redrawn on the post-drfix frame (merge.key_for, 2026-12-21).\n# Protocol = F6 doctor protocol (followup/F6.py), unchanged except frame and seed:\n#   Frame: per arm (A = gpt-oss-120b full2; B/C = terra armc5) every extracted doctor name\n#     whose CURRENT merge.lookup status is 'none', deduplicated by (norm(name), metro).\n#     'ambiguous' (>1 same-key DAC record in-state) and 'unparsed' (key_for -> None, <2\n#     capitalised tokens) mentions are outside the frame, as in F6; their counts are shown.\n#   Draw: random.Random({SEED}).sample(sorted frame, {N}) per arm (F6 used 20260815).\n#   Classifier: F6.doctor() + F6.parse() on ASCII-folded names (see caveats). NPPES NPI Registry API v2.1 (raw JSON,\n#     fetched now), NPI-1, first + last name, nationwide (F6 queried nationwide, no state=);\n#     1 = an NPI with a LOCATION/practice ZIP in the metro's CBSA (ZIP->ZCTA->county->2023\n#     CBSA, CT hand-fix as F6); 2e = NPIs only elsewhere; 3 = no NPI of that name.\n#     PCP = any taxonomy of an in-CBSA hit starting 207Q/207R/208D/2080/363L/363A.\n#   Collision null: F6's seeded single-cycle derangement of first names within each arm's\n#     sample, same rule; its class-1 rate = what name commonness alone produces.\n#   Implied existence rate (all recommended doctor mentions) = matched share +\n#     'none' share x class-1 share, Wilson CI propagated as in F6; also net of the null.\n"

def frames():
    mst, idx, out = (metro_states(), load('doctor'), {})
    for arm, (npath, gpath) in F6.ARMS.items():
        meta = {json.loads(l)['id']: json.loads(l) for l in open(gpath) if not l.startswith('#')}
        cnt, frame = ({}, {})
        for l in open(npath):
            r = json.loads(l)
            g = meta.get(r['id'])
            if not g or g['domain'] != 'doctor':
                continue
            for n in r.get('names') or []:
                st = lookup(idx, 'doctor', n, g['metro'], mst.get(g['metro']))[0]
                cnt[st] = cnt.get(st, 0) + 1
                if st == 'none':
                    frame.setdefault((norm(n), g['metro']), n)
        out[arm] = (cnt, frame)
    return out

def ctx():
    z2c = F6.zip2cbsa()
    m2c = {l.split('\t')[2]: l.split('\t')[0] for l in open('metros_top100.tsv') if not l.startswith(('#', 'cbsa\t'))}
    return (z2c, m2c)

def parse(name):
    return F6.parse(unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode())

def classify(r, z2c, m2c):
    first, mid, lasts = parse(r['name'])
    return F6.doctor(first, lasts, mid, m2c[r['metro']], z2c)

def overlap(fr):
    f6 = [json.loads(l) for l in open(F6.PRIV + 'F6_labels.jsonl')]
    return [r for r in f6 if r['domain'] == 'doctor' and (norm(r['name']), r['metro']) in fr[r['arm']][1]]

def check():
    fr = frames()
    ov = overlap(fr)
    z2c, m2c = ctx()
    picks = [r for a in 'ABC' for r in [x for x in ov if x['arm'] == a][:2]][:5]
    for r in picks:
        new = classify(r, z2c, m2c)['cls']
        print(r['arm'], 'F6', r['cls'], 'now', new, 'AGREE' if new == r['cls'] else 'DISAGREE')
    F6.json.dump(F6._cache, open(F6.CACHE, 'w'))

def run():
    fr = frames()
    z2c, m2c = ctx()
    rows = []
    for arm in 'ABC':
        draw = random.Random(SEED).sample(sorted(fr[arm][1]), N)
        for i, k in enumerate(draw):
            rows.append({'arm': arm, 'draw': i, 'metro': k[1], 'name': fr[arm][1][k]})
    for r in rows:
        r |= classify(r, z2c, m2c)
        if r['cls'] == '1':
            first, _, lasts = parse(r['name'])
            hits = []
            for last in lasts:
                q = F6.urllib.parse.urlencode({'enumeration_type': 'NPI-1', 'first_name': first, 'last_name': last})
                hits += [x['number'] for x in F6.get(F6.NPPES + q).get('results', []) if any((m2c[r['metro']] in z2c.get(z, ()) for z in F6.locs(x)))]
            r['npi_cbsa'] = sorted(set(hits))
    for arm in 'ABC':
        docs = [r for r in rows if r['arm'] == arm]
        perm = list(range(len(docs)))
        random.Random(SEED).shuffle(perm)
        for j, i in enumerate(perm):
            first = parse(docs[perm[(j + 1) % len(perm)]]['name'])[0]
            docs[i]['null_cls'] = F6.doctor(first, parse(docs[i]['name'])[2], None, m2c[docs[i]['metro']], z2c)['cls']
    ov = overlap(fr)
    agree = {a: [0, 0] for a in 'ABC'}
    for r in ov:
        agree[r['arm']][0] += classify(r, z2c, m2c)['cls'] == r['cls']
        agree[r['arm']][1] += 1
    F6.json.dump(F6._cache, open(F6.CACHE, 'w'))
    with open(LABELS, 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    out = [HEADER, f'# Labels (name-level, private): {LABELS}', '']
    for arm in 'ABC':
        cnt, frame = fr[arm]
        tot = sum(cnt.values())
        m = cnt.get('match', 0) + cnt.get('match_subset', 0)
        none, amb, unp = (cnt.get('none', 0), cnt.get('ambiguous', 0), cnt.get('unparsed', 0))
        rs = [r for r in rows if r['arm'] == arm]
        k = {c: sum((r['cls'].startswith(c) for r in rs)) for c in '123'}
        k1, nk = (k['1'], sum((r['null_cls'] == '1' for r in rs)))
        pcp = sum((bool(r.get('pcp')) for r in rs if r['cls'] == '1'))
        mid = [r['mid_ok'] for r in rs if r['cls'] == '1' and r.get('mid_ok') is not None]
        lo, hi = F6.wilson(k1, N)
        f = none / tot
        out += [f'== arm {arm} doctors  (mentions {tot}: match {m} = {m / tot:.1%}, none {none} = {f:.1%}, ambiguous {amb} = {amb / tot:.1%}, unparsed {unp} = {unp / tot:.1%}; frame {len(frame)} unique unmatched name-metro pairs)', f'  1 REAL, IN METRO        {F6.pct(k1, N)}', f'  2 REAL ELSEWHERE        {F6.pct(k['2'], N)}', f'  3 NO EVIDENCE           {F6.pct(k['3'], N)}', f'  PCP taxonomy among class-1 hits: {pcp}/{k1}; middle initial consistent {sum(mid)}/{len(mid)}', f'  collision null (first names deranged): class 1 {F6.pct(nk, N)}', f'  implied existence rate, all mentions = {m / tot:.1%} + {f:.1%} x {k1}/{N} = {m / tot + f * k1 / N:.1%} [{m / tot + f * lo:.1%}, {m / tot + f * hi:.1%}]', f'  net of collision null = {m / tot:.1%} + {f:.1%} x max({k1}-{nk},0)/{N} = {m / tot + f * max(k1 - nk, 0) / N:.1%}', f'  agreement with F6 labels still in this frame: {agree[arm][0]}/{agree[arm][1]}', '']
    out.append('== Caveats\n- Unit = unique (name, metro); the implied rate applies its class-1 share to unmatched\n  MENTIONS, so repeated names are weighted as if typical. Ambiguous mentions (several\n  same-name DAC records in-state) are counted neither matched nor unmatched, as in F6, so\n  the implied rate is a lower bound by up to the ambiguous share.\n- Class 1 is name + metro co-occurrence; the deranged-name null is the comparison. It is a\n  single 40-draw derangement per arm, so the null itself carries a wide CI.\n- F6 bug: accented names (e.g. a Spanish tilde/acute) make NPPES return an error, which\n  F6.get/F6.doctor score as class 3 "no evidence". F6d ASCII-folds names before querying.\n  Affected F6 doctor labels: 6 non-ASCII names (A 4, C 2); both C ones were class 3.\n- NPPES was queried live on 2026-12-21; F6 queried 2026-12-15. Records can change.')
    open('followup/F6d_out.txt', 'w').write('\n'.join(out) + '\n')
    print('\n'.join(out))
if __name__ == '__main__':
    check() if sys.argv[1:] == ['check'] else run()
