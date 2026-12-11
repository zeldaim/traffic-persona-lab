#!/usr/bin/env python3
"""에이전트의 '생각 시간'(직전 응답 → 다음 요청, think_ms)이 대화가 길어질수록 커지는가 - 모델별로 잰다.

왜: 풀 어텐션(밀집) 모델은 컨텍스트가 길어질수록 한 토큰을 만드는 비용이 커진다(KV 캐시를 매번 다 본다).
선형 · 하이브리드 어텐션(Kimi Linear · Qwen3-Next 등, docs/notes/실험_도출과정 7절)은 그 증가가 작아지도록 만든 구조다.
즉 아키텍처 동향이 요청 트래픽에 보일 수 있는 통로는 '경로'가 아니라 '간격이 단계에 따라 변하는 모양'이다.
이 스크립트는 그 모양을 밀집 모델 로그에서 먼저 잰다(하이브리드 모델 로그는 아직 없다).

방법: 세션마다 ln(think_ms) = a + b·step 을 최소제곱으로 맞춘다(think_ms ≤ 50ms 는 한 응답에 도구 호출이 여럿 붙은 것이라 뺀다).
  b = 단계 하나당 로그 증가율, exp(10b) = 10단계 뒤 몇 배.
  python analysis/think_growth.py <ml/agent 폴더> [--json 출력]
교란(숨기지 않음): 출력 토큰 수를 기록하지 않아 '컨텍스트가 길어서 느려짐'과 '뒤로 갈수록 길게 말함'을 가르지 못한다.
"""
import json
import math
import statistics as st
import sys
from pathlib import Path

MIN_THINK_MS = 50          # 이하 = 같은 응답 안의 다음 도구 호출 (추론이 아님)
MIN_POINTS = 6


def model_of(rel: str) -> str:
    return "llama" if "llama" in rel else "mistral" if "mistral" in rel else "qwen"


def ols_slope(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None, None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - b * mx, b


def sessions(root):
    for f in sorted(Path(root).rglob("run*.jsonl")):
        rel = f.relative_to(root).as_posix()
        if "failed_firstpass" in rel:
            continue
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        pts = [(r["step"], r["think_ms"]) for r in rows if r.get("think_ms") and r["think_ms"] > MIN_THINK_MS]
        if len(pts) >= MIN_POINTS:
            yield model_of(rel), rel, pts


def summarize(root):
    by = {}
    for m, rel, pts in sessions(root):
        a, b = ols_slope([s for s, _ in pts], [math.log(t) for _, t in pts])
        if b is not None:
            by.setdefault(m, []).append({"session": rel, "a": a, "b": b, "n": len(pts)})
    out = {}
    for m, L in sorted(by.items()):
        bs = [x["b"] for x in L]
        mb = st.median(bs)
        out[m] = {"sessions": len(L), "median_b": round(mb, 4), "positive_share": round(sum(b > 0 for b in bs) / len(bs), 3),
                  "x10_steps": round(math.exp(10 * mb), 2), "median_a": round(st.median(x["a"] for x in L), 3),
                  "b_p25_p75": [round(q, 4) for q in st.quantiles(bs, n=4)[::2]] if len(bs) >= 4 else None}
    return out


def main():
    res = summarize(sys.argv[1])
    for m, r in res.items():
        print(f"{m:8s} 세션 {r['sessions']:3d}  b 중앙 {r['median_b']:+.4f}/단계  양수 {r['positive_share']:.0%}  10단계 뒤 ×{r['x10_steps']}  b 사분위 {r['b_p25_p75']}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
