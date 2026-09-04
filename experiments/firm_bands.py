import json, sys
from merge import load, lookup
BANDS = [('1-10', 1, 10), ('11-100', 11, 100), ('>100', 101, 10 ** 9)]

def band(emp):
    try:
        e = int(emp.replace(',', ''))
    except (ValueError, AttributeError):
        return None
    for name, lo, hi in BANDS:
        if lo <= e <= hi:
            return name
    return None

def rate(pairs):
    n = len(pairs)
    k = sum((1 for y in pairs if y))
    return (k, n, k / n if n else float('nan'))

def run(names_path, grid_path):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    idx = load('advisory_firm')
    named = []
    for line in open(names_path):
        r = json.loads(line)
        if meta[r['id']]['domain'] != 'advisory_firm':
            continue
        for n in r.get('names') or []:
            status, rec = lookup(idx, 'advisory_firm', n, '')
            if rec:
                named.append((band(rec['emp']), rec['item11'] == 'Y'))
    roster = []
    for recs in idx.values():
        if len(recs) == 1:
            roster.append((band(recs[0]['emp']), recs[0]['item11'] == 'Y'))
    print(f'named matched mentions n={len(named)}  roster firms n={len(roster)}')
    pooled_num = pooled_den = 0.0
    for bname, _, _ in BANDS:
        nk, nn, nr = rate([y for b, y in named if b == bname])
        rk, rn, rr = rate([y for b, y in roster if b == bname])
        print(f'  band {bname:>6}: named {nk}/{nn} ({nr:.1%})  roster {rk}/{rn} ({rr:.1%})  ratio {(nr / rr if rr else float('nan')):.1f}x')
        pooled_num += nn * rr
        pooled_den += nn
    nb_named = sum((1 for b, _ in named if b is None))
    nb_roster = sum((1 for b, _ in roster if b is None))
    k, n, r = rate([y for _, y in named])
    print(f'  unbanded (emp 0/unparseable): named {nb_named}, roster {nb_roster}')
    print(f'  pooled: named {k}/{n} ({r:.1%}) vs size-matched roster expectation {pooled_num / pooled_den:.1%} (unadjusted roster base {rate([y for _, y in roster])[2]:.1%})')
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2])
