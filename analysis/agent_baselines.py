#!/usr/bin/env python3
"""기준선 + 모델 단위 폴드. learn_agent_transitions.py 의 의문 두 개를 검증한다.
  1) 'persist' (직전 상태 반복) 기준선과 자기 전이를 뺀 평가 - 마르코프 이득이 반복에서만 나오는가?
  2) leave-one-model-out - 모델(qwen/llama/mistral)을 통째로 빼도 예측이 유지되는가?
  python analysis/agent_baselines.py <ml/agent 폴더>"""
import math, sys, json
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[1] / "model"))
from learn_agent_transitions import norm, TOP_STATES, SMOOTH
from markov_mixture import fit

def model_of(rel):
    return "llama" if "llama" in rel else "mistral" if "mistral" in rel else "qwen"

def load(root):
    out = []
    for f in sorted(Path(root).rglob("run*.jsonl")):
        rel = f.relative_to(root).as_posix()
        if "failed_firstpass" in rel: continue
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(rows) >= 8: out.append((model_of(rel), [norm(r["path"]) for r in rows]))
    return out

def evaluate(train, test, states):
    S = len(states)
    k1 = fit(train, 1, states, iters=40, seed=0)
    tr = k1[1][0]
    uni = Counter(s for q in train for s in q); zu = sum(uni.values()) + SMOOTH * S
    # 반복 기준선: 직전 상태를 (1-eps) 확률로 반복 - eps 는 학습에서 '자기 전이가 아닌 비율'
    n = sum(len(q) - 1 for q in train); selfn = sum(a == b for q in train for a, b in zip(q, q[1:]))
    p_self = selfn / n
    r = {m: [0.0, 0] for m in ("uniform", "unigram", "persist", "markov1")}
    ns = {m: [0.0, 0] for m in r}          # 자기 전이를 뺀 (a != b) 전이만
    for q in test:
        for a, b in zip(q, q[1:]):
            lp = {"uniform": math.log(1 / S), "unigram": math.log((uni[b] + SMOOTH) / zu),
                  "persist": math.log(p_self if a == b else (1 - p_self) / (S - 1)),
                  "markov1": math.log((1 - SMOOTH) * tr.get(a, {}).get(b, 0.0) + SMOOTH / S)}
            for m, v in lp.items():
                r[m][0] += v; r[m][1] += 1
                if a != b: ns[m][0] += v; ns[m][1] += 1
    return r, ns

def merge(acc, new):
    for m, (s, c) in new.items(): acc[m][0] += s; acc[m][1] += c

def show(title, acc):
    print(title)
    for m, (s, c) in acc.items():
        print(f"  {m:8s} {s/c:7.3f}  퍼플렉서티 {math.exp(-s/c):5.1f}  (전이 {c})")

def main():
    data = load(sys.argv[1])
    print("세션", len(data), dict(Counter(m for m, _ in data)))
    cnt = Counter(s for _, q in data for s in q)
    states = [s for s, _ in cnt.most_common(TOP_STATES)] + ["OTHER"]
    data = [(m, [s if s in states else "OTHER" for s in q]) for m, q in data]
    import random; rng = random.Random(0); idx = list(range(len(data))); rng.shuffle(idx)
    A, An, B, Bn = ({k: [0.0, 0] for k in ("uniform", "unigram", "persist", "markov1")} for _ in range(4))
    for f in range(5):                                   # 세션 단위 5겹 (기존 방식)
        te = [data[i][1] for i in idx[f::5]]; tr = [data[i][1] for j, i in enumerate(idx) if j % 5 != f]
        r, ns = evaluate(tr, te, states); merge(A, r); merge(An, ns)
    show("[세션 단위 5겹] 전체 전이", A); show("[세션 단위 5겹] 자기 전이 제외(a!=b)", An)
    for held in ("qwen", "llama", "mistral"):            # 모델 단위
        te = [q for m, q in data if m == held]; tr = [q for m, q in data if m != held]
        if len(te) < 3: continue
        r, ns = evaluate(tr, te, states); merge(B, r); merge(Bn, ns)
        print(f"  (held-out {held}: {len(te)}세션)  markov1 {r['markov1'][0]/r['markov1'][1]:.3f}  persist {r['persist'][0]/r['persist'][1]:.3f}")
    show("[모델 단위 leave-one-model-out] 전체 전이", B); show("[모델 단위] 자기 전이 제외", Bn)

if __name__ == "__main__":
    main()
