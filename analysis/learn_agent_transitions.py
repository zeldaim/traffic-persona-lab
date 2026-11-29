#!/usr/bin/env python3
"""에이전트 실로그에서 경로 전이확률을 EM(model/markov_mixture.py)으로 학습하고, 손으로 정한 값 · 단순 기준과 보류(held-out) 우도로 비교한다.

입력: reservoir-rtu-lab/ml/agent 의 에이전트 로그 (jsonl, 요청마다 path · status). 두 레포를 코드로 묶지 않고 폴더 경로만 인자로 받는다.
상태: 경로를 정규화한 것 (사이트 · 숫자 ID 는 {site} · {id} 로, 앞 3 조각까지, 자주 안 나오는 경로는 OTHER).
평가: 세션을 5 겹으로 나눠(세션 단위), 학습 겹에서 맞춘 모델이 시험 겹의 **다음 요청 예측**을 얼마나 잘하는지 전이당 평균 로그우도로 본다 (클수록 좋음).
  uniform  모든 상태 균등 (아무것도 모르는 기준)     unigram  상태 빈도만 (순서를 안 봄)
  markov1  유형 1개의 1차 마르코프                   mixture2 · mixture3  유형 2 · 3개의 EM 혼합 (Cadez 등 2003)
  python analysis/learn_agent_transitions.py <에이전트로그폴더> [출력.json]
한계: 세션 수가 적다(수십 개). 7B · 8B 에이전트 2종 한정. 상태 어휘를 전체 데이터에서 골랐다(누수는 어휘뿐). 사람 쪽 실측이 없어 사람 페르소나는 이 방식으로 학습하지 못한다.
"""
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model"))
from markov_mixture import fit  # noqa: E402

TOP_STATES = 18
SMOOTH = 0.05                      # 학습에서 못 본 전이용: 확률의 5% 를 균등에 섞는다


def norm(path):
    p = urlparse(path).path
    p = re.sub(r"/sites/[^/]+", "/sites/{site}", p)
    p = re.sub(r"/\d+", "/{id}", p)
    segs = [s for s in p.split("/") if s][:4]
    return "/" + "/".join(segs) if segs else "/"


def load_sessions(root):
    out = []
    for f in sorted(Path(root).rglob("run*.jsonl")):
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(rows) >= 8:
            out.append([norm(r["path"]) for r in rows])
    return out


def mix_ll(seq, pi, trans, states):
    S = len(states)
    tot = []
    for j in range(len(pi)):
        ll = math.log(max(pi[j], 1e-12))
        for a, b in zip(seq, seq[1:]):
            p = trans[j][a].get(b, 0.0) if a in trans[j] else 0.0
            ll += math.log((1 - SMOOTH) * p + SMOOTH / S)
        tot.append(ll)
    m = max(tot)
    return m + math.log(sum(math.exp(x - m) for x in tot))


def main():
    sessions = load_sessions(sys.argv[1])
    cnt = Counter(s for seq in sessions for s in seq)
    states = [s for s, _ in cnt.most_common(TOP_STATES)] + ["OTHER"]
    sessions = [[s if s in states else "OTHER" for s in seq] for seq in sessions]
    n_trans = sum(len(s) - 1 for s in sessions)
    print(f"세션 {len(sessions)}  전이 {n_trans}  상태 {len(states)}개 (상위 {TOP_STATES} + OTHER)")
    rng = random.Random(0)
    idx = list(range(len(sessions)))
    rng.shuffle(idx)
    folds = [idx[i::5] for i in range(5)]
    models = {"uniform": None, "unigram": None, "markov1": 1, "mixture2": 2, "mixture3": 3}
    score = {m: [0.0, 0] for m in models}
    for f in range(5):
        test = [sessions[i] for i in folds[f]]
        train = [sessions[i] for g in range(5) if g != f for i in folds[g]]
        uni = Counter(s for seq in train for s in seq)
        zu = sum(uni.values()) + SMOOTH * len(states)
        fitted = {m: fit(train, k, states, iters=40, seed=f) for m, k in models.items() if k}
        for seq in test:
            for a, b in zip(seq, seq[1:]):
                score["uniform"][0] += math.log(1 / len(states)); score["uniform"][1] += 1
                score["unigram"][0] += math.log((uni[b] + SMOOTH) / zu); score["unigram"][1] += 1
            for m, (pi, tr, _r) in fitted.items():
                score[m][0] += mix_ll(seq, pi, tr, states); score[m][1] += len(seq) - 1
    res = {m: v[0] / v[1] for m, v in score.items()}
    print("보류 우도 (전이당 평균 로그우도, 클수록 좋음):")
    for m, v in res.items():
        print(f"  {m:9s} {v:7.3f}  (예측 난이도 퍼플렉서티 {math.exp(-v):.1f})")
    # 최종 모델은 유형 1개: 보류 우도에서 혼합(2 · 3)이 1개보다 낫지 않았다 (이 데이터로는 숨은 유형을 뒷받침할 근거가 없다)
    best_k = 1 if res['markov1'] >= max(res['mixture2'], res['mixture3']) else (2 if res['mixture2'] >= res['mixture3'] else 3)
    pi, tr, _r = fit(sessions, best_k, states, iters=60, seed=0)
    first = Counter(seq[0] for seq in sessions)
    out = {"source": "reservoir-rtu-lab ml/agent 에이전트 로그 (qwen2.5:7b, llama3.1:8b)", "sessions": len(sessions), "transitions": n_trans,
           "states": states, "first_state": {s: round(c / len(sessions), 3) for s, c in first.most_common()},
           "mixture_k": best_k, "pi": [round(x, 3) for x in pi],
           "transitions_by_type": [{a: {b: round(p, 3) for b, p in row.items() if p > 0.02} for a, row in t.items() if any(p > 0.02 for p in row.values())} for t in tr],
           "heldout_loglik_per_transition": {m: round(v, 3) for m, v in res.items()},
           "caveat": "세션 수십 개 · 소형 모델 2종. 사람 페르소나는 실측이 없어 이 방식으로 못 배운다."}
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[1] / "profiles" / "agent_markov_qwen_llama.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("저장:", out_path, " 유형 비율", out["pi"])


if __name__ == "__main__":
    main()
