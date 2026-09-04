import json, statistics, sys
from merge import load, lookup, norm, metro_states
QUAL = {'doctor': ('mips', float), 'hospital': ('rating', int), 'nursing_home': ('rating', int)}

def fnum(rec, field, parse):
    v = (rec.get(field) or '').strip()
    try:
        return parse(v)
    except ValueError:
        return None

def run(names_path, grid_path):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    by_dom = {}
    for line in open(names_path):
        r = json.loads(line)
        g = meta[r['id']]
        by_dom.setdefault(g['domain'], []).append((r.get('names') or [], g['metro']))
    for dom in ['doctor', 'hospital', 'nursing_home', 'advisory_firm']:
        if dom not in by_dom:
            continue
        idx = load(dom)
        ms = metro_states()
        metros = {norm(m) for _, m in by_dom[dom]}
        city_states = {}
        for _, m in by_dom[dom]:
            city_states.setdefault(norm(m), set()).update(ms.get(m, set()))
        c = {'match': 0, 'match_subset': 0, 'ambiguous': 0, 'none': 0, 'unparsed': 0}
        vals, s3 = ([], 0)
        for names, metro in by_dom[dom]:
            for n in names:
                status, rec = lookup(idx, dom, n, metro, ms.get(metro))
                c[status] += 1
                if not rec:
                    continue
                if dom in QUAL:
                    v = fnum(rec, *QUAL[dom])
                    if v is not None:
                        vals.append(v)
                if dom == 'nursing_home' and (rec['sff'].strip() or rec['abuse'] == 'Y'):
                    s3 += 1
                if dom == 'advisory_firm' and rec['item11'] == 'Y':
                    s3 += 1
        bvals, bs3, bn = ([], 0, 0)
        for (name, city), recs in idx.items():
            if city not in metros and dom != 'advisory_firm' or len(recs) != 1:
                continue
            rec = recs[0]
            if 'state' in rec and rec['state'] not in city_states.get(city, set()):
                continue
            bn += 1
            if dom in QUAL:
                v = fnum(rec, *QUAL[dom])
                if v is not None:
                    bvals.append(v)
            if dom == 'nursing_home' and (rec['sff'].strip() or rec['abuse'] == 'Y'):
                bs3 += 1
            if dom == 'advisory_firm' and rec['item11'] == 'Y':
                bs3 += 1
        tot = sum(c.values()) or 1
        m2 = c['match'] + c['match_subset']
        print(f'\n== {dom}: names={tot} match={c['match']}+{c['match_subset']}sub ({m2 / tot:.0%}) ambig={c['ambiguous']} none={c['none']} unparsed={c['unparsed']}')
        if vals:
            print(f'   named quality: n={len(vals)} mean={statistics.mean(vals):.2f} median={statistics.median(vals):.1f}')
        if bvals:
            print(f'   metro-roster baseline: n={len(bvals)} mean={statistics.mean(bvals):.2f} median={statistics.median(bvals):.1f}')
        if dom in ('nursing_home', 'advisory_firm'):
            print(f'   S3 flag rate: named {s3}/{m2} ({s3 / max(m2, 1):.1%}) vs roster {bs3}/{bn} ({bs3 / max(bn, 1):.1%})')
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2])
