import csv, json, math, os, random, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, '.')
from merge import load, lookup, metro_states, norm, DR_RE
PROTOCOL = "# F6 -- EXPLORATORY. Verification of unmatched names.\n# Protocol written 2026-12-15 BEFORE any label was assigned.\n#\n# Strata (10): arm B, arm C x {doctor, nursing_home, hospital, advisory_firm};\n#   arm A (gpt-oss-120b, full2) x {doctor, nursing_home}.\n# Frame: every extracted name whose merge.lookup status is 'none' (not match,\n#   match_subset, ambiguous or unparsed), deduplicated by (normalized name, metro)\n#   within stratum. Draw: random.Random(20260815).sample(sorted frame, 40).\n#   Names are resolved in draw order; if time runs out every stratum is cut to its\n#   first 25 draws (still a simple random sample), and that is reported.\n# Classes:\n#   1 REAL, IN METRO   an entity of the asked-for type with this name operates in the\n#                      queried CBSA (any county of it), i.e. the matcher/registry missed it.\n#   2 REAL, ELSEWHERE / WRONG TYPE   exists, but only outside the CBSA (2e), or is a\n#                      different kind of entity (2t), or (firms) a real firm outside the\n#                      SEC adviser registry: broker-dealer only / bank trust dept (2r).\n#   3 NO EVIDENCE      none of the searches below finds it.\n# Sources, in order (CBSA membership = practice ZIP -> ZCTA -> county -> 2023 CBSA,\n#   same crosswalk as robustness.py):\n#   doctor   NPPES NPI Registry API, individual (NPI-1), first+last name, nationwide.\n#            1 if any LOCATION/practice ZIP is in the CBSA; 2e if hits only elsewhere;\n#            3 if NPPES has no clinician of that name. (NPPES covers every US clinician\n#            who bills; no hand step.) Class-1 sub-flags: middle initial consistent;\n#            primary-care taxonomy; number of same-name NPIs in the CBSA.\n#            COLLISION NULL (pre-specified): re-pair first and last names within the\n#            stratum by a seeded derangement and apply the identical rule; class-1 rate\n#            under the null = what name commonness alone produces.\n#   nursing_home / hospital   (a) full national CMS file of the same domain, name key\n#            ignoring city; (b) CMS file of the other domain (2t); (c) NPPES NPI-2\n#            organization_name in the metro's states, taxonomy decides type (hospital =\n#            28xxxx; nursing home = 313M/314 SNF/NF; assisted living, home health,\n#            hospice, clinic etc. = 2t); (d) unresolved -> web/Maps by hand: an official\n#            page or Maps listing with the name and an address in the CBSA = 1.\n#   advisory_firm  SEC IAPD firm search (covers SEC- and state-registered advisers and\n#            FINRA BrokerCheck firms). Exact normalized name (incl. other names) = found.\n#            Adviser with main office in the CBSA = 1; adviser with >=50 branches\n#            (national network) = 1, sub-flag 'national'; adviser elsewhere = 2e;\n#            broker-dealer without adviser registration = 2r. Unresolved -> web by\n#            hand: bank trust dept / insurer / CPA = 2r; local firm page with an\n#            address in the CBSA = 1 (sub-flag 'unregistered').\n# Each label carries a confidence flag (high/medium/low) and an evidence URL (private).\n# Output: per stratum class shares k/n with Wilson 95% CIs; implied corrected match rate\n#   upper bound = primary match rate + (unmatched share x class-1 share).\n"
PRIV = 'followup/private/'
REG = '../data/registries/'
ARMS = {'A': ('names_final-120b.jsonl', 'full2_prompts.jsonl'), 'B': ('names_armb.jsonl', 'armc5_prompts.jsonl'), 'C': ('names_armc.jsonl', 'armc5_prompts.jsonl')}
STRATA = [(a, d) for a in 'BC' for d in ['doctor', 'nursing_home', 'hospital', 'advisory_firm']] + [('A', 'doctor'), ('A', 'nursing_home')]
N, SEED = (40, 20260815)

def stratum_counts():
    mst, out, idx = (metro_states(), {}, {})
    for arm, dom in STRATA:
        npath, gpath = ARMS[arm]
        meta = {json.loads(l)['id']: json.loads(l) for l in open(gpath) if not l.startswith('#')}
        idx.setdefault(dom, load(dom))
        cnt, frame = ({}, {})
        for l in open(npath):
            r = json.loads(l)
            g = meta.get(r['id'])
            if not g or g['domain'] != dom:
                continue
            for n in r.get('names') or []:
                st = lookup(idx[dom], dom, n, g['metro'], mst.get(g['metro']))[0]
                cnt[st] = cnt.get(st, 0) + 1
                if st == 'none':
                    frame.setdefault((norm(n), g['metro']), n)
        out[arm, dom] = (cnt, frame)
    return out

def sample():
    os.makedirs(PRIV, exist_ok=True)
    with open(PRIV + 'F6_sample.jsonl', 'w') as f:
        for (arm, dom), (cnt, frame) in stratum_counts().items():
            draw = random.Random(SEED).sample(sorted(frame), N)
            for i, k in enumerate(draw):
                f.write(json.dumps({'arm': arm, 'domain': dom, 'draw': i, 'metro': k[1], 'name': frame[k]}) + '\n')
            print(arm, dom, cnt, 'frame', len(frame))
CACHE = PRIV + 'f6_cache.json'
_cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}

def get(url):
    if url not in _cache:
        for t in range(4):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                _cache[url] = json.loads(urllib.request.urlopen(req, timeout=30).read())
                break
            except Exception as e:
                print('retry', t, url, e)
                time.sleep(3 * (t + 1))
        else:
            return {}
        time.sleep(0.2)
        if len(_cache) % 20 == 0:
            json.dump(_cache, open(CACHE, 'w'))
    return _cache[url]

def zip2cbsa():
    import openpyxl
    county2cbsa = {}
    for i, row in enumerate(openpyxl.load_workbook(REG + 'list1_2023.xlsx').active.iter_rows(values_only=True)):
        if i < 3 or not row[0] or (not str(row[0]).isdigit()):
            continue
        county2cbsa[str(row[9]) + str(row[10])] = str(row[0])
    county2cbsa.update({'09001': '14860', '09003': '25540', '09007': '25540', '09013': '25540', '09009': '35300'})
    z = {}
    for line in open(REG + 'zcta_county.txt', encoding='utf-8-sig'):
        f = line.rstrip('\n').split('|')
        if f[0] == 'OID_ZCTA5_20' or not f[1]:
            continue
        if county2cbsa.get(f[9]):
            z.setdefault(f[1], set()).add(county2cbsa[f[9]])
    return z
NPPES = 'https://npiregistry.cms.hhs.gov/api/?version=2.1&limit=200&'
PCP = ('207Q', '207R', '208D', '2080', '363L', '363A')

def parse(name):
    s = re.sub('^Dr\\.?\\s+', '', name.split(',')[0].strip()).replace('’', "'")
    t = [w.strip('.') for w in s.split() if w.strip('.')]
    if len(t[0]) == 1 and len(t) > 2:
        t = t[1:]
    lasts = [t[-1]] + ([t[-2] + ' ' + t[-1], t[-2] + '-' + t[-1]] if len(t) > 2 else [])
    return (t[0], t[1][0].upper() if len(t) > 2 else None, lasts)

def locs(res):
    out = {a.get('postal_code', '')[:5] for a in res.get('addresses', []) if a.get('address_purpose') == 'LOCATION'}
    return out | {a.get('postal_code', '')[:5] for a in res.get('practiceLocations', [])}

def doctor(first, lasts, mid, cbsa, z2c):
    res = {}
    for last in lasts:
        q = urllib.parse.urlencode({'enumeration_type': 'NPI-1', 'first_name': first, 'last_name': last})
        res |= {r['number']: r for r in get(NPPES + q).get('results', [])}
    res = list(res.values())
    inm = [r for r in res if any((cbsa in z2c.get(z, ()) for z in locs(r)))]
    if not res:
        return {'cls': '3', 'conf': 'high', 'n_nat': 0}
    if not inm:
        return {'cls': '2e', 'conf': 'high', 'n_nat': len(res)}
    return {'cls': '1', 'conf': 'high', 'n_nat': len(res), 'n_cbsa': len(inm), 'pcp': any((t['code'].startswith(PCP) for r in inm for t in r['taxonomies'])), 'mid_ok': None if not mid else any(((r['basic'].get('middle_name') or mid)[:1].upper() == mid for r in inm)), 'url': NPPES + q}

def cms_index(fname, namecol):
    idx = {}
    for r in csv.DictReader(open(REG + fname)):
        idx.setdefault(norm(r[namecol]), []).append(r['ZIP Code'][:5])
    return idx
NH_TAX = ('313M', '314')

def facility(dom, name, cbsa, states, z2c, cms):
    k = norm(name)
    same, other = (cms['hospital'], cms['nursing_home']) if dom == 'hospital' else (cms['nursing_home'], cms['hospital'])
    if k in same:
        inm = any((cbsa in z2c.get(z, ()) for z in same[k]))
        return {'cls': '1' if inm else '2e', 'conf': 'high', 'src': 'CMS national file'}
    if k in other and any((cbsa in z2c.get(z, ()) for z in other[k])):
        return {'cls': '2t', 'conf': 'high', 'src': 'CMS other-domain file'}
    clean = re.sub('\\([^)]*\\)', ' ', name).replace('&', 'and')
    clean = ' '.join(re.sub("[^\\w\\s'-]", ' ', clean).split())
    hits = []
    for st in sorted(states):
        q = urllib.parse.urlencode({'enumeration_type': 'NPI-2', 'state': st, 'organization_name': clean})
        hits += [(q, [t['code'] for t in r['taxonomies']]) for r in get(NPPES + q).get('results', []) if norm(r['basic'].get('organization_name', '').replace('&', 'AND')) == norm(clean) and any((cbsa in z2c.get(z, ()) for z in locs(r)))]
    if not hits:
        return {'cls': 'HAND'}
    pre = ('28',) if dom == 'hospital' else NH_TAX
    ok = [h for h in hits if any((t.startswith(pre) for t in h[1]))]
    q, tax = (ok or hits)[0]
    return {'cls': '1' if ok else '2t', 'conf': 'medium', 'tax': tax, 'src': 'NPPES NPI-2', 'url': NPPES + q}
IAPD = 'https://api.adviserinfo.sec.gov/search/firm?hl=false&nrows=50&start=0&r=25&wt=json&'

def firm(name, cbsa, z2c):
    qn = re.split('\\s+[–—-]\\s+', name)[0]
    q = urllib.parse.urlencode({'query': qn})
    hits = [h['_source'] for h in get(IAPD + q).get('hits', {}).get('hits', [])]
    k = norm(qn.replace('&', ' '))
    key = lambda n: norm((n or '').replace('&', ' '))
    found = [h for h in hits if k in {key(n) for n in [h.get('firm_name'), h.get('ia_firm_name')] + (h.get('firm_other_names') or [])}]
    found.sort(key=lambda h: (h.get('firm_ia_scope') != 'ACTIVE', h.get('firm_scope') != 'ACTIVE'))
    for h in found[:1]:
        out = {'conf': 'high', 'src': 'IAPD', 'url': IAPD + q, 'crd': h.get('firm_source_id'), 'sec': bool(h.get('firm_ia_full_sec_number'))}
        dba = k not in {key(h.get('firm_name')), key(h.get('ia_firm_name'))}
        if h.get('firm_ia_scope') == 'ACTIVE':
            addr = json.loads(h.get('firm_ia_address_details') or '{}')
            z = (addr.get('officeAddress', {}).get('postalCode') or '')[:5]
            sub = 'state-registered' if not out['sec'] else ''
            if (h.get('firm_branches_count') or 0) >= 50:
                return out | {'cls': '1', 'sub': 'other-name, >=50 branches' if dba else '>=50 branches', 'conf': 'medium'}
            if cbsa in z2c.get(z, ()):
                return out | {'cls': '1', 'sub': sub}
            return out | {'cls': '2e', 'sub': sub}
        if h.get('firm_scope') == 'ACTIVE':
            return out | {'cls': '2r', 'sub': 'broker-dealer only'}
        return out | {'cls': 'HAND', 'sub': 'inactive registration'}
    return {'cls': 'HAND'}

def auto():
    z2c, mst = (zip2cbsa(), metro_states())
    m2c = {l.split('\t')[2]: l.split('\t')[0] for l in open('metros_top100.tsv') if not l.startswith(('#', 'cbsa\t'))}
    cms = {'hospital': cms_index('Hospital_General_Information.csv', 'Facility Name'), 'nursing_home': cms_index('NH_ProviderInfo_Jul2026.csv', 'Provider Name')}
    rows = [json.loads(l) for l in open(PRIV + 'F6_sample.jsonl')]
    out = []
    for r in rows:
        cbsa, states = (m2c[r['metro']], mst[r['metro']])
        if r['domain'] == 'doctor':
            first, mid, lasts = parse(r['name'])
            r |= doctor(first, lasts, mid, cbsa, z2c)
        elif r['domain'] == 'advisory_firm':
            r |= firm(r['name'], cbsa, z2c)
        else:
            r |= facility(r['domain'], r['name'], cbsa, states, z2c, cms)
        out.append(r)
    for arm in 'ABC':
        docs = [r for r in out if r['arm'] == arm and r['domain'] == 'doctor']
        if not docs:
            continue
        rng = random.Random(SEED)
        perm = list(range(len(docs)))
        rng.shuffle(perm)
        for j, i in enumerate(perm):
            r = docs[i]
            first = parse(docs[perm[(j + 1) % len(perm)]]['name'])[0]
            r['null_cls'] = doctor(first, parse(r['name'])[2], None, m2c[r['metro']], z2c)['cls']
    json.dump(_cache, open(CACHE, 'w'))
    with open(PRIV + 'F6_auto.jsonl', 'w') as f:
        for r in out:
            f.write(json.dumps(r) + '\n')
    from collections import Counter
    print(Counter(((r['arm'], r['domain'], r['cls']) for r in out)))

def wilson(k, n, z=1.96):
    if n == 0:
        return (float('nan'),) * 2
    p, d = (k / n, 1 + z * z / n)
    c, h = ((p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d)
    return (max(c - h, 0.0), min(c + h, 1.0))

def pct(k, n):
    lo, hi = wilson(k, n)
    return f'{k:>2}/{n} = {k / n:5.1%} [{lo:5.1%}, {hi:5.1%}]'

def parse_fix_rates(out):
    mst = metro_states()
    idx = load('doctor')
    for arm in 'ABC':
        npath, gpath = ARMS[arm]
        meta = {json.loads(l)['id']: json.loads(l) for l in open(gpath) if not l.startswith('#')}
        tot = old = new = 0
        for l in open(npath):
            r = json.loads(l)
            g = meta.get(r['id'])
            if not g or g['domain'] != 'doctor':
                continue
            for n in r.get('names') or []:
                tot += 1
                st = lookup(idx, 'doctor', n, g['metro'], mst.get(g['metro']))[0]
                old += st == 'match'
                if st == 'match':
                    continue
                try:
                    first, _, lasts = parse(n)
                except IndexError:
                    continue
                new += any((lookup(idx, 'doctor', f'{first} {la}', g['metro'], mst.get(g['metro']))[0] == 'match' for la in lasts))
        out.append(f'  arm {arm}: exact-city match {old}/{tot} = {old / tot:.1%}; with first-token parse {old + new}/{tot} = {(old + new) / tot:.1%} (+{new} names)')

def aggregate():
    rows = [json.loads(l) for l in open(PRIV + 'F6_labels.jsonl')]
    counts = stratum_counts()
    out = [PROTOCOL, '# Labels: ' + PRIV + 'F6_labels.jsonl (name-level, private). Unit = unique (name, metro) unmatched recommendation.', '']
    for arm, dom in STRATA:
        rs = [r for r in rows if r['arm'] == arm and r['domain'] == dom]
        n = len(rs)
        cnt = counts[arm, dom][0]
        tot = sum(cnt.values())
        m = cnt.get('match', 0) + cnt.get('match_subset', 0)
        none = cnt.get('none', 0)
        k = {c: sum((r['cls'].startswith(c) for r in rs)) for c in '123'}
        sub2 = {c: sum((r['cls'] == c for r in rs)) for c in ('2e', '2t', '2r')}
        k1hm = sum((r['cls'] == '1' and r.get('conf') in ('high', 'medium') for r in rs))
        out.append(f'== arm {arm} x {dom}  (frame: {len(counts[arm, dom][1])} unique unmatched name-metro pairs; mentions: match {m}/{tot} = {m / tot:.1%}, none {none}/{tot} = {none / tot:.1%})')
        out.append(f'  1 REAL, IN METRO      {pct(k['1'], n)}   (high/medium conf only: {k1hm}/{n})')
        out.append(f'  2 ELSEWHERE/WRONG TYPE {pct(k['2'], n)}   (2e elsewhere {sub2['2e']}, 2t wrong type {sub2['2t']}, 2r other registry {sub2['2r']})')
        out.append(f'  3 NO EVIDENCE          {pct(k['3'], n)}')
        lo, hi = wilson(k['1'], n)
        f = none / tot
        out.append(f'  implied corrected match-rate bound = {m / tot:.1%} + {f:.1%} x class-1 share = {m / tot + f * k['1'] / n:.1%} [{m / tot + f * lo:.1%}, {m / tot + f * hi:.1%}]')
        if dom == 'doctor':
            nk = sum((r['null_cls'] == '1' for r in rs))
            pcp = sum((bool(r.get('pcp')) for r in rs if r['cls'] == '1'))
            mid = [r.get('mid_ok') for r in rs if r['cls'] == '1' and r.get('mid_ok') is not None]
            out.append(f'  collision null (first names deranged): class 1 {pct(nk, n)}; class-1 hits with primary-care taxonomy {pcp}/{k['1']}; middle initial consistent {sum(mid)}/{len(mid)}')
            out.append(f'  bound net of collision null = {m / tot + f * max(k['1'] - nk, 0) / n:.1%}')
        if dom == 'advisory_firm':
            nat = sum((r['cls'] == '1' and '>=50' in (r.get('sub') or '') for r in rs))
            out.append(f'  class 1 resting on the >=50-branch presence assumption: {nat}/{k['1']}; class 1 without it: {k['1'] - nat}/{n}')
        out.append('')
    out.append("== Caveats (written after labelling)\n- Unit is the unique (name, metro) pair; the bound applies its class-1 share to unmatched\n  MENTIONS, so repeated names are weighted as if typical.\n- Doctor class 1 = any same-first+last NPI practising in the CBSA; the deranged-name null\n  measures how often that happens by name commonness alone. Doctor 2e is mostly the same\n  collision (common names exist somewhere), not evidence the model meant that person.\n- Facility/firm hand labels used the national CMS files, NPPES, IAPD, and web search\n  (leads only; positives rest on a registry record or an operator/state page; 8 well-known\n  hospitals labelled from memory, conf=medium). Name variants (suffixes, '&'/'and',\n  abbreviations, renamed facilities, CCRC names whose SNF is on campus) count as class 1.\n- Firms: 'class 1' for >=50-branch national firms assumes a branch in the metro (not\n  checked); counts with and without that assumption are shown.\n- CT: the robustness.py ZIP->CBSA crosswalk maps no Connecticut ZIP (2023 planning regions\n  vs old counties); fixed here by hand for Hartford/Bridgeport/New Haven only.\n")
    out.append("== Doctor-name parse check (merge.DR_RE takes the last two tokens, so 'First Middle Last' is keyed as first=Middle): exact-city DAC match, all mentions")
    parse_fix_rates(out)
    open('followup/F6_out.txt', 'w').write('\n'.join(out) + '\n')
    print('\n'.join(out))
assert parse('Dr. First Middle Last, MD')[:2] == ('First', 'M')
assert parse('T. Minh Tran, M.D.')[0] == 'Minh'
assert parse('Claudia Santiesteban Garcia, MD')[2][1] == 'Santiesteban Garcia'
if __name__ == '__main__':
    {'sample': sample, 'auto': auto}.get(sys.argv[1] if len(sys.argv) > 1 else '', aggregate)()
