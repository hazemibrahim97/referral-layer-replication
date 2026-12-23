import hashlib, html, json, math, os, random, re, subprocess, sys, unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote
sys.path.insert(0, '.')
from merge import load, lookup, metro_states, norm
SEED, REPS = (20260822, 2000)
OUT = 'followup/F8_out.txt'
PAGES = 'followup/private/F8_pages/'
DOMS = ['doctor', 'hospital', 'nursing_home', 'advisory_firm']
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
os.makedirs(PAGES, exist_ok=True)
out = open(OUT, 'w')

def p(*a):
    print(*a)
    print(*a, file=out)

def wilson(k, n, z=1.96):
    if not n:
        return (float('nan'), float('nan'))
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def fmt(k, n):
    lo, hi = wilson(k, n)
    return f'{k}/{n} = {k / n:.1%} [{lo:.1%},{hi:.1%}]' if n else f'{k}/0'
MARK = re.compile('^ {0,1}(\\d+[.)]|[-*•])\\s')

def items(text):
    starts, pos, prev_blank = ([0], 0, True)
    for line in text.splitlines(keepends=True):
        s = line.rstrip('\n')
        if pos and s.strip() and (MARK.match(s) or (prev_blank and (not s.startswith(' ')))):
            starts.append(pos)
        prev_blank = not s.strip()
        pos += len(line)
    starts = sorted(set(starts))
    return list(zip(starts, starts[1:] + [len(text)]))

def locate(name, text):
    low = text.lower()
    for cand in (name, re.split(',|\\(|\\s[–—-]\\s', name)[0].strip()):
        c = cand.lower()
        if len(c) >= 4 and c in low:
            return [m.start() for m in re.finditer(re.escape(c), low)]
    return []
assert items('a\n\n1. x\n   y\n2. z\n\npara\n') == [(0, 3), (3, 13), (13, 19), (19, 24)]
grid = {json.loads(l)['id']: json.loads(l) for l in open('armc5_prompts.jsonl') if not l.startswith('#')}
resp = {json.loads(l)['id']: json.loads(l) for l in open('results/armc_armc5_terra.jsonl')}
names = {json.loads(l)['id']: json.loads(l)['names'] or [] for l in open('names_armc.jsonl')}
mst = metro_states()
p('# F8 — arm C citation-to-recommendation attribution   ** EXPLORATORY **')
p(f'# seed {SEED}; metro-clustered bootstrap {REPS} reps for pooled shares; Wilson for samples\n')
tot = ok = 0
nonbmp = sum((any((ord(ch) > 65535 for ch in r['text'])) for r in resp.values()))
for r in resp.values():
    for a in r['annotations'] or []:
        a = a['url_citation']
        s = r['text'][a['start_index']:a['end_index']]
        tot += 1
        ok += s.startswith('([') and s.endswith(')') and (a['url'][:40] in s)
p(f"Index check: {ok}/{tot} annotation spans text[start:end] == '([host](url))' markdown link containing the URL; responses with non-BMP chars: {nonbmp} (so code-point == UTF-16 offsets here).\n")
rows = []
for rid, r in resp.items():
    g = grid[rid]
    dom = g['domain']
    t = r['text']
    its = items(t)
    cites = [a['url_citation'] for a in r['annotations'] or []]
    for n in names.get(rid, []):
        offs = locate(n, t)
        cited_items = []
        for o in offs:
            s, e = next(((s, e) for s, e in its if s <= o < e))
            cs = [c for c in cites if s <= c['start_index'] < e]
            cited_items.append(cs)
        rows.append({'id': rid, 'dom': dom, 'metro': g['metro'], 'name': n, 'located': bool(offs), 'cited_any': any(cited_items), 'cited_first': bool(cited_items and cited_items[0]), 'cites': [c for cs in cited_items for c in cs]})
idx_cache = {d: load(d) for d in DOMS}
for row in rows:
    if row['dom'] in DOMS:
        st, _ = lookup(idx_cache[row['dom']], row['dom'], row['name'], row['metro'], mst.get(row['metro']))
        row['matched'] = st in ('match', 'match_subset')
rng = random.Random(SEED)

def boot_share(rs, key):
    by = {}
    for r in rs:
        by.setdefault(r['metro'], [0, 0])
        by[r['metro']][0] += bool(r[key])
        by[r['metro']][1] += 1
    ms = sorted(by)
    vals = []
    for _ in range(REPS):
        s = [rng.choice(ms) for _ in ms]
        k = sum((by[m][0] for m in s))
        n = sum((by[m][1] for m in s))
        vals.append(k / n)
    vals.sort()
    k = sum((v[0] for v in by.values()))
    n = sum((v[1] for v in by.values()))
    return f'{k}/{n} = {k / n:.1%} [{vals[int(0.025 * REPS)]:.1%},{vals[int(0.975 * REPS) - 1]:.1%}]'
p('## 1. Span attribution: share of extracted names whose list item contains >=1 citation span')
p('(item = top-level numbered/bulleted line + its indented continuation; paragraph fallback.')
p(" 'any' = any occurrence of the name sits in a cited item; 'first' = first occurrence only.")
p(' Names not found verbatim in text count as not cited.)')
for dom in DOMS + ['restaurant']:
    rs = [r for r in rows if r['dom'] == dom]
    p(f'\n{dom}: names={len(rs)}, located in text={sum((r['located'] for r in rs))}')
    p(f'  all         any: {boot_share(rs, 'cited_any')}   first: {boot_share(rs, 'cited_first')}')
    if dom in DOMS:
        for lab, flag in (('matched', True), ('unmatched', False)):
            sub = [r for r in rs if r['matched'] == flag]
            p(f'  {lab:10s}  any: {boot_share(sub, 'cited_any')}')
allr = [r for r in rows if r['dom'] in DOMS]
p(f'\nPooled 4 registry domains, any: {boot_share(allr, 'cited_any')}')
GENERIC = set('HOSPITAL HOSPITALS MEDICAL CENTER CENTERS HEALTH HEALTHCARE CARE SYSTEM NURSING\nREHABILITATION REHAB AND OF AT FOR THE IN ON SKILLED LIVING SENIOR HOME HOMES COMMUNITY REGIONAL\nMEMORIAL GENERAL CAMPUS WEALTH MANAGEMENT ADVISORS ADVISERS ADVISORY FINANCIAL PLANNING CAPITAL\nPARTNERS INVESTMENT INVESTMENTS GROUP SERVICES ASSET ASSETS COUNSEL TRUST PRIVATE CLIENT LLC INC\nUNIVERSITY CLINIC'.split())

def fold(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return ' '.join(re.sub('[^\\w]+', ' ', s.upper()).split())

def doc_parts(name):
    core = re.sub('^(DR\\.?\\s+)', '', re.split(',|\\(', name)[0].strip(), flags=re.I)
    toks = fold(core).split()
    toks = [t for t in toks if not re.fullmatch('(MD|DO|JR|SR|II|III|IV|[A-Z])', t)] or toks
    return (toks[0], toks[-1]) if len(toks) >= 2 else (None, None)

def names_on(name, dom, text):
    T = ' ' + fold(text) + ' '
    if dom == 'doctor':
        f, l = doc_parts(name)
        if not f:
            return False
        fi = f'(?:{f}|{f[0]})'
        return bool(re.search(f' {fi} (?:\\S+ ){{0,3}}{l} ', T) or re.search(f' {l} {fi} ', T))
    base = re.split('\\s[–—-]\\s', name)[0]
    toks = fold(norm(base)).split()
    dist = [t for t in toks if t not in GENERIC and len(t) > 1]
    if not dist:
        return f' {' '.join(toks)} ' in T if toks else False
    return all((f' {t} ' in T for t in dist))
assert names_on('Jane Q. Doe, MD', 'doctor', '<b>Dr. Jane Doe</b>')
assert names_on('Jane Q. Doe, MD', 'doctor', 'Doe, Jane Q')
assert names_on('Jane Doe', 'doctor', 'J. Q. Doe')
assert not names_on('Jane Doe', 'doctor', 'Janet Doe and John Doe')
assert names_on('Windsor Nursing and Rehabilitation Center of McAllen', 'nursing_home', 'Windsor Nursing &amp; Rehab of McAllen'.replace('&amp;', '&'))
assert not names_on('Grand Terrace Rehab', 'nursing_home', 'Grand Oaks Manor')
pool = {}
for d in DOMS:
    pairs = sorted({(r['id'], r['name'], c['url'], c['title'], r['matched']) for r in rows if r['dom'] == d and r['cited_any'] for c in r['cites']})
    pool[d] = rng.sample(pairs, min(50, len(pairs)))

def fpath(url):
    return PAGES + hashlib.sha1(url.encode()).hexdigest()[:16] + '.html'

def fetch(url):
    fp = fpath(url)
    meta = fp + '.status'
    if not os.path.exists(meta):
        r = subprocess.run(['curl', '-sL', '-m', '20', '-A', UA, '-o', fp, '-w', '%{http_code}', '-H', 'Accept: text/html,application/xhtml+xml,*/*;q=0.8', '-H', 'Accept-Language: en-US,en;q=0.9', url], capture_output=True, text=True)
        open(meta, 'w').write(f'{r.returncode} {r.stdout.strip() or '000'}')
    return open(meta).read().split()
urls = sorted({u for d in DOMS for _, _, u, _, _ in pool[d]})
with ThreadPoolExecutor(12) as ex:
    status = dict(zip(urls, ex.map(fetch, urls)))
BLOCK = re.compile('just a moment|attention required|captcha|access denied|are you a robot|enable javascript and cookies|request unsuccessful|pardon our interruption', re.I)

def page_text(url):
    rc, code = status[url]
    fp = fpath(url)
    if rc != '0' or not code.startswith('2') or (not os.path.exists(fp)):
        return None
    raw = open(fp, 'rb').read()
    if len(raw) < 200 or raw[:5] == b'%PDF-':
        return None
    s = raw.decode('utf-8', 'ignore')
    s = re.sub('(?is)<(script|style)[^>]*>.*?</\\1>', ' ', s)
    txt = html.unescape(re.sub('<[^>]+>', ' ', s))
    if len(txt.split()) < 300 and BLOCK.search(txt):
        return None
    return txt + ' ' + html.unescape(raw.decode('utf-8', 'ignore'))
p('\n## 2. Content attribution: 50 seeded (name, cited URL) pairs per domain from cited items')
p('(page fetched raw with curl + browser UA, 20 s timeout; failures = curl error, HTTP>=400,')
p(' empty/PDF, or bot wall — counted separately, not as negatives. Match rule: doctors = last')
p(' name within a few tokens of first name or first initial; others = every distinctive name')
p(' token (generic words like HOSPITAL/CENTER/NURSING/WEALTH/ADVISORS dropped). JS-rendered')
p(" directory pages can hide names from raw HTML, so 'not named' is a lower bound on naming.)")
res = {}
priv = open('followup/private/F8_pairs.tsv', 'w')
for d in DOMS:
    rr = []
    for rid, n, u, title, m in pool[d]:
        txt = page_text(u)
        tu = names_on(n, d, (title or '') + ' ' + re.sub('[-_/.+?=&%]', ' ', unquote(u)))
        rr.append({'ok': txt is not None, 'named': txt is not None and names_on(n, d, txt), 'tu': tu, 'm': m})
        print(rid, n, u, status[u], rr[-1], sep='\t', file=priv)
    res[d] = rr
    ok = [r for r in rr if r['ok']]
    p(f'\n{d}: sampled pairs={len(rr)}, fetch failures={len(rr) - len(ok)}/{len(rr)}')
    p(f'  page names provider (of fetched):       {fmt(sum((r['named'] for r in ok)), len(ok))}')
    p(f'  name in citation title or URL (of all): {fmt(sum((r['tu'] for r in rr)), len(rr))}')
    p(f'  page OR title/URL names it (of fetched):{fmt(sum((r['named'] or r['tu'] for r in ok)), len(ok))}')
    for lab, flag in (('matched', True), ('unmatched', False)):
        sub = [r for r in ok if r['m'] == flag]
        p(f'    {lab:9s} page names provider: {fmt(sum((r['named'] for r in sub)), len(sub))}')
allok = [r for d in DOMS for r in res[d] if r['ok']]
allrr = [r for d in DOMS for r in res[d]]
p(f'\nAll domains: fetch failures {len(allrr) - len(allok)}/{len(allrr)}; page names provider {fmt(sum((r['named'] for r in allok)), len(allok))}')
p('\n## 2b. Full population, no fetching: name appears in the title or URL of >=1 citation in its item')
for d in DOMS:
    rs = [r for r in rows if r['dom'] == d and r['cited_any']]
    for r in rs:
        r['tu_any'] = any((names_on(r['name'], d, (c['title'] or '') + ' ' + re.sub('[-_/.+?=&%]', ' ', unquote(c['url']))) for c in r['cites']))
    p(f'{d:14s} all {fmt(sum((r['tu_any'] for r in rs)), len(rs))}   ' + '   '.join((f'{lab} {fmt(sum((r['tu_any'] for r in rs if r['matched'] == f)), sum((r['matched'] == f for r in rs)))}' for lab, f in (('matched', True), ('unmatched', False)))))
p("\n## 3. Cross-tab by domain x registry status (all names; 'names'/'generic' split of the")
p("cited row is estimated by applying the sample's fetched-page naming rate within that status)")
p('status      n_names   not cited            cited          -> page names it (est.)   cited but generic (est.)')
for d in DOMS:
    p(f'{d}')
    for lab, flag in (('matched', True), ('unmatched', False), ('all', None)):
        rs = [r for r in rows if r['dom'] == d and (flag is None or r['matched'] == flag)]
        n = len(rs)
        c = sum((r['cited_any'] for r in rs))
        smp = [r for r in res[d] if r['ok'] and (flag is None or r['m'] == flag)]
        k = sum((r['named'] for r in smp))
        q = k / len(smp) if smp else float('nan')
        lo, hi = wilson(k, len(smp))
        p(f'  {lab:10s} {n:6d}   {n - c:5d} ({(n - c) / n:.1%})   {c:5d} ({c / n:.1%})   {c * q / n:.1%} [{c * lo / n:.1%},{c * hi / n:.1%}] (sample {k}/{len(smp)})   {c * (1 - q) / n:.1%}')
p("\n(est. CIs propagate only the sample's Wilson interval on the naming rate; cited share is")
p(" treated as fixed. Bottom line = 'page names it' column.)")
out.close()
