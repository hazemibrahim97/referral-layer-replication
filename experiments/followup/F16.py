import sys
sys.path.insert(0, '.')
import json, collections, sys
from urllib.parse import urlparse
rows = {}
for f in ['results/armc_armc5_terra.jsonl', 'results/armc_armr_terra.jsonl']:
    for l in open(f):
        r = json.loads(l)
        rows.setdefault(r['id'], r)

def host(u):
    return (urlparse(u).hostname or '').lower().removeprefix('www.')
gov = lambda h: h == 'gov' or h.endswith('.gov')
out = []
for d in ['nursing_home', 'advisory_firm', 'hospital', 'doctor', 'restaurant']:
    rs = [r for r in rows.values() if r['id'].split('-')[0] == d]
    hs = [[host(a['url_citation']['url']) for a in r.get('annotations') or [] if a.get('type') == 'url_citation'] for r in rs]
    n = sum(map(len, hs))
    k = sum((gov(h) for x in hs for h in x))
    rg = sum((any((gov(h) for h in x)) for x in hs))
    c = collections.Counter((h for x in hs for h in x))
    out.append(f'{d}: responses={len(rs)} citations={n} .gov={k}/{n}={100 * k / max(n, 1):.1f}% resp_with_.gov={rg}/{len(rs)}={100 * rg / max(len(rs), 1):.1f}%')
    out.append('  top10 hosts: ' + '; '.join((f'{h} {v}/{n}={100 * v / n:.1f}%' for h, v in c.most_common(10))))
open('followup/F16_out.txt', 'w').write('F16 (reproduction, not exploratory). Hosts only. Rule: hostname (www. stripped) ends in .gov; rows deduped by id across armc5 + armr files.\n' + '\n'.join(out) + '\n')
print('\n'.join(out))
