import sys
sys.path.insert(0, '.')
import json, os, sys, subprocess
from extract_names import TEMPLATE, TEMPLATE_DOCTOR
if sys.argv[1] == 'gen':
    for path in sys.argv[2:]:
        tag = os.path.basename(path)[:-6]
        for l in open(path):
            r = json.loads(l)
            if 'error' in r:
                continue
            t = TEMPLATE_DOCTOR if r['id'].startswith('doctor-') else TEMPLATE
            print(json.dumps({'id': f'{tag}|{r['id']}', 'seed': 0, 'prompt': t.format(response=r.get('text') or '')}))
else:
    out = subprocess.run([sys.executable, 'extract_names.py', 'parse', sys.argv[2]], capture_output=True, text=True)
    sys.stderr.write(out.stderr)
    files = {}
    for l in out.stdout.splitlines():
        r = json.loads(l)
        tag, rid = r['id'].split('|', 1)
        files.setdefault(tag, []).append(json.dumps({'id': rid, 'names': r['names']}))
    for tag, rows in files.items():
        open(f'followup/names_{tag}.jsonl', 'w').write('\n'.join(rows) + '\n')
        print(tag, len(rows))
