import collections, json
from urllib.parse import urlparse
for tag in ('terra_c', 'sol_c', 'sonnet_c', 'gemini_google_c', 'gemini_c', 'terra_exa'):
    C, H = (collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter))
    for l in open(f'followup/raw/rb_{tag}.jsonl'):
        r = json.loads(l)
        d = r['id'].split('-')[0]
        hit = False
        C[d]['n'] += 1
        for x in r.get('annotations') or []:
            c = x.get('url_citation', x)
            h = urlparse(c.get('url') or '').hostname or ''
            if 'vertexaisearch' in h:
                h = (c.get('title') or '').lower()
            h = h.removeprefix('www.')
            C[d]['cit'] += 1
            H[d][h] += 1
            if h.endswith('.gov'):
                C[d]['gov'] += 1
                hit = True
        C[d]['ans'] += hit
    print(f'## {tag}' + (' (search served by Exa)' if tag in ('gemini_c', 'terra_exa') else ''))
    for d, c in C.items():
        print(f'{d:13} .gov {c['gov']}/{c['cit']} = {c['gov'] / max(1, c['cit']):.1%}; answers citing .gov {c['ans']}/{c['n']}; top {H[d].most_common(3)}')
