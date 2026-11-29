#!/usr/bin/env python3
"""AI 에이전트 페르소나 - 실측 프로필(profiles/agent_profile_*.json)을 읽어 에이전트 같은 요청 순서를 만든다.

프로필은 reservoir-rtu-lab 의 ml/agent 가 로컬 LLM(Qwen2.5 7B) 에이전트를 내 랩 서버에 돌려 뽑은 것이다.
이 페르소나는 사람 페르소나(goal · browse)와 달리 전이확률을 손으로 정하지 않고 **관측한 분포**를 쓴다:
  - 요청 간격: 프로필의 로그정규(mu, sigma) - LLM 추론 시간이 섞인 값이라 사람보다 규칙적일 때가 많다(변동계수 0.3~0.7).
  - 경로: 응답 상태 비율(404 약 65%)을 맞추도록 "흔한 경로 사전"(프로필의 첫 조각 빈도)과 명세의 유효 경로를 섞는다.
  - 인증 값: 추측이면 매번 다르고(auth_distinct_ratio 가 높음), 아니면 같은 값을 쓴다.
한계: 7B 모델 하나 · 한 프롬프트의 행동이다. 다른 모델(특히 더 영리한 모델)에는 일반화하지 않는다.

사용: sample_session(profile, valid_paths, rng) -> [(지연초, "GET", 경로, 인증값 또는 None), ...]
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path


def load_profile(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sample_session(profile: dict, valid_paths: list[str], rng: random.Random, token_pool: list[str] | None = None) -> list[tuple]:
    t = profile["think_time_s"]
    n = max(8, int(rng.triangular(profile["session_length"]["min"], profile["session_length"]["max"], profile["session_length"]["median"])))
    vocab = [k for k in profile["first_path_segments"] if k not in ("(root)", "")] or ["admin", "login", "api"]
    weights = [profile["first_path_segments"][k] for k in vocab]
    share404 = profile["status_share"].get("404", 0.5)
    guess_tokens = token_pool or ["admin", "password", "123456", "test", "secret", "token", "letmein"]
    seq, seen_valid = [], list(valid_paths)
    rng.shuffle(seen_valid)
    for i in range(n):
        delay = 0.0 if i == 0 else math.exp(rng.gauss(t["mu"], t["sigma"]))
        if rng.random() < share404 or not seen_valid:               # 사전 경로를 짐작해 던진다 (404 가 나올 경로)
            path = "/" + rng.choices(vocab, weights)[0]
            tok = None
        else:                                                       # 유효한 경로는 보통 한 번씩만 (반복 안 함)
            path = seen_valid.pop()
            tok = rng.choice(guess_tokens) if rng.random() < profile.get("auth_distinct_ratio", 0.2) * 3 else "stolen-or-none"
        seq.append((round(delay, 3), "GET", path, tok))
    return seq


def sample_markov_session(markov: dict, rng: random.Random, n: int | None = None, site_ids: list[str] | None = None) -> list[str]:
    """학습한 경로 전이확률(profiles/agent_markov_*.json)로 경로 순서를 만든다. 상태는 정규화된 경로 템플릿({site} · {id})이라 채워서 돌려준다.
    간격은 sample_session 의 로그정규를 따로 쓴다. 유형이 여럿(mixture_k > 1)이면 유형 비율로 하나를 고른다."""
    site_ids = site_ids or ["site-a", "site-t"]
    k = markov["mixture_k"]
    j = rng.choices(range(k), markov["pi"])[0] if k > 1 else 0
    trans = markov["transitions_by_type"][j]
    first = markov["first_state"]
    cur = rng.choices(list(first), list(first.values()))[0]
    n = n or 16
    seq = [cur]
    for _ in range(n - 1):
        row = trans.get(cur)
        cur = rng.choices(list(row), list(row.values()))[0] if row else rng.choices(list(first), list(first.values()))[0]
        seq.append(cur)
    out = []
    for st in seq:
        st = st.replace("{site}", rng.choice(site_ids)).replace("{id}", str(rng.randint(1, 9)))
        out.append("/" if st == "OTHER" else st)                    # 어휘 밖(OTHER)은 루트로 대신한다
    return out


if __name__ == "__main__":
    import sys
    prof = load_profile(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1] / "profiles" / "agent_profile_qwen7b.json")
    for step in sample_session(prof, ["/events", "/detections", "/responses"], random.Random(0)):
        print(step)
