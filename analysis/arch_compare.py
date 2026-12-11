#!/usr/bin/env python3
"""밀집 vs 하이브리드 어텐션 - 같은 계열 · 같은 크기 모델(granite4:micro vs granite4:micro-h)을 같은 하니스로 돌린 로그 비교.

로그: reservoir-rtu-lab/ml/agent/logs_arch/<dense|hybrid>/s*/run*.jsonl - 요청마다 "llm" 에 토큰 · 시간 통계가 있다(agent.py 822dc05).
  A  토큰당 생성 시간(gen_ms / out_tokens) ~ 컨텍스트 길이(prompt_tokens, 1천 토큰 단위) 의 기울기 [ms/토큰 per 1k 컨텍스트]
     = 구조 효과를 직접 본다(말 길이와 분리됨). 세션을 다시 뽑는 부트스트랩 95% 구간.
  B  생각 시간(think_ms) ~ 단계 의 세션별 로그 기울기 중앙값 = 트래픽에 보이는 모양 (think_growth.py 와 같은 정의)
  C  생각 시간 중 생성 시간이 차지하는 몫, 출력 토큰 ~ 단계 기울기 = '길게 말해서' 느려지는지
판정 기준은 docs/results/arch_dense_vs_hybrid_2026-12-12.md 에 먼저 적고 커밋했다.
  python analysis/arch_compare.py <logs_arch 폴더>
"""
import json
import math
import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from think_growth import MIN_THINK_MS, ols_slope  # noqa: E402


def load(root):
    out = {}
    for f in sorted(Path(root).rglob("run*.jsonl")):
        arch = f.relative_to(root).parts[0]
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(rows) >= 4:
            out.setdefault(arch, []).append(rows)
    return out


def tok_points(sessions):
    """(컨텍스트 1k 토큰, 토큰당 생성 ms) - 재촉 없이 한 번 부른 응답만(chats == 1), 출력 5토큰 이상."""
    pts = []
    for rows in sessions:
        for r in rows:
            l = r.get("llm")
            if l and l.get("chats") == 1 and (l.get("out_tokens") or 0) >= 5 and l.get("prompt_tokens"):
                pts.append((l["prompt_tokens"] / 1000, l["gen_ms"] / l["out_tokens"]))
    return pts


def slope_ci(sessions, n_boot=1000, seed=0):
    pts = tok_points(sessions)
    _, b = ols_slope([x for x, _ in pts], [y for _, y in pts])
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        samp = [sessions[rng.randrange(len(sessions))] for _ in sessions]
        p = tok_points(samp)
        if len(p) > 3:
            _, bb = ols_slope([x for x, _ in p], [y for _, y in p])
            if bb is not None:
                boots.append(bb)
    boots.sort()
    return b, (boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]), pts


def think_slopes(sessions):
    bs, ob = [], []
    for rows in sessions:
        pts = [(r["step"], r["think_ms"]) for r in rows if r.get("think_ms") and r["think_ms"] > MIN_THINK_MS]
        if len(pts) >= 6:
            bs.append(ols_slope([s for s, _ in pts], [math.log(t) for _, t in pts])[1])
        op = [(r["step"], r["llm"]["out_tokens"]) for r in rows if r.get("llm") and r["llm"].get("out_tokens")]
        if len(op) >= 6:
            ob.append(ols_slope([s for s, _ in op], [math.log(max(o, 1)) for _, o in op])[1])
    return bs, ob


def gen_share(sessions):
    sh = [r["llm"]["gen_ms"] / r["think_ms"] for rows in sessions for r in rows
          if r.get("llm") and r.get("think_ms") and r["think_ms"] > MIN_THINK_MS and r["llm"].get("chats") == 1]
    return st.median(sh) if sh else float("nan")


def main():
    data = load(sys.argv[1])
    res = {}
    for arch in ("dense", "hybrid"):
        ss = data.get(arch, [])
        if not ss:
            print(arch, "로그 없음")
            continue
        b, ci, pts = slope_ci(ss)
        tb, ob = think_slopes(ss)
        ctx = [x for x, _ in pts]
        res[arch] = {"A": b, "ci": ci}
        print(f"[{arch}] 세션 {len(ss)} · 응답 {len(pts)} · 컨텍스트 {min(ctx):.1f}~{max(ctx):.1f}k 토큰 · 토큰당 생성 중앙 {st.median(y for _, y in pts):.1f}ms")
        print(f"  A 토큰당 생성 ms ~ 컨텍스트(1k) 기울기 {b:+.3f}  95% [{ci[0]:+.3f}, {ci[1]:+.3f}]")
        print(f"  B 생각 시간 로그 기울기 중앙 {st.median(tb):+.4f}/단계 (세션 {len(tb)}, 양수 {sum(x > 0 for x in tb)}/{len(tb)})")
        print(f"  C 출력 토큰 로그 기울기 중앙 {st.median(ob):+.4f}/단계 · 생각 시간 중 생성 몫 중앙 {gen_share(ss):.2f}")
        res[arch]["B"] = st.median(tb)
    if len(res) == 2:
        d, h = res["dense"], res["hybrid"]
        print(f"\nA 비율 hybrid/dense = {h['A'] / d['A']:.2f}" if d["A"] else "\nA dense 기울기 0")
        print(f"B 차이 dense − hybrid = {d['B'] - h['B']:+.4f}")


if __name__ == "__main__":
    main()
