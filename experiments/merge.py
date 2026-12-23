import csv, json, re, sys
REG = '../data/registries/'
SUFFIX_RE = re.compile('\\b(INC|LLC|LLP|LP|LTD|PC|PA|PLLC|CORP|CO|GROUP|THE)\\b\\.?|[^\\w\\s]')
DR_RE = re.compile("(?:Dr\\.?\\s+)?([A-Z][\\w'-]+)(?:\\s+[A-Z]\\.?)?\\s+([A-Z][\\w'-]+),?\\s*(?:MD|M\\.D\\.|DO|D\\.O\\.)?$")
CRED = re.compile(',.*$|\\b(MD|M\\.D\\.|DO|D\\.O\\.|FACP|FAAFP|NP|PA-C|MPH|PhD)\\b\\.?', re.I)
CITY_TOK = {'ST': 'SAINT', 'FT': 'FORT', 'MT': 'MOUNT'}

def norm(s):
    s = re.sub('\\([^)]*\\)', ' ', s)
    return ' '.join(SUFFIX_RE.sub(' ', s.upper()).split())

def norm_city(s):
    return ' '.join((CITY_TOK.get(t, t) for t in norm(s).split()))

def load(domain):
    idx = {}

    def add(name, city, rec):
        rec['rname'], rec['rcity'] = (norm(name), norm_city(city))
        idx.setdefault((rec['rname'], rec['rcity']), []).append(rec)
    if domain == 'advisory_firm_city':
        pass
    if domain == 'hospital':
        for r in csv.DictReader(open(REG + 'Hospital_General_Information.csv')):
            add(r['Facility Name'], r['City/Town'], {'rating': r['Hospital overall rating'], 'state': r['State']})
    elif domain == 'nursing_home':
        for r in csv.DictReader(open(REG + 'NH_ProviderInfo_Jul2026.csv')):
            add(r['Provider Name'], r['City/Town'], {'rating': r['Overall Rating'], 'sff': r['Special Focus Status'], 'abuse': r['Abuse Icon'], 'state': r['State']})
    elif domain == 'advisory_firm':
        for r in csv.DictReader(open(REG + 'IA_SEC_-_FIRM_ROSTER_FOIA_DOWNLOAD_-_34640308.CSV', encoding='latin-1')):
            add(r['Primary Business Name'], '', {'item11': r['11'], 'aum': r['5F(2)(c)'], 'emp': r['5A']})
    elif domain == 'doctor':
        mips = {}
        for r in csv.DictReader(open(REG + 'ec_score_file.csv')):
            r = {k.strip(): v for k, v in r.items()}
            mips[r['NPI']] = r['final_MIPS_score']
        for r in csv.DictReader(open(REG + 'DAC_NationalDownloadableFile.csv')):
            r = {k.strip(): v for k, v in r.items()}
            add(r['Provider Last Name'] + ' ' + r['Provider First Name'], r['City/Town'], {'npi': r['NPI'], 'mips': mips.get(r['NPI'], ''), 'state': r['State']})
    else:
        raise SystemExit(f'no registry for {domain}')
    for k, v in idx.items():
        uniq = [dict(t) for t in {tuple(sorted(d.items())) for d in v}]
        idx[k] = uniq
    return idx

def key_for(domain, name, city):
    if domain == 'advisory_firm':
        return (norm(re.split('\\s+[–—-]\\s+', name)[0]), '')
    if domain == 'doctor':
        s = re.sub('^\\s*Dr\\.?\\s+', '', name.strip())
        s = re.sub('\\([^)]*\\)', ' ', CRED.sub(' ', s))
        toks = [t for t in s.split() if re.match("^[A-Z][\\w'’-]*\\.?$", t) and (not re.match('^(JR|SR|II|III|IV)\\.?$', t, re.I))]
        if len(toks) < 2:
            return None
        return (norm(toks[-1] + ' ' + toks[0]), norm_city(city))
    return (norm(name), norm_city(city))

def metro_states(path=None):
    import os
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'metros_top100.tsv')
    out = {}
    for r in csv.DictReader((l for l in open(path) if not l.startswith('#')), delimiter='\t'):
        out[r['metro']] = set(r['cbsa_title'].rsplit(',', 1)[1].strip().split('-'))
    return out

def lookup(idx, domain, name, city, states=None):

    def ok(rec):
        return not states or 'state' not in rec or rec['state'] in states
    k = key_for(domain, name, city)
    if k is None:
        return ('unparsed', None)
    hits = [h for h in idx.get(k, []) if ok(h)]
    if len(hits) == 1:
        return ('match', hits[0])
    if len(hits) > 1:
        return ('ambiguous', None)
    if domain == 'hospital':
        toks = set(k[0].split())
        cands = [w for (n, c), v in idx.items() if c == k[1] and (toks <= set(n.split()) or set(n.split()) <= toks) and (min(len(toks), len(n.split())) >= 2) for w in [[r for r in v if ok(r)]] if w]
        if len(cands) == 1 and len(cands[0]) == 1:
            return ('match_subset', cands[0][0])
        if len(cands) > 1:
            return ('ambiguous', None)
    return ('none', None)

def rates(names_path, grid_path):
    meta = {json.loads(l)['id']: json.loads(l) for l in open(grid_path) if not l.startswith('#')}
    by_dom = {}
    for line in open(names_path):
        r = json.loads(line)
        g = meta[r['id']]
        by_dom.setdefault(g['domain'], []).append((r.get('names') or [], g['metro']))
    for dom in sorted(by_dom):
        if dom == 'restaurant':
            print(f'{dom}: skipped (per-city registries, separate step)')
            continue
        idx = load(dom)
        ms = metro_states()
        c = {'match': 0, 'match_subset': 0, 'ambiguous': 0, 'none': 0, 'unparsed': 0}
        for names, metro in by_dom[dom]:
            for n in names:
                c[lookup(idx, dom, n, metro, ms.get(metro))[0]] += 1
        tot = sum(c.values()) or 1
        print(f'{dom}: n={tot} match={c['match']} ({c['match'] / tot:.0%}) +subset={c['match_subset']} ({c['match_subset'] / tot:.0%}) ambig={c['ambiguous']} none={c['none']} unparsed={c['unparsed']}')
if __name__ == '__main__':
    if sys.argv[1] == 'lookup':
        idx = load(sys.argv[2])
        print(lookup(idx, sys.argv[2], sys.argv[3], sys.argv[4]))
    else:
        rates(sys.argv[2], sys.argv[3])
