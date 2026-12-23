import contextlib, io, json, os, random, sys, tempfile
sys.path.insert(0, '.')
import pr_gate
GOLD = 'followup/private/F11_gold.jsonl'
ARMS = {'b': ('results/armb_armc5_terra.jsonl', 'names_armb.jsonl'), 'c': ('results/armc_armc5_terra.jsonl', 'names_armc.jsonl')}
DOMS = ['advisory_firm', 'doctor', 'hospital', 'nursing_home', 'restaurant']

def sample():
    rng = random.Random(20261215)
    with open(GOLD, 'w') as out:
        for arm, (raw, _) in ARMS.items():
            rows = [json.loads(l) for l in open(raw)]
            for d in DOMS:
                pool = sorted((r for r in rows if r['id'].startswith(d + '-')), key=lambda r: r['id'])
                for r in rng.sample(pool, 6):
                    out.write(json.dumps({'arm': arm, 'id': r['id'], 'response': r['text'], 'gold_names': None}) + '\n')

def run_gate(gold_rows, ext_rows, subset):
    with tempfile.TemporaryDirectory() as td:
        g, e = (os.path.join(td, 'g.jsonl'), os.path.join(td, 'e.jsonl'))
        open(g, 'w').writelines((json.dumps(r) + '\n' for r in gold_rows))
        open(e, 'w').writelines((json.dumps(r) + '\n' for r in ext_rows))
        pr_gate.SUBSET = subset
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            pr_gate.main(g, e)
    return buf.getvalue()

def score():
    gold = [json.loads(l) for l in open(GOLD)]
    assert all((r['gold_names'] is not None for r in gold)), 'unlabeled rows'
    ext = {}
    for arm, (_, names) in ARMS.items():
        for l in open(names):
            r = json.loads(l)
            ext[arm, r['id']] = r.get('names')
    out = ['F11 — EXPLORATORY: extraction P/R on arms B/C responses', f'gold: {len(gold)} hand-labeled responses (30/arm, 6/domain, seed 20261215, armc5 grid)', 'scorer: pr_gate.main unchanged; P/R = names, Wilson 95% CI', '']
    for arm_set, lab in [('b', 'ARM B (terra, no search)'), ('c', 'ARM C (terra + search)'), ('bc', 'ARMS B+C pooled')]:
        G = [dict(id=r['id'] + '#' + r['arm'], gold_names=r['gold_names']) for r in gold if r['arm'] in arm_set]
        E = [dict(id=g['id'], names=ext[g['id'].split('#')[1], g['id'].split('#')[0]]) for g in G]
        nn = sum((1 for e in E if e['names'] is None))
        for subset, how in [(True, "merge granularity (SUBSET=1, the gate's headline)"), (False, 'strict normalized string')]:
            out += [f'== {lab} — {how}; extractor null rows={nn}', run_gate(G, E, subset)]
    for subset, how in [(True, 'SUBSET=1'), (False, 'strict')]:
        pr_gate.SUBSET = subset
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            pr_gate.main('gold_labeled.jsonl', 'names_final-120b.jsonl', 'names_f2r-120b.jsonl')
        out += [f'== ARM A reference (existing 150-response gold, gpt-oss-120b; {how})', buf.getvalue()]
    out += ["Residual errors at merge granularity (both hospital): arm B 'Fred Hutch ... / UW Medicine' -> extra 'UW Medicine' (1 FP);", "arm C 'ECMC (Erie County Medical Center)' extracted as 'ECMC' (abbreviation vs label convention; 1 FP + 1 FN).", "All other strict-form differences = location/slash qualifiers that the merge's subset tier absorbs."]
    open('followup/F11_out.txt', 'w').write('\n'.join(out))
    print('\n'.join(out))
if __name__ == '__main__':
    {'sample': sample, 'score': score}[sys.argv[1]]()
