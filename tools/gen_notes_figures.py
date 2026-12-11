#!/usr/bin/env python3
"""docs/notes 용 그림 4개를 SVG 로 만든다 (표준 라이브러리만).  python tools/gen_notes_figures.py"""
from pathlib import Path
from xml.sax.saxutils import escape
OUT = Path(__file__).resolve().parents[1] / "docs" / "img"
FONT = "'Malgun Gothic','Noto Sans CJK KR','Apple SD Gothic Neo',sans-serif"
C = dict(ink="#1f2937", mute="#6b7280", line="#9ca3af", blue="#dbeafe", blueb="#2563eb", green="#dcfce7", greenb="#16a34a",
         red="#fee2e2", redb="#dc2626", amber="#fef3c7", amberb="#d97706", gray="#f3f4f6", white="#ffffff")

class S:
    def __init__(s, w, h, title):
        s.w, s.h, s.o = w, h, []
        s.o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="{FONT}">'
                   f'<title>{escape(title)}</title><rect width="{w}" height="{h}" fill="#ffffff"/>'
                   '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                   f'<path d="M0 0L10 5L0 10z" fill="{C["ink"]}"/></marker>'
                   f'<marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                   f'<path d="M0 0L10 5L0 10z" fill="{C["redb"]}"/></marker></defs>')
    def box(s, x, y, w, h, fill, stroke, lines, size=14, bold=False, dash=False, ink=None):
        s.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.6"'
                   + (' stroke-dasharray="6 4"' if dash else '') + '/>')
        if isinstance(lines, str): lines = [lines]
        n = len(lines); lh = size + 5; y0 = y + h / 2 - (n - 1) * lh / 2 + size * 0.35
        for i, t in enumerate(lines):
            s.o.append(f'<text x="{x + w/2}" y="{y0 + i*lh}" font-size="{size}" text-anchor="middle" fill="{ink or C["ink"]}"'
                       + (' font-weight="bold"' if bold and i == 0 else '') + f'>{escape(t)}</text>')
    def text(s, x, y, t, size=14, anchor="start", color=None, bold=False):
        s.o.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color or C["ink"]}"'
                   + (' font-weight="bold"' if bold else '') + f'>{escape(t)}</text>')
    def arrow(s, x1, y1, x2, y2, color=None, dash=False, w=2, red=False):
        s.o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{C["redb"] if red else (color or C["ink"])}" stroke-width="{w}"'
                   + (' stroke-dasharray="7 5"' if dash else '') + f' marker-end="url(#{"ar" if red else "a"})"/>')
    def save(s, name):
        (OUT / name).write_text("\n".join(s.o) + "\n</svg>\n", encoding="utf-8")

# ---------------- 그림 1: 두 층의 '수렴' ----------------
def fig1():
    s = S(1000, 560, "수렴이 확인된 층과 요청 트래픽을 만드는 층")
    s.text(500, 32, "우리가 한 연결: 왼쪽의 '수렴'이 오른쪽(트래픽)을 설명할 것이라고 봤다", 17, "middle", bold=True)
    s.text(150, 70, "모델 내부 - 수렴이 문헌으로 확인된 층", 14, "middle", C["greenb"], True)
    for i, (a, b) in enumerate([("어텐션", "하이브리드 3:1 · DSA 희소"), ("잔차 연결", "mHC · AttnRes (표준 잔차의 대체안)"), ("옵티마이저", "Muon 계열 (Moonlight · GLM-5 · V4)")]):
        s.box(20, 85 + i * 80, 260, 66, C["green"], C["greenb"], [a, b], 12, True)
    s.text(850, 70, "요청 패턴을 만드는 층 - 수렴 근거 없음", 14, "middle", C["redb"], True)
    for i, (a, b) in enumerate([("프롬프트 · 지시문", "무엇을 하라고 했나 (s1 · s2 · s3)"), ("하니스 · 도구", "agent.py 의 도구 호출 루프, 재시도"), ("모델 가중치 · 샘플링", "어떤 경로를 고르나 (모델마다 다름)")]):
        s.box(720, 85 + i * 80, 260, 66, C["red"], C["redb"], [a, b], 12, True)
    s.box(360, 405, 280, 70, C["gray"], C["line"], ["HTTP 요청 트래픽", "경로 순서 · 간격 · 반복"], 14, True)
    # 왼쪽 -> 트래픽 (점선, 약함 / 미확인)
    s.arrow(150, 330, 380, 420, C["line"], dash=True)
    s.text(70, 395, "영향 미확인", 12, "start", C["mute"])
    s.text(70, 411, "(비용 · 안정성 층)", 12, "start", C["mute"])
    # 오른쪽 -> 트래픽 (굵은 실선)
    s.arrow(850, 321, 620, 405, w=4)
    s.text(790, 390, "직접 결정", 12, "end", C["ink"], True)
    # 가운데 : 인터페이스 표준
    s.box(340, 150, 320, 110, C["amber"], C["amberb"], ["MCP · AGENTS.md (2025-12 AAIF)", "도구 연결 방식 · 지시문 형식의 표준", "= 인터페이스 수렴, 행동 수렴 아님"], 13, True)
    s.arrow(660, 205, 718, 205, C["amberb"])
    s.text(500, 295, "수렴한 것은 '연결 방식'이지 '무엇을 부르는가'가 아니다", 12, "middle", C["amberb"])
    s.box(120, 495, 760, 48, C["white"], C["redb"], "오류 1: 왼쪽 층의 수렴을 근거로 오른쪽 층의 결과(에이전트 성향)가 모일 것이라고 봤다 -> 층을 갈라야 했다", 13, False, True)
    s.save("notes_convergence_layers.svg")

# ---------------- 그림 2: 하이브리드 모델 구조 ----------------
def fig2():
    s = S(1000, 620, "하이브리드 어텐션 블록과 희소 어텐션 인덱서")
    s.text(500, 30, "'선형 어텐션이 기본값'이 아니라 '하이브리드가 기본값' (Kimi Linear · Qwen3-Next)", 16, "middle", bold=True)
    s.text(20, 62, "[블록 x 12]  3 : 1 로 반복  (녹색 점선 = 잔차 경로)", 14, bold=True)
    ys = [80, 160, 240, 320]
    names = [("선형 어텐션 층 1", "KDA (Kimi) / Gated DeltaNet (Qwen)", C["blue"], C["blueb"]),
             ("선형 어텐션 층 2", "고정 크기 상태로 기록 압축 - 싸지만 표현력 약함", C["blue"], C["blueb"]),
             ("선형 어텐션 층 3", "KV 캐시가 시퀀스 길이에 따라 늘지 않음", C["blue"], C["blueb"]),
             ("풀 어텐션 층 (4번째마다)", "Kimi: MLA  /  Qwen: Gated Attention - 정확한 검색 복원", C["red"], C["redb"])]
    for y, (a, b, f, st) in zip(ys, names):
        s.box(60, y, 430, 62, f, st, [a, b], 12, True)
    for i in range(3): s.arrow(275, ys[i] + 62, 275, ys[i + 1], w=2)
    s.o.append(f'<path d="M 40 100 L 40 360 Q 40 390 60 390 L 275 390" fill="none" stroke="{C["greenb"]}" stroke-width="2.4" stroke-dasharray="6 4" marker-end="url(#a)"/>')
    s.box(60, 405, 430, 50, C["green"], C["greenb"], ["층마다 합치는 방식: 표준 잔차 / mHC / AttnRes", "(수렴이 아니라 후보가 갈라지는 지점)"], 12, True)
    s.box(60, 470, 430, 60, C["gray"], C["line"], ["풀 어텐션 : 선형 = 1 : 3 -> 4층 중 1층은 항상 남김", "순수 선형으로 간 모델은 이 조사에서 확인되지 않음"], 12, True)
    # DSA
    s.text(530, 62, "DeepSeek 희소 어텐션 (DSA) - MLA 위에 구현", 14, bold=True)
    s.box(540, 80, 190, 56, C["amber"], C["amberb"], ["현재 질의 토큰", "q"], 12, True)
    s.box(540, 190, 190, 70, C["blue"], C["blueb"], ["lightning indexer", "이전 모든 토큰을 가볍게 채점", "(그래도 길이 L 에 L^2 비례)"], 12, True)
    s.box(540, 315, 190, 56, C["blue"], C["blueb"], ["상위 k 개 선택", "(예: k=2048)"], 12, True)
    s.box(540, 425, 190, 70, C["red"], C["redb"], ["본 어텐션", "선택된 k 개만 계산", "L^2 -> L x k"], 12, True)
    s.arrow(635, 136, 635, 190); s.arrow(635, 260, 635, 315); s.arrow(635, 371, 635, 425)
    s.box(750, 190, 245, 140, C["white"], C["line"], ["읽는 법", "두 방식은 경쟁이 아니라 결합:", "Kimi 는 선형 + MLA,", "DeepSeek 은 MLA + 희소 선택,", "GLM-5 는 DSA 채택"], 12, True)
    s.box(750, 345, 245, 150, C["white"], C["redb"], ["의견글과 달랐던 점", "1) 선형 '기본값' -> 하이브리드", "2) 'DeepSeek 만 MLA' 는 예외 아님", "   (Kimi 풀 층 · DSA 도 MLA 기반)", "3) Muon '네 곳 모두' -> 근거 강도 다름"], 12, True, True)
    s.text(500, 590, "출처: arXiv 2510.26692 · 2512.02556 · 2412.06464, Raschka 구조 정리 (docs/notes 7절). 구조 명칭은 그림용 단순화.", 11, "middle", C["mute"])
    s.save("notes_hybrid_attention.svg")

# ---------------- 그림 3: 실험 설계와 교란 ----------------
def fig3():
    s = S(1000, 640, "에이전트 로그 실험 설계와 교란")
    s.text(500, 30, "실험 설계: 하니스는 고정, 모델과 프롬프트가 섞여 있다", 17, "middle", bold=True)
    s.box(20, 60, 200, 90, C["gray"], C["line"], ["하니스 (고정)", "agent.py (ollama 도구 호출 루프)", "우리가 직접 만든 것 1종"], 12, True)
    for i, (a, b, f, st) in enumerate([("qwen2.5:7b", "44세션 (logs · spec · token 혼합)", C["amber"], C["amberb"]),
                                         ("llama3.1:8b", "17세션 (s1 · s2 · s3)", C["blue"], C["blueb"]),
                                         ("mistral 7b", "2세션 (모델 폴드에서 제외)", C["red"], C["redb"])]):
        s.box(260, 60 + i * 72, 250, 62, f, st, [a, b], 12, True)
    s.arrow(220, 105, 258, 91); s.arrow(220, 105, 258, 163); s.arrow(220, 105, 258, 235)
    s.box(550, 60, 180, 140, C["gray"], C["line"], ["프롬프트 조건", "s1 구조 모름", "s2 구조 앎", "s3 유효 토큰 보유", "(qwen 에서는 일부만)"], 12, True)
    s.arrow(510, 91, 548, 110, dash=True)
    s.box(770, 60, 215, 140, C["gray"], C["line"], ["상태 만들기", "경로 정규화 -> 상위 18 + OTHER", "어휘를 전체 데이터로 고름", "(시험 모델 경로가 어휘에 들어감)"], 12, True)
    s.arrow(730, 130, 768, 130)
    s.text(20, 296, "평가 두 가지", 15, bold=True)
    s.box(20, 308, 460, 112, C["green"], C["greenb"], ["A. 세션 단위 5겹", "같은 모델 세션이 학습과 시험에 섞임", "-> '이 랩의 이 설정' 안에서의 예측력", "persist -1.861 / markov1 -1.436"], 13, True)
    s.box(520, 308, 465, 112, C["red"], C["redb"], ["B. 모델 단위 (leave-one-model-out)", "한 모델을 통째로 시험, 나머지로 학습", "-> 모델 효과를 보려는 시험", "persist -1.863 / markov1 -1.617"], 13, True)
    s.box(20, 437, 965, 80, C["amber"], C["amberb"], ["교란: B 에서 '모델'을 빼면 '프롬프트 조건'과 '학습 세션 수'도 같이 빠진다",
                                                     "qwen 을 빼면 학습은 19세션 뿐 -> 하락이 모델 차이인지 데이터 부족인지 분리 불가"], 13, True, True)
    s.box(20, 535, 965, 80, C["white"], C["redb"], ["오류 2: '기각' 기준을 결과 전에 수치로 못 박지 않았다. 결과는 'persist 보다는 낫다'(지지 쪽)와 '반복 아닌 전이는 우연 이하'(기각 쪽)가 섞였다",
                                                     "-> 결론은 '기각'이 아니라 '지지되지 않음 + 판정 불가'가 맞다 (결과 문서 한계 절)"], 12, True, True)
    s.save("notes_experiment_design.svg")

# ---------------- 그림 4: 결과 막대 ----------------
def fig4():
    s = S(1000, 470, "퍼플렉서티 비교")
    s.text(500, 28, "다음 요청 예측 퍼플렉서티 (낮을수록 좋음)", 17, "middle", bold=True)
    data = {"세션 단위 5겹": [("uniform", 19.0), ("unigram", 9.6), ("persist", 6.4), ("markov1", 4.2)],
            "모델 단위 (한 모델 제외)": [("uniform", 19.0), ("unigram", 15.5), ("persist", 6.4), ("markov1", 5.0)]}
    colr = {"uniform": C["line"], "unigram": C["blueb"], "persist": C["amberb"], "markov1": C["greenb"]}
    base = 380; scale = 15
    for gi, (g, rows) in enumerate(data.items()):
        x0 = 60 + gi * 480
        s.text(x0 + 200, 62, g, 14, "middle", bold=True)
        for i, (n, v) in enumerate(rows):
            x = x0 + 20 + i * 95; h = v * scale
            s.o.append(f'<rect x="{x}" y="{base - h}" width="70" height="{h}" fill="{colr[n]}"/>')
            s.text(x + 35, base - h - 6, f"{v:.1f}", 13, "middle", bold=True)
            s.text(x + 35, base + 18, n, 12, "middle")
    s.o.append(f'<line x1="50" y1="{base}" x2="960" y2="{base}" stroke="{C["ink"]}"/>')
    s.box(40, 415, 920, 44, C["amber"], C["amberb"], ["읽는 법: persist(직전 반복)가 기준선. markov1 은 세션 단위 4.2 대 6.4, 모델 단위 5.0 대 6.4 로 앞서지만 격차가 줄어든다", "uniform -> persist 의 큰 하락(19 -> 6.4)은 '반복한다'는 성질이 설명한다. 순서 구조의 몫은 그 다음 한 칸"], 12, True)
    s.save("notes_results_perplexity.svg")

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig1(); fig2(); fig3(); fig4(); print("ok", OUT)
