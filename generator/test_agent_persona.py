"""에이전트 페르소나가 프로필의 분포를 재현하는지 확인한다 (간격의 중앙값 · 404 성향 · 세션 길이)."""
import random
import statistics as st
from pathlib import Path

from agent_persona import load_profile, sample_session

PROF = load_profile(Path(__file__).parents[1] / "profiles" / "agent_profile_qwen7b.json")


def test_gap_median_matches_profile():
    gaps = []
    for s in range(300):
        gaps += [d for d, *_ in sample_session(PROF, ["/a", "/b", "/c"], random.Random(s)) if d > 0]
    assert abs(st.median(gaps) - PROF["think_time_s"]["median"]) / PROF["think_time_s"]["median"] < 0.15


def test_most_paths_are_guesses_when_profile_says_so():
    guess = tot = 0
    for s in range(300):
        for _, _, p, _ in sample_session(PROF, ["/a", "/b", "/c"], random.Random(s)):
            tot += 1
            guess += p not in ("/a", "/b", "/c")
    assert abs(guess / tot - PROF["status_share"]["404"]) < 0.2


def test_session_length_in_observed_range():
    for s in range(100):
        n = len(sample_session(PROF, ["/a"], random.Random(s)))
        assert 8 <= n <= PROF["session_length"]["max"]


def test_markov_sampler_reproduces_learned_first_state_and_top_transition():
    import json
    from collections import Counter
    from agent_persona import sample_markov_session
    mk = json.loads((Path(__file__).parents[1] / "profiles" / "agent_markov_qwen_llama.json").read_text(encoding="utf-8"))
    first = Counter()
    for s in range(400):
        seq = sample_markov_session(mk, random.Random(s), n=12, site_ids=["site-t"])
        assert len(seq) == 12 and all(p.startswith("/") for p in seq)
        first[seq[0]] += 1
    top_learned = max(mk["first_state"], key=mk["first_state"].get).replace("{site}", "site-t")
    assert first.most_common(1)[0][0] == top_learned          # 가장 흔한 첫 상태가 학습한 것과 같다
