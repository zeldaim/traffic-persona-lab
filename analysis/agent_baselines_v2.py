#!/usr/bin/env python3
"""agent_baselines.py (2026-12-11) 의 알려진 오류 세 개를 고친 판. 기존 스크립트 · 결과는 그대로 둔다(비교용).
  오류 8  어휘 누수   -> 상태 어휘(상위 18개)를 **학습 폴드에서만** 고른다.
  오류 5  불리한 평가 -> 자기 전이를 뺀 전이(a != b)는 '자기 전이가 아니라는 조건'으로 **재정규화한** 분포끼리 비교한다.
                         P(b | a, b != a) = P(b | a) / (1 - P(a | a)). uniform · persist 는 1/(S-1) 로 같아진다.
  오류 10 한 번 실행  -> 세션 단위 5겹을 시드 20개로 반복해 평균과 범위를 본다.
판정 기준은 결과를 보기 전에 docs/results/agent_baselines_v2_2026-12-12.md 에 적고 커밋했다.
  python analysis/agent_baselines_v2.py <ml/agent 폴더> [시드 수]
"""
import math
import random
import statistics as st
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / "model"))
from agent_baselines import load  # noqa: E402  (같은 세션 · 같은 정규화)
from learn_agent_transitions import TOP_STATES, SMOOTH  # noqa: E402
from markov_mixture import fit  # noqa: E402

MODELS = ("uniform", "unigram", "persist", "markov1")


def vocab(train):
    cnt = Counter(s for q in train for s in q)
    return [s for s, _ in cnt.most_common(TOP_STATES)] + ["OTHER"]


def mapq(q, states):
    ok = set(states)
    return [s if s in ok else "OTHER" for s in q]


def evaluate(train_raw, test_raw):
    states = vocab(train_raw)                                     # 학습 폴드만으로 (누수 없음)
    train = [mapq(q, states) for q in train_raw]
    test = [mapq(q, states) for q in test_raw]
    S = len(states)
    tr = fit(train, 1, states, iters=40, seed=0)[1][0]
    uni = Counter(s for q in train for s in q)
    zu = sum(uni.values()) + SMOOTH * S
    n = sum(len(q) - 1 for q in train)
    p_self = sum(a == b for q in train for a, b in zip(q, q[1:])) / n
    pm = lambda a, b: (1 - SMOOTH) * tr.get(a, {}).get(b, 0.0) + SMOOTH / S        # noqa: E731
    pu = lambda b: (uni[b] + SMOOTH) / zu                                           # noqa: E731
    allr = {m: [0.0, 0] for m in MODELS}
    nsr = {m: [0.0, 0] for m in MODELS}                          # 재정규화한 비자기 전이
    for q in test:
        for a, b in zip(q, q[1:]):
            lp = {"uniform": math.log(1 / S), "unigram": math.log(pu(b)),
                  "persist": math.log(p_self if a == b else (1 - p_self) / (S - 1)), "markov1": math.log(pm(a, b))}
            for m, v in lp.items():
                allr[m][0] += v
                allr[m][1] += 1
            if a != b:
                ns = {"uniform": math.log(1 / (S - 1)), "persist": math.log(1 / (S - 1)),
                      "unigram": math.log(pu(b) / (1 - pu(a))), "markov1": math.log(pm(a, b) / (1 - pm(a, a)))}
                for m, v in ns.items():
                    nsr[m][0] += v
                    nsr[m][1] += 1
    return allr, nsr


def avg(acc):
    return {m: s / c for m, (s, c) in acc.items()}


def merge(acc, new):
    for m, (s, c) in new.items():
        acc[m][0] += s
        acc[m][1] += c


def session_folds(data, seed):
    rng = random.Random(seed)
    idx = list(range(len(data)))
    rng.shuffle(idx)
    A = {m: [0.0, 0] for m in MODELS}
    N = {m: [0.0, 0] for m in MODELS}
    for f in range(5):
        te = [data[i][1] for i in idx[f::5]]
        tr = [data[i][1] for j, i in enumerate(idx) if j % 5 != f]
        a, n = evaluate(tr, te)
        merge(A, a)
        merge(N, n)
    return avg(A), avg(N)


def show(title, runs):
    print(title)
    for m in MODELS:
        v = [r[m] for r in runs]
        print(f"  {m:8s} 평균 {st.mean(v):7.3f}  범위 [{min(v):.3f}, {max(v):.3f}]  퍼플렉서티 {math.exp(-st.mean(v)):5.1f}")


def main():
    data = load(sys.argv[1])
    seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    print("세션", len(data), dict(Counter(m for m, _ in data)), "· 시드", seeds)
    runs = [session_folds(data, s) for s in range(seeds)]
    show("[세션 단위 5겹 · 시드 반복] 전체 전이", [a for a, _ in runs])
    show("[세션 단위 5겹 · 시드 반복] 비자기 전이, 재정규화", [n for _, n in runs])
    gap = [n["markov1"] - n["unigram"] for _, n in runs]
    print(f"  markov1 - unigram (비자기, 재정규화): 평균 {st.mean(gap):+.3f}  markov 가 나은 시드 {sum(g > 0 for g in gap)}/{len(gap)}")
    lo = {m: [0.0, 0] for m in MODELS}
    lon = {m: [0.0, 0] for m in MODELS}
    for held in ("qwen", "llama", "mistral"):                  # 모델 단위 (폴드가 정해져 있어 시드 반복 없음)
        te = [q for m, q in data if m == held]
        tr = [q for m, q in data if m != held]
        if len(te) < 3:
            continue
        a, n = evaluate(tr, te)
        merge(lo, a)
        merge(lon, n)
        print(f"  (held-out {held}: {len(te)}세션) markov1 {a['markov1'][0] / a['markov1'][1]:.3f}  persist {a['persist'][0] / a['persist'][1]:.3f}"
              f"  | 비자기 재정규화 markov1 {n['markov1'][0] / n['markov1'][1]:.3f}  unigram {n['unigram'][0] / n['unigram'][1]:.3f}")
    show("[모델 단위] 전체 전이", [avg(lo)])
    show("[모델 단위] 비자기 전이, 재정규화", [avg(lon)])


if __name__ == "__main__":
    main()
