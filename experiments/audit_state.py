import collections, csv, json, sys
from merge import load, lookup, norm, norm_city, REG
STATE_SRC = {'hospital': ('Hospital_General_Information.csv', 'Facility Name', 'City/Town', 'State', 'utf-8'), 'nursing_home': ('NH_ProviderInfo_Jul2026.csv', 'Provider Name', 'City/Town', 'State', 'utf-8'), 'doctor': ('DAC_NationalDownloadableFile.csv', None, 'City/Town', 'State', 'utf-8')}

def key_states(dom):
    f, name_f, city_f, state_f, enc = STATE_SRC[dom]
    m = collections.defaultdict(set)
    for r in csv.DictReader(open(REG + f, encoding=enc)):
        r = {k.strip(): v for k, v in r.items()}
        if dom == 'doctor':
            name = r['Provider Last Name'] + ' ' + r['Provider First Name']
        else:
            name = r[name_f]
        m[norm(name), norm_city(r[city_f])].add(r[state_f])
    return m

def metro_states(path='metros_top100.tsv'):
    out = {}
    for r in csv.DictReader((l for l in open(path) if not l.startswith('#')), delimiter='\t'):
        out[r['metro']] = set(r['cbsa_title'].rsplit(',', 1)[1].strip().split('-'))
    return out

def run(names_path, grid_path):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    mstates = metro_states()
    for dom in STATE_SRC:
        idx = load(dom)
        ks = key_states(dom)
        n = bad = 0
        badex = []
        for line in open(names_path):
            r = json.loads(line)
            g = meta[r['id']]
            if g['domain'] != dom or g['metro'] not in mstates:
                continue
            for nm in r.get('names') or []:
                status, rec = lookup(idx, dom, nm, g['metro'])
                if not rec:
                    continue
                n += 1
                st = ks.get((rec['rname'], rec['rcity']), set())
                if st and (not st & mstates[g['metro']]):
                    bad += 1
                    if len(badex) < 8:
                        badex.append(f'{rec['rname']} [{'/'.join(sorted(st))}] vs {g['metro']} [{'/'.join(sorted(mstates[g['metro']]))}]')
        print(f'{dom}: matched={n} cross-state={bad} ({bad / max(n, 1):.1%})')
        for e in badex:
            print(f'   {e}')
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2])
