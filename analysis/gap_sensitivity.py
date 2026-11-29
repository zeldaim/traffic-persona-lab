#!/usr/bin/env python3
"""세션 경계(GAP_S) 민감도 분석 - ClarkNet 의 요청 간격 분포에서 '꼬리가 두꺼운 것'이 경계 정의 때문인지 보는 분석.

방법: 같은 로그에 GAP_S 를 60초 ~ 2시간으로 바꿔 가며 세션을 나누고, 세션 안 요청 간격(think-time)의 분포를 본다.
  - 몸통 적합: 간격의 하위 90% 로 로그정규(mu, sigma)를 맞춘다 (꼬리가 적합을 끌고 가지 않게).
  - 꼬리 초과율: 실제 99 분위 / 몸통 적합이 예측하는 99 분위. 1 에 가까우면 꼬리가 로그정규 안이고, 크면 더 두껍다.
GAP_S 가 커질수록 더 긴 간격이 '세션 안'으로 들어오므로 꼬리는 정의상 늘어난다. 그 늘어남을 빼고도 꼬리가 로그정규보다 두꺼운지가 질문이다.
  python gap_sensitivity.py <access_log(.gz)>
표준 라이브러리만 쓴다.
"""
import gzip
import math
import statistics
import sys
from http_log_stats import LINE
from collections import defaultdict
from datetime import datetime

def parse(path):
    by = defaultdict(list)
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="latin-1") as f:
        for line in f:
            m = LINE.match(line)
            if m:
                try:
                    by[m.group(1)].append(datetime.strptime(m.group(2), "%d/%b/%Y:%H:%M:%S %z").timestamp())
                except ValueError:
                    pass
    return by

def gaps_for(by, gap_s):
    gaps, nsess = [], 0
    for ts in by.values():
        ts.sort()
        nsess += 1
        for a, b in zip(ts, ts[1:]):
            d = b - a
            if d <= gap_s:
                if d > 0:
                    gaps.append(d)
            else:
                nsess += 1
    return gaps, nsess

def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]

by = parse(sys.argv[1])
print(f"호스트 {len(by)}  요청 {sum(len(v) for v in by.values())}")
print(f"{'GAP_S':>6} {'세션':>8} {'간격수':>9} {'중앙(s)':>8} {'p90':>7} {'p99':>8} {'mu(몸통)':>9} {'sigma':>6} {'예측p99':>8} {'꼬리초과율':>9}")
for gap_s in (60, 300, 600, 1800, 3600, 7200):
    g, ns = gaps_for(by, gap_s)
    body = sorted(g)[: int(0.9 * len(g))]
    lg = [math.log(x) for x in body]
    mu, sd = statistics.mean(lg), statistics.pstdev(lg)
    # 하위 90% 로 자른 표본의 평균 · 표준편차는 절단 때문에 작아진다 -> 절단 정규의 간단한 보정은 하지 않고, 몸통 적합의 p99 예측을 하한 기준으로만 쓴다
    pred99 = math.exp(mu + 2.326 * sd)
    print(f"{gap_s:>6} {ns:>8} {len(g):>9} {q(g, .5):>8.1f} {q(g, .9):>7.1f} {q(g, .99):>8.1f} {mu:>9.2f} {sd:>6.2f} {pred99:>8.1f} {q(g, .99) / pred99:>9.2f}")
