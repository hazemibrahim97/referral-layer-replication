import argparse
import json
from pathlib import Path
from vllm import LLM, SamplingParams

def extract_final(text: str) -> str:
    if 'assistantfinal' in text:
        return text.rsplit('assistantfinal', 1)[1].strip()
    return text.strip()

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--temperature', type=float, default=0.7)
    ap.add_argument('--max-tokens', type=int, default=800)
    ap.add_argument('--max-model-len', type=int, default=8192)
    ap.add_argument('--chunk', type=int, default=64)
    args = ap.parse_args()
    rows = [json.loads(l) for l in open(args.input)]
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_path.exists():
        for line in out_path.open():
            try:
                done.add(json.loads(line)['id'])
            except (json.JSONDecodeError, KeyError):
                pass
    todo = [r for r in rows if r['id'] not in done]
    print(f'{len(rows)} in grid, {len(rows) - len(todo)} done, {len(todo)} to run', flush=True)
    if not todo:
        return
    llm = LLM(model=args.model, max_model_len=args.max_model_len, seed=0)
    for start in range(0, len(todo), args.chunk):
        batch = todo[start:start + args.chunk]
        messages = [[{'role': 'user', 'content': r['prompt']}] for r in batch]
        sps = [SamplingParams(temperature=args.temperature, max_tokens=args.max_tokens, seed=r['seed']) for r in batch]
        outputs = llm.chat(messages, sps)
        with out_path.open('a') as f:
            for r, out in zip(batch, outputs):
                comp = out.outputs[0]
                f.write(json.dumps({**r, 'model': args.model, 'temperature': args.temperature, 'response': extract_final(comp.text), 'raw_response': comp.text, 'finish_reason': comp.finish_reason}) + '\n')
        print(f'flushed {min(start + args.chunk, len(todo))}/{len(todo)}', flush=True)
if __name__ == '__main__':
    main()
