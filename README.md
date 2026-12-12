# traffic-persona-lab — 일반화된 트래픽 재현기

사이트별 로그를 그대로 베끼는 트래픽 재현기는 범용성이 없다. [api-defense-lab](https://github.com/zeldaim/api-defense-lab)의 `traffic/lab_traffic.py`가 그 예시 — DVRA 전용이라 다른 앱(petclinic, 관세청 웹 등)에 쓰려면 매번 다시 짜야 한다. 이 레포는 **앱에 맞춰 손으로 짜지 않아도 되는, 일반화된 합성 트래픽 생성기**를 목표로 한다.

> **v1 완성 (2026-11-25)** — `generator/gen.py` 로 OpenAPI 명세 하나만 주면 실제 HTTP 트래픽을 쏜다. "완벽히 검증된 모델"은 아니다 — 알려진 한계는 아래 참고.
> **독립 평가로 쓴 첫 사례**: api-defense-lab의 "정답지·평가 트래픽이 같은 출처"라는 순환 평가 우려를, 이 생성기로 보낸 정상 트래픽(20명·100건)이 **오탐 차단 0건**인 걸로 확인했다 — [docs/results/api-defense-lab-independent-eval_2026-11-25.md](docs/results/api-defense-lab-independent-eval_2026-11-25.md).

## 빠르게 써 보기

```
python generator/gen.py <openapi.json 경로> --base-url http://<대상> --users 5 [--send]
```

`--send` 없이 돌리면 전송 없이 세션 로그만 찍는다(기본, 안전). `model/spec_walk.py`(명세 → 상태) + `generator/priors.py`(페르소나별 전이확률) + `generator/timing.py`(ClarkNet·NASA 교차검증된 로그정규 몸통) 세 조각을 엮은 것이다.

## v1의 알려진 한계 (숨기지 않음)

- **전이확률(`priors.py`)은 실측이 아니라 손으로 정한 기본값이다.** 어떤 앱의 실제 라벨링 트래픽으로도 아직 학습 안 됨 — `model/markov_mixture.py`(EM)로 다시 배우는 게 다음 단계.
- ~~인증을 전혀 처리하지 않는다~~ **해결됨 (`generator/auth.py`)** — 처음엔 로그인 없이 보호된 경로를 반복 요청하는 `browse` 세션이 **기존 `agent` 탐지 룰(lab_block)에 실제로 걸렸다.** 명세에서 회원가입·로그인 경로를 추측해(경로에 'regist'·'token'/'login', 필수 필드는 스키마에서 읽어 채움) 토큰을 받아 붙이는 `auth.py`를 추가한 뒤 api-defense-lab에 다시 돌려 확인 — GET이 전부 200이 되고 오탐도 사라졌다. **단, OAuth2 password 류 패턴만 추측한다** — HMAC·API 키 인증(예: reservoir-rtu-lab)은 아직 못 받고, 세션마다 이유를 보고한다.
- **쓰기(POST/PUT/PATCH/DELETE) 상태는 실제로 전송 안 한다.** 명세에 요청 본문 예시가 없어 뭘 보내야 할지 모른다 — 시뮬레이션 로그로만 남긴다.
- **타이밍 절대값은 1995년 다이얼업 시대 수치다** (`timing.py` 의 `speed_scale`로 보정하지만, 어떤 배율이 "지금 웹"에 맞는지는 검증 안 됨).

## 에이전트 페르소나 (2026-11-30) - 실측 프로필로 만든 AI 에이전트 트래픽

`generator/agent_persona.py` 는 사람 페르소나(goal · browse)와 달리 **관측한 분포**를 쓴다. 프로필 `profiles/agent_profile_qwen7b.json` 은 [reservoir-rtu-lab](https://github.com/zeldaim/reservoir-rtu-lab) 의 `ml/agent/extract_profile.py` 가 로컬 LLM(Qwen2.5 7B) 에이전트를 내 랩 서버에 44번 돌려 뽑은 것이다 (두 레포를 코드로 묶지 않고 JSON 만 넘긴다).

| 프로필에서 읽는 값 | 관측 |
|---|---|
| 요청 간격 | 로그정규 중앙값 1.2초 (p10 0.5초 · p90 3.3초) - LLM 추론 시간이 섞여 있다 |
| 응답 상태 | 404 65% · 401 22% · 200 10% - 사전 경로를 짐작해 던진다 |
| 세션 길이 | 11~30건 (중앙 16) |

시험 3개(간격 중앙값 · 404 성향 · 세션 길이)가 프로필 분포를 재현하는지 본다 (`generator/test_agent_persona.py`, 통과). **한계:** 7B 모델 하나 · 한 프롬프트의 행동이라 다른 모델(특히 더 영리한 모델)에는 일반화하지 않는다. 이 합성 트래픽으로 탐지기를 학습하기 전에 실제 에이전트 로그와 분포를 비교(재현도 검증)해야 한다 - 아직 안 했다.

## 문제의식

트래픽을 "탐색"(다음에 뭘 부르나)과 "타이밍"(언제 부르나)으로 나눈다.

- **탐색**은 앱마다 다르다 — OpenAPI 명세에서 자동으로 뽑고, **페르소나(잠재 유형)를 조건으로 거는 마르코프 체인 혼합모델**로 다음 호출을 예측한다. 전체 인구는 다양해 보여도 유형 하나 안에서는 패턴이 예측 가능해진다("필연적"은 과장이고, 정확히는 엔트로피가 줄어든다).
- **타이밍**(요청 간격·세션 길이)은 앱과 무관하게 실제 웹 트래픽 특성화 연구에서 가져와 일반화한다.

## 검증 1 — 보유 실데이터는 부적합했다 (2026-11-25)

처음 계획은 팀 프로젝트의 실 로그(`shadow_api_monitoring` 레포, `teamweb_labeled_2026-11-11`)를 "실제 인간 행동" 비교군으로 쓰는 것이었다. **틀렸다** — 그 로그의 정상 트래픽 자체가 정상 트래픽 생성기(manifest 8개)가 만든 **합성 트래픽**이었다 (고유 출발지 9개, 세션 하나가 요청 414,722건까지 감 — 사람이 아니라 스크립트). 그래서 공개 데이터셋([Internet Traffic Archive](https://ita.ee.lbl.gov/html/traces.html)의 ClarkNet-HTTP, 1995년 실제 이용자 9만 명)으로 바꿔 비교했다.

결과와 수치는 [docs/results/clarknet_vs_teamweb_2026-11-25.md](docs/results/clarknet_vs_teamweb_2026-11-25.md).

## 재현

```
python analysis/http_log_stats.py <access_log_path>
```

ClarkNet-HTTP 받기(자유 재배포 명시됨, [출처](https://ita.ee.lbl.gov/html/contrib/ClarkNet-HTTP.html)):
```
curl -o clarknet_aug28.gz ftp://ita.ee.lbl.gov/traces/clarknet_access_log_Aug28.gz
gunzip clarknet_aug28.gz
```

**주의:** NASA-HTTP는 "일반적인 트래픽 패턴 분석 이상은 하지 말 것"이라는 이용 제한이 있어 세션 단위 분석에는 안 쓴다. teamweb 처럼 민감할 수 있는 로그(평문 비밀번호 등)는 절대 이 레포에 커밋하지 않는다 — `.gitignore` 참고.

## 참고문헌

- Barford & Crovella, *Generating Representative Web Workloads for Network and Server Performance Evaluation* (SIGMETRICS 1998) — SURGE
- Wilson, *What Were They Thinking: Modeling Think Times for Performance Testing* (CMG)
- Harchol-Balter et al., NSDI 2006 — open vs closed 워크로드 모델
- **Cadez, Heckerman, Meek et al., *Model-Based Clustering and Visualization of Navigation Patterns on a Web Site* (Data Mining and Knowledge Discovery, 2003)** — 마르코프 체인 혼합모델 + EM, 이 프로젝트의 핵심 참고
- Gallaugher & McNicholas, arXiv:1802.04849 — 연속시간 마르코프 혼합모델로 확장

## 진행 상황 (2026-11-25)

- [x] **로그정규 피팅 정량화** (`analysis/lognormal_fit.py`, scipy 없이 직접 구현) — ClarkNet 몸통(10~75분위)은 로그정규와 잘 맞지만(KS D=0.128), **꼬리(99분위)는 실측 786초 vs 이론 259초로 크게 벌어짐**. Wilson 논문이 경고한 대로 "긴 간격 = 방치·포기된 세션"일 가능성. 몸통과 꼬리를 다른 모델로 다뤄야 할 수 있음.
- [x] **Cadez et al. 방식 마르코프 혼합모델 프로토타입** (`model/markov_mixture.py` + `model/test_markov_mixture.py`) — 합성 데이터(구매자 vs 둘러보기 두 페르소나)로 EM이 실제 숨겨진 유형을 **군집 정확도 87%**로 복원, 전이확률도 실제값에 근접(0.8→0.721, 0.9→0.892). 작은 규모에서 설계가 작동함을 확인.
- [x] **명세 기반 탐색 뼈대** (`model/spec_walk.py`) — OpenAPI 명세를 상태 집합으로 자동 변환. **api-defense-lab(21개 상태)과 reservoir-rtu-lab(6개 상태) 양쪽에서 코드 수정 없이 포팅 확인** — "앱마다 재현기를 다시 짠다"는 원래 문제를 실제로 풀었다는 첫 증거.

## 다음

- [x] ~~인증 처리~~ — `generator/auth.py`, api-defense-lab에서 확인 완료 (OAuth2 password 류만, HMAC·API 키는 아직)
- [x] reservoir-rtu-lab(HMAC 인증)에 돌려서 확인 — **예상대로 로그인 경로를 못 찾는다고 정직하게 보고함.** 그런데 새 문제를 발견: `{site_id}` 같은 경로 변수를 안 채워서 보낸 요청(`GET /api/v1/sites` 등)이 **RTU 자체의 숨은 API 탐지기(6단계)에 `SHADOW_API_PROBE`로 잡혔다** — api-defense-lab의 인증 오탐과 같은 종류의 문제 (생성기가 비현실적이면 탐지기가 공격으로 착각)
- [x] ~~경로 변수 채우기~~ (`{site_id}`, `{order_id}` 등) — `spec_walk.py`가 path parameter 스키마(타입)를 같이 뽑고, `gen.py`의 `fill_path()`가 타입에 맞는 값으로 채운다. api-defense-lab에서 nginx 로그로 실제 전송된 URL(`/orders/29` 등)까지 확인. 실제 존재하는 ID는 모르니 404는 여전히 나지만(정상), "경로 형태 자체가 명세 밖"으로는 더는 안 보인다.
- [x] 발견한 김에 버그 하나 더 고침 — `auth.py`가 회원가입이 "이미 등록됨"으로 실패하면 로그인도 안 해 보고 바로 포기하고 있었다. 같은 시드로 재실행하면 실제로 이 경로를 탐(계정이 이미 있으니까) → 가입 실패해도 로그인은 항상 시도하도록 수정
- [x] **버그 하나 더** — `auth.py`의 회원가입·로그인 요청에 `X-Client-IP`가 빠져 있어서, 여러 세션의 로그인 시도가 전부 같은 접속 IP로 보였다. api-defense-lab 독립 평가 중 20명이 한 IP로 뭉쳐 "BOLA 의심"으로 차단되면서 발견 — 세션별 IP를 넘기도록 고치고, 고친 뒤 20명·100건·오탐 0건으로 재확인했다 ([결과](docs/results/api-defense-lab-independent-eval_2026-11-25.md))
- [ ] HMAC·API 키 같은 다른 인증 방식도 지원 (위 발견 뒤 우선순위 내림 — 경로 변수부터)
- [ ] 쓰기 상태도 실제 전송 — 명세의 요청 본문 스키마에서 최소한의 유효 payload를 자동 생성
- [~] `priors.py`의 손으로 정한 전이확률을 `markov_mixture.py`(EM)로 실측 라벨링 트래픽에서 다시 학습 — **에이전트 쪽은 완료**(로컬 LLM 에이전트 64세션 · 전이 1,145건: 학습한 마르코프가 균등 · 빈도 기준을 이김(**단 직전 반복 기준선은 덜 크게 이기고, 이득 상당 부분이 자기 전이이며, 모델을 바꾸면 떨어진다 - 12-11 아래**), 단 EM 혼합 2 · 3 유형은 1유형보다 낫지 않아 숨은 유형 근거 없음, [결과](docs/results/agent_transitions_em_2026-11-30.md)). **사람 쪽은 실측 라벨링 데이터가 없어 아직**(합성으로 EM 을 돌리면 순환)
- [x] 꼬리가 두꺼운 이유 확인 — 세션 경계(GAP_S)를 60초~2시간으로 바꿔 가며 분석한 결과, **몸통(중앙값 4~5초, sigma 1.0~1.2)은 안정적이고 꼬리는 GAP_S 에 거의 비례해 늘어난다**(꼬리 초과율 1.4배 → 27.5배). 이 데이터로는 "진짜 다른 분포"라고 말할 근거가 없다. [docs/results/gap_sensitivity_2026-11-30.md](docs/results/gap_sensitivity_2026-11-30.md)
- [x] **반복 기준선 + 모델 단위 폴드 (2026-12-11)** - (12-12 v2 가 일부 정정 - 아래) "순서에는 구조가 있다"가 반복 이상인지, 모델을 바꿔도 유지되는지 확인. 결과: 직전 반복 기준선(-1.861)보다 마르코프(-1.436)가 낫지만 전이의 59%가 자기 전이이고, 자기 전이를 빼면 우연 수준(-2.68 대 -2.94)이며, 모델을 통째로 빼면 -1.617 로 떨어진다. **"하니스가 행동을 정한다"는 가설은 판정 불가**(하니스를 고정했고 모델 · 프롬프트 · 학습량이 섞임, [오류 정리](docs/notes/우리_생각의_오류_2026-12-11.md)) 모델 · 프롬프트 효과가 섞인 데이터라 분리하려면 같은 프롬프트에서 모델만 바꾼 로그가 더 필요하다. [결과](docs/results/agent_baselines_model_fold_2026-12-11.md) · **[실험 아이디어를 어떻게 도출했나](docs/notes/실험_도출과정_2026-12-11.md)** (외부 동향 글에서 질문을 얻고, 두 번 방향을 고친 과정)
- [x] **우리 생각의 오류 정리 (2026-12-11)** - 위 실험을 하며 틀린 곳 12가지(층 혼동 · 외부 글 전제 · 판정 기준 과장 · 모델 폴드 교란 · 하니스를 고정하고 하니스 효과를 시험함 등)와 그림 4개. 결론 문장을 "지지되지 않음"에서 "판정 불가"로 고쳤다. [오류 정리](docs/notes/우리_생각의_오류_2026-12-11.md)
- [x] **기준선 v2 · 생각 시간 증가 (2026-12-12)** - 12-11 오류 정리의 고칠 것 1 · 2 · 4 · 5: 어휘를 학습 폴드로만, 비자기 전이를 재정규화해 비교, 시드 20회, **판정 기준을 먼저 커밋하고**(`e6959e0`) 돌림. 결과: 반복이 아닌 전이에도 순서 구조가 있다(markov − unigram +0.56, 20/20 시드) · 모델을 빼도 남는다(+0.32~+0.43) → 12-11 의 "반복이 아닌 전이는 거의 못 맞힌다"를 철회. 단 어휘 누수 질문(Q1)은 기준을 잘못 세워 판정 불가(어휘가 다르면 `OTHER` 가 뭉쳐 절대 우도를 비교할 수 없음). **새 발견: 아키텍처가 트래픽에 보일 통로는 경로가 아니라 간격** - qwen 의 생각 시간은 10단계마다 ×1.9(세션 96% 가 증가), 그런데 같은 밀집 구조인 llama 는 ×1.06 이라 구조만으로는 정해지지 않는다. `agent_persona.py` 에 `think_growth`(프로필) · `growth_scale` 을 넣어 재현기에 반영. [결과](docs/results/agent_baselines_v2_2026-12-12.md)
- [x] **간격 특징으로 사람 vs 에이전트 (2026-12-12)** - 실제 사람(ClarkNet 6,614세션)과 비교(`ml/agent/logs_human` 은 합성이라 순환이어서 안 씀), 크기 무관 특징만, 기준 선커밋(`91782a8`). **변동계수는 분리력 0.89**(에이전트가 훨씬 고름), **기울기는 qwen 0.71 · llama 0.57 이고 기울기를 지운 합성 에이전트는 0.49 로 회피됨** → 아키텍처 동향에서 온 특징(기울기)은 약하고, 쓸모 있는 것은 '고른 간격'. 단 1995 열람 vs 2026 API 탐색이라 과업 차이가 섞임. [결과](docs/results/human_vs_agent_timing_2026-12-12.md)
- [~] **밀집 vs 하이브리드 어텐션 (2026-12-12)** - 같은 계열 3B(`granite4:micro` vs `micro-h`), 기준 선커밋(`01073d5`). 밀집 15세션: 토큰당 생성 시간이 컨텍스트 1k 마다 +0.34ms(95% 구간 0 제외, 내 예측과 반대)지만 크기는 7% 안팎이고, **정정: 생각 시간 증가는 재촉(도구 안 부름 → 다시 묻기) 비율 증가가 만든 것 - 재촉 없는 응답만 보면 qwen ×1.86 → ×0.86**. 하이브리드는 이 PC 메모리(15.6GB)에서 3세션 만에 중단돼 **판정 불가**. [결과](docs/results/arch_dense_vs_hybrid_2026-12-12.md)
