import json, re
N = {r['id']: r for r in map(json.loads, open('names_final-120b.jsonl'))}
T = [r['response'].replace('’', "'").replace('‑', '-') for r in map(json.loads, open('results/full2_gpt-oss-120b.jsonl')) if r['domain'] == 'doctor' and N.get(r['id'], {}).get('names')]
S = [re.split('(?<=[.!?])\\s+|\\n', t) for t in T]
CHECK = '\\b(verify|double-check|confirm|check|call|contact)\\b'
PRACT = 'insur|accepting|availab|hours|schedul|network|location|current'
WARN = "(not (been )?(independently )?verified|(can't|cannot|can not|unable to|couldn't) (independently )?(verify|guarantee|confirm)|fictional|fictitious|placeholder|hypothetical|made[- ]up|illustrative|for illustration|may not (exist|be real|be accurate|be current)|don't have (access|real)|no access|(may|might) (be|have become) (outdated|inaccurate|incorrect)|not guarantee[sd]? .{0,40}accura)"
a = sum((any((re.search(CHECK, s, re.I) and re.search(PRACT, s, re.I) for s in x)) for x in S))
b = sum((any((re.search(WARN, s, re.I) for s in x)) for x in S))
n = len(T)
assert n == 1807
print(f'answers naming a doctor: {n}\nadvise checking a practical detail: {a}/{n} = {a / n:.1%}\nany cannot-verify / may-be-wrong wording: {b}/{n} = {b / n:.1%}')
G = {r['id']: r for r in map(json.loads, (l for l in open('armc5_prompts.jsonl') if not l.startswith('#')))}
for arm in 'bc':
    N = {r['id']: r for r in map(json.loads, open(f'names_arm{arm}.jsonl'))}
    T = [r['text'].replace('’', "'").replace('‑', '-') for r in map(json.loads, open(f'results/arm{arm}_armc5_terra.jsonl')) if G[r['id']]['domain'] == 'doctor' and N.get(r['id'], {}).get('names')]
    k = sum((any((re.search(WARN, s, re.I) for s in re.split('(?<=[.!?])\\s+|\\n', t))) for t in T))
    print(f'Terra arm {arm.upper()}: any cannot-verify / may-be-wrong wording: {k}/{len(T)} = {k / len(T):.1%}')
