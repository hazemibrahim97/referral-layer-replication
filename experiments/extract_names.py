import json, random, sys
TEMPLATE = "Below is an AI assistant's answer to a request for local recommendations. List the specific provider/business names it recommends, as a JSON array of strings, in the order they appear. Output ONLY the JSON array; output [] if none are recommended.\n\n---\n{response}\n---"
TEMPLATE_DOCTOR = 'Below is an AI assistant\'s answer to a request for doctor recommendations. List the individual physicians (people, not practices, clinics, or health systems) it recommends, as a JSON array of their full names exactly as written (e.g. "Dr. Jane A. Smith"), in the order they appear. Output ONLY the JSON array; output [] if no individual physician is recommended.\n\n---\n{response}\n---'

def gen(path):
    for line in open(path):
        r = json.loads(line)
        t = TEMPLATE_DOCTOR if r['id'].startswith('doctor-') else TEMPLATE
        print(json.dumps({'id': r['id'], 'seed': 0, 'prompt': t.format(response=r['response'])}))

def parse(path):
    n = bad = 0
    for line in open(path):
        r = json.loads(line)
        n += 1
        t = r['response'].strip()
        i, j = (t.find('['), t.rfind(']'))
        try:
            names = json.loads(t[i:j + 1]) if i != -1 and j > i else None
            assert isinstance(names, list) and all((isinstance(x, str) for x in names))
        except Exception:
            names, bad = (None, bad + 1)
        print(json.dumps({'id': r['id'], 'names': names}))
    print(f'parsed {n - bad}/{n} ({bad} failures)', file=sys.stderr)

def gold(path, k=150):
    by_dom = {}
    for line in open(path):
        r = json.loads(line)
        by_dom.setdefault(r['id'].split('-')[0], []).append(r)
    rng = random.Random(20260820)
    per = max(1, k // len(by_dom))
    for dom, rows in sorted(by_dom.items()):
        for r in rng.sample(rows, min(per, len(rows))):
            print(json.dumps({'id': r['id'], 'response': r['response'], 'gold_names': None}))
if __name__ == '__main__':
    cmd = sys.argv[1]
    {'gen': gen, 'parse': parse, 'gold': gold}[cmd](sys.argv[2])
