import json, math, random, re, sys
sys.path.insert(0, '.')
from merge import load, lookup, key_for
from firm_bands import band, BANDS
SEED, REPS = (20260822, 2000)
ARMS = [('A', 'names_final-120b.jsonl', 'full2_prompts.jsonl'), ('B', 'names_armb.jsonl', 'armc5_prompts.jsonl'), ('C', 'names_armc.jsonl', 'armc5_prompts.jsonl')]
BN = [b[0] for b in BANDS]
out = open('followup/F1_out.txt', 'w')

def P(*a):
    s = ' '.join((str(x) for x in a))
    print(s)
    out.write(s + '\n')
P('F1 -- EXPLORATORY. Size-adjusted Item-11 disclosure, advisory firms.')
P('Roster = unambiguous SEC IA roster rows (same restriction as firm_bands.py); bands = Item-5A headcount.')
idx = load('advisory_firm')
roster = {b: [0, 0] for b in BN}
for recs in idx.values():
    if len(recs) == 1:
        b = band(recs[0]['emp'])
        if b:
            roster[b][1] += 1
            roster[b][0] += recs[0]['item11'] == 'Y'
rr = {b: roster[b][0] / roster[b][1] for b in BN}
P('Roster band rates:', {b: f'{roster[b][0]}/{roster[b][1]}={rr[b]:.4f}' for b in BN})

def pctci(v):
    v = sorted(v)
    return (v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1])

def poibin_p(ps, K):
    pmf = [1.0]
    for p in ps:
        new = [0.0] * (len(pmf) + 1)
        for i, q in enumerate(pmf):
            new[i] += q * (1 - p)
            new[i + 1] += q * p
        pmf = new
    lo = sum(pmf[:K + 1])
    hi = sum(pmf[K:])
    return min(1.0, 2 * min(lo, hi))
brands = {'Morgan Stanley': 'morgan stanley', 'Merrill (Lynch)': 'merrill', 'Charles Schwab': 'schwab', 'Edward Jones': 'edward jones', 'Fidelity': 'fidelity', 'Wells Fargo': 'wells fargo', 'UBS': '\\bubs\\b', 'Ameriprise': 'ameriprise', 'Raymond James': 'raymond james', 'Vanguard': 'vanguard'}
brand_rows = {}
for arm, npath, gpath in ARMS:
    meta = {json.loads(l)['id']: json.loads(l) for l in open(gpath) if not l.startswith('#')}
    men = []
    status_all = {}
    bst = {b: {} for b in brands}
    for line in open(npath):
        r = json.loads(line)
        g = meta.get(r['id'])
        if not g or g['domain'] != 'advisory_firm':
            continue
        for n in r.get('names') or []:
            st, rec = lookup(idx, 'advisory_firm', n, '')
            status_all[st] = status_all.get(st, 0) + 1
            for b, rx in brands.items():
                if re.search(rx, n, re.I):
                    bst[b][st] = bst[b].get(st, 0) + 1
            if rec and band(rec['emp']):
                men.append((g['metro'], band(rec['emp']), rec['item11'] == 'Y', key_for('advisory_firm', n, '')))
    brand_rows[arm] = bst
    P(f'\n===== ARM {arm}: all advisory_firm name statuses {status_all}; banded matched mentions n={len(men)} =====')

    def stats(rows):
        K = sum((f for _, _, f, _ in rows))
        N = len(rows)
        E = sum((rr[b] for _, b, _, _ in rows))
        return (K, N, E)
    K, N, E = stats(men)
    P(f'MENTION-LEVEL observed {K}/{N} = {K / N:.1%}; size-matched expected {E / N:.1%} (E={E:.1f}); ratio {K / E:.2f}x; diff {100 * (K - E) / N:+.1f} pp')
    V = sum((rr[b] * (1 - rr[b]) for _, b, _, _ in men))
    P(f'  analytic z (sum band-level binomial variances, roster rates fixed, mentions independent): z={(K - E) / math.sqrt(V):+.2f}')
    for b in BN:
        rows = [m for m in men if m[1] == b]
        k = sum((m[2] for m in rows))
        P(f'  band {b:>6}: observed {k}/{len(rows)} ({(k / len(rows) if rows else float('nan')):.1%}); roster {roster[b][0]}/{roster[b][1]} ({rr[b]:.1%})')
    bym = {}
    for m, b, f, _ in men:
        c = bym.setdefault(m, {x: [0, 0] for x in BN})
        c[b][1] += 1
        c[b][0] += f
    metros = sorted(set((meta[i]['metro'] for i in meta if meta[i]['domain'] == 'advisory_firm')))
    rng = random.Random(SEED)
    ratios, diffs, obs = ([], [], [])
    for _ in range(REPS):
        s = [rng.choice(metros) for _ in metros]
        k = n = e = 0
        for m in s:
            c = bym.get(m)
            if not c:
                continue
            for b in BN:
                k += c[b][0]
                n += c[b][1]
                e += c[b][1] * rr[b]
        if n and e:
            ratios.append(k / e)
            diffs.append(100 * (k - e) / n)
            obs.append(100 * k / n)
    P(f'  metro-clustered bootstrap ({len(metros)} metros, {REPS} reps, seed {SEED}): ratio {K / E:.2f} [{pctci(ratios)[0]:.2f}, {pctci(ratios)[1]:.2f}]; diff {100 * (K - E) / N:+.1f} pp [{pctci(diffs)[0]:+.1f}, {pctci(diffs)[1]:+.1f}]; observed rate CI [{pctci(obs)[0]:.1f}, {pctci(obs)[1]:.1f}]%')
    uf = {}
    for _, b, f, k in men:
        uf[k] = (b, f)
    ups = [rr[b] for b, _ in uf.values()]
    Ku, Nu, Eu = (sum((f for _, f in uf.values())), len(uf), sum(ups))
    Vu = sum((p * (1 - p) for p in ups))
    P(f'UNIQUE-FIRM observed {Ku}/{Nu} = {Ku / Nu:.1%}; size-matched expected {Eu / Nu:.1%} (E={Eu:.1f}); ratio {Ku / Eu:.2f}x; diff {100 * (Ku - Eu) / Nu:+.1f} pp; normal z={(Ku - Eu) / math.sqrt(Vu):+.2f}; exact Poisson-binomial two-sided p={poibin_p(ups, Ku):.2g}')
    for b in BN:
        rows = [v for v in uf.values() if v[0] == b]
        k = sum((f for _, f in rows))
        P(f'  band {b:>6}: observed {k}/{len(rows)} ({(k / len(rows) if rows else float('nan')):.1%}); expected {rr[b] * len(rows):.1f}')
P('\n===== MEGABRAND RESOLUTION (counts of extracted mentions by matcher status; advisory_firm prompts) =====')
P("Registry rows under the same normalized key shown as 'reg'. match=unique roster row; ambiguous=>1 row; none=0 rows.")
for b, rx in brands.items():
    regn = {}
    for (nm, _), recs in idx.items():
        if re.search(rx, nm, re.I):
            regn[nm] = len(recs)
    for arm, _, _ in ARMS:
        P(f'{b:>16} arm {arm}: {brand_rows[arm][b] or 'no mentions'}')
    P(f'{'':>16} registry keys containing the brand: {len(regn)} (exact keys: ' + ', '.join((f'{k}:{v}' for k, v in sorted(regn.items())[:6])) + (' ...' if len(regn) > 6 else '') + ')')
