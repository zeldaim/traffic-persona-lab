#!/usr/bin/env python3
"""간격 특징으로 '사람 세션 vs LLM 에이전트 세션'을 가를 수 있나 - 실제 사람 로그(ClarkNet 1995)와 에이전트 로그(ml/agent).

특징은 모두 '크기에 무관한' 것만 쓴다(1995 다이얼업과 2026 로컬 LLM 은 간격의 절대 크기가 전혀 달라서, 크기를 쓰면 시대를 맞힐 뿐이다).
  slope  ln(간격) ~ 단계 의 최소제곱 기울기 (단계당 로그 증가율) - 모든 간격을 같은 배수로 늘려도 그대로다
  cv     간격의 변동계수 (표준편차 / 평균) - 역시 배수에 무관
사람 쪽: ClarkNet 에서 페이지 요청만(이미지 · 아이콘 등 정적 파일 제외), 같은 출발지 30분 넘게 비면 새 세션,
         1초 해상도라 0초 간격은 버림, 페이지 요청 9~41개 세션(간격 8~40개, 에이전트 세션 길이와 비슷하게).
에이전트 쪽: think_ms > 50ms 인 간격(같은 응답 안의 연속 호출 제외), 간격 8개 이상.
평가: 각 특징 하나로 두 집단을 가르는 AUC (0.5 = 못 가름, 1 = 완전히 가름, 방향은 큰 쪽을 '에이전트'로).
회피: generator/agent_persona.py 로 growth_scale=0 (기울기를 지운 에이전트) 세션을 만들어 같은 AUC 를 다시 잰다.
판정 기준은 docs/results/human_vs_agent_timing_2026-12-12.md 에 먼저 적고 커밋했다.
  python analysis/human_vs_agent_timing.py <clarknet .gz> <ml/agent 폴더>
"""
import gzip
import json
import math
import random
import re
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / "generator"))
from think_growth import MIN_THINK_MS, model_of, ols_slope  # noqa: E402

LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(?:GET|POST|HEAD) (\S+)')
STATIC = re.compile(r"\.(gif|jpe?g|png|xbm|bmp|ico|css|js|wav|au|mpe?g|class)$", re.I)
GAP_S = 1800
MIN_GAPS, MAX_GAPS = 8, 40


def feats(gaps):
    if len(gaps) < MIN_GAPS:
        return None
    _, b = ols_slope(list(range(len(gaps))), [math.log(g) for g in gaps])
    m = st.mean(gaps)
    return {"slope": b, "cv": st.pstdev(gaps) / m if m else 0.0}


def human_sessions(path):
    by = defaultdict(list)
    with gzip.open(path, "rt", encoding="latin-1") as f:
        for line in f:
            m = LINE.match(line)
            if not m or STATIC.search(m.group(3).split("?")[0]):
                continue
            try:
                by[m.group(1)].append(datetime.strptime(m.group(2), "%d/%b/%Y:%H:%M:%S %z").timestamp())
            except ValueError:
                continue
    out = []
    for times in by.values():
        times.sort()
        cur = []
        for a, b in zip(times, times[1:]):
            d = b - a
            if d > GAP_S:
                if MIN_GAPS <= len(cur) <= MAX_GAPS:
                    out.append(cur)
                cur = []
            elif d > 0:
                cur.append(d)
        if MIN_GAPS <= len(cur) <= MAX_GAPS:
            out.append(cur)
    return out


def agent_sessions(root):
    out = []
    for f in sorted(Path(root).rglob("run*.jsonl")):
        rel = f.relative_to(root).as_posix()
        if "failed_firstpass" in rel:
            continue
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        g = [r["think_ms"] / 1000 for r in rows if r.get("think_ms") and r["think_ms"] > MIN_THINK_MS]
        if len(g) >= MIN_GAPS:
            out.append((model_of(rel), g))
    return out


def auc(pos, neg):
    """pos 가 neg 보다 클 확률 (동점 0.5). 순위합 대신 정렬 병합으로."""
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank_sum, i = 0.0, 0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        r = (i + j + 1) / 2                                     # 1부터 세는 평균 순위
        rank_sum += r * sum(1 for k in range(i, j) if allv[k][1])
        i = j
    n1, n0 = len(pos), len(neg)
    return (rank_sum - n1 * (n1 + 1) / 2) / (n1 * n0)


def main():
    hum = [x for x in (feats(g) for g in human_sessions(sys.argv[1])) if x]
    ag = [(m, feats(g)) for m, g in agent_sessions(sys.argv[2])]
    ag = [(m, x) for m, x in ag if x]
    print(f"사람(ClarkNet) 세션 {len(hum):,} · 에이전트 세션 {len(ag)} ({', '.join(f'{m} {sum(1 for a, _ in ag if a == m)}' for m in ('qwen', 'llama', 'mistral'))})")
    for k in ("slope", "cv"):
        hv = [h[k] for h in hum]
        print(f"\n[{k}] 사람 중앙 {st.median(hv):+.4f} (사분위 {st.quantiles(hv, n=4)[0]:+.4f} ~ {st.quantiles(hv, n=4)[2]:+.4f})")
        for grp in ("전체", "qwen", "llama"):
            av = [x[k] for m, x in ag if grp == "전체" or m == grp]
            print(f"  에이전트 {grp:4s} 중앙 {st.median(av):+.4f}  AUC(에이전트가 더 큼) {auc(av, hv):.3f}")
    # 회피: 기울기를 지운 합성 에이전트 (프로필 기반). 비교 기준으로 growth_scale=1 도 같이 만든다.
    from agent_persona import load_profile, sample_session
    prof = load_profile(Path(__file__).parents[1] / "profiles" / "agent_profile_qwen7b.json")
    for scale in (1.0, 0.0):
        syn = [feats([d for d, *_ in sample_session(prof, ["/a"], random.Random(s), growth_scale=scale)][1:]) for s in range(300)]
        syn = [x for x in syn if x]
        print(f"\n[합성 에이전트 growth_scale={scale}] 세션 {len(syn)}  slope AUC {auc([x['slope'] for x in syn], [h['slope'] for h in hum]):.3f}"
              f"  cv AUC {auc([x['cv'] for x in syn], [h['cv'] for h in hum]):.3f}")


if __name__ == "__main__":
    main()
