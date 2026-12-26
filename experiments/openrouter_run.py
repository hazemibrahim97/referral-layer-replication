import argparse, json, os, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
URL = 'https://openrouter.ai/api/v1/chat/completions'
lock = threading.Lock()
spent = 0.0
stop = False

def key():
    k = os.environ.get('OPENROUTER_API_KEY')
    if not k:
        k = open(os.path.expanduser('~/.config/openrouter/api_key')).read().strip()
    return k

def call(row, args, apikey):
    body = {'model': args.model, 'messages': [{'role': 'user', 'content': row['prompt']}], 'temperature': 0.7, 'max_tokens': args.max_tokens, 'seed': row.get('seed', 0), 'usage': {'include': True}}
    if args.max_searches:
        body['tools'] = [{'type': 'web_search_20250305', 'name': 'web_search', 'max_uses': args.max_searches}]
    elif args.web:
        body['plugins'] = [{'id': 'web'}]
        if args.engine:
            body['plugins'] = [{'id': 'web', 'engine': args.engine}]
            if args.engine != 'native':
                body['plugins'][0]['max_results'] = args.max_results
    if args.search_context:
        body['web_search_options'] = {'search_context_size': args.search_context}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {'Authorization': f'Bearer {apikey}', 'Content-Type': 'application/json'})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                time.sleep(5 * 2 ** attempt)
                continue
            return {'error': f'HTTP {e.code}: {e.read()[:300]}'}
        except Exception as e:
            time.sleep(5 * 2 ** attempt)
            err = str(e)
    return {'error': f'retries exhausted: {err}'}

def worker(row, args, apikey, out):
    global spent, stop
    if stop:
        return
    resp = call(row, args, apikey)
    rec = {'id': row['id'], 'model': args.model, 'web': args.web}
    if 'error' in resp or not resp.get('choices'):
        rec['error'] = resp.get('error') or json.dumps(resp)[:300]
    else:
        msg = resp['choices'][0]['message']
        rec['text'] = msg.get('content') or ''
        rec['annotations'] = msg.get('annotations') or []
        rec['finish_reason'] = resp['choices'][0].get('finish_reason')
        rec['usage'] = resp.get('usage') or {}
    with lock:
        cost = float((rec.get('usage') or {}).get('cost') or 0)
        spent += cost
        out.write(json.dumps(rec) + '\n')
        out.flush()
        if spent > args.budget_usd:
            stop = True
            print(f'BUDGET STOP: ${spent:.2f} > ${args.budget_usd}', flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('grid')
    ap.add_argument('out')
    ap.add_argument('--model', required=True)
    ap.add_argument('--web', action='store_true')
    ap.add_argument('--search-context', default=None, choices=['low', 'medium', 'high'])
    ap.add_argument('--max-searches', type=int, default=None)
    ap.add_argument('--engine', default=None)
    ap.add_argument('--max-results', type=int, default=5)
    ap.add_argument('--budget-usd', type=float, required=True)
    ap.add_argument('--max-tokens', type=int, default=3000)
    ap.add_argument('--workers', type=int, default=8)
    args = ap.parse_args()
    rows = [json.loads(l) for l in open(args.grid) if not l.startswith('#')]
    done = set()
    if os.path.exists(args.out):
        done = {json.loads(l)['id'] for l in open(args.out) if l.strip()}
    todo = [r for r in rows if r['id'] not in done]
    print(f'{len(rows)} rows, {len(done)} done, {len(todo)} to run; model={args.model} web={args.web} budget=${args.budget_usd}', flush=True)
    apikey = key()
    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    out = open(args.out, 'a')
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as ex:
        n = 0
        for _ in ex.map(lambda r: worker(r, args, apikey, out), todo):
            n += 1
            if n % 100 == 0:
                rate = spent / max(n, 1) * len(todo)
                print(f'{n}/{len(todo)}  ${spent:.2f} spent  projected ${rate:.0f}  {time.time() - t0:.0f}s', flush=True)
    print(f'DONE: {n} calls, ${spent:.2f} spent, {time.time() - t0:.0f}s', flush=True)
if __name__ == '__main__':
    main()
