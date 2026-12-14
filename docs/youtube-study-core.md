# AD331 YouTube Resources — 핵심 내용 학습 노트

- 출처 코스: https://canvas.seattlecolleges.edu/courses/46129
- 출처 섹션: Modules → Readings and Video Resources (Page 10개 중 YouTube 링크 포함 6개 주제)
- 수집일: 2026-12-14
- 방법: Canvas 원문은 [`tech-interview-prep-all.md`](tech-interview-prep-all.md) Part 2에 저장. 이 문서는 영상 자막을 읽고 핵심만 재구성한 학습용 요약 — 자막 원문 복사 아님.
- 상태 표기: `available` = 2026-12-14 yt-dlp 메타데이터·자막 확인, `unavailable` = 같은 시각 확인 불가(링크는 보존)

## YouTube URL 목록

| # | Canvas 주제 | 영상 | 채널 | 길이 | 상태 |
| --- | --- | --- | --- | --- | --- |
| 1 | Tool Use, Function Calling & MCP | [MCP in 10 Minutes (Model Context Protocol + Free Lab)](https://www.youtube.com/watch?v=dyt-bhxrrbk) | KodeKloud | 11:03 | available |
| 2 | Autonomous Agent Architectures & State Machines | [LangGraph Tutorial - How to Build Advanced AI Agent Systems](https://www.youtube.com/watch?v=1w5cCXlh7JQ) | Tech With Tim | 46:48 | available |
| 3 | Multi-Agent Systems & Collaboration Patterns | [LangGraph Supervisor Agent: Multi-Agent Orchestration Walkthrough](https://www.youtube.com/watch?v=HonlBK19F1o) | AI Agent Guy | 14:56 | available |
| 4 | Multimodal AI & Modern User Experiences | [Generative UI with Next.js and the Vercel AI SDK](https://www.youtube.com/watch?v=xH3_l50r1g8) (Jack Herrington, Canvas 표기) | — | — | unavailable |
| 5 | Evaluation, Guardrails & LLM Reliability | [RAG Evaluation Using DeepEval & Confident AI — Full Tutorial](https://www.youtube.com/watch?v=402EyLS59ho) | Yash Patil | 28:57 | available |
| 6 | Production LLMOps: Observability, Caching & Deployment | [Getting Started with Phoenix: Tracing, Evals, and AI Observability](https://www.youtube.com/watch?v=R9K1uM8v-F8) (Arize AI, Canvas 표기) | — | — | unavailable |

주의: #1은 Canvas 링크 텍스트가 "Why MCP Really Is a Big Deal | Model Context Protocol with Tim Berglund"였으나, 현재 URL 영상 제목은 KodeKloud의 "MCP in 10 Minutes"로 바뀜. #4·#6은 Canvas에 걸린 링크 그대로 보존하고, 아래 핵심 내용은 Canvas Readings 본문 기준으로 정리.

---

## 1. MCP in 10 Minutes — Tool Use / Function Calling / MCP

영상: https://www.youtube.com/watch?v=dyt-bhxrrbk

### 핵심 개념

- **N×N 문제**: MCP 이전에는 LLM을 DB·캘린더·헬프데스크 등 외부 앱에 붙일 때마다 앱마다 별도 연동 구현이 필요했다. MCP는 연동을 한 번 표준 프로토콜로 쓰면 여러 클라이언트(M개 시스템)가 재사용하는 구조라, 구현은 N번만 하면 된다.
- **프로토콜이 핵심**: MCP의 본질은 코드가 아니라 통신 규약(protocol)이다. 프로토콜이 표준이라 남이 쓴 서버(예: HubSpot, Google Drive용 MCP 서버)를 신뢰할 수 있으면 그대로 재사용 가능.
- **MCP 이전 방식의 고통**: HR 앱 예시처럼, 모델이 앱 존재·엔드포인트·호출 방법·반환 데이터 형식을 모르므로 프롬프트에 전부 설명해야 하고, 모델이 문자열로 호출 지시를 내리면 호스트가 실제로 API를 호출해 결과를 다시 먹이는 일을 매번 직접 구현해야 한다.

### MCP 서버의 3요소 (인터뷰 단골)

| 구성 | 역할 | 판단 기준 |
| --- | --- | --- |
| **Resources** | 읽기 전용 데이터 접근 | 정적·읽기 전용이면 Resource (예: 공항 정보 DB) |
| **Tools** | 액션 수행, 상태 변경 | 예약·체크인처럼 상태를 바꾸면 Tool |
| **Prompts** | 상호작용 템플릿·가이드 | 상황별 지침 템플릿 (예: 최적 항공편 찾기, 결항 대응) |

### 동작 방식

- FastMCP 같은 프레임워크가 "서버가 있다 / 어떤 액션이 가능하다"를 추상화해서 알려주고, 실제 호출 실행은 서버 쪽이 처리한다. 개발자는 비즈니스 로직만 쓰면 된다.
- **Transport**: stdio는 같은 머신 로컬 프로세스 통신용, HTTP는 네트워크·원격 접근이 필요할 때(운영 배포) 선택.

### 실습 흐름 (flight booking 서버)

1. `uv init`으로 프로젝트 생성, `uv add "mcp[cli]"`로 SDK + MCP Inspector 설치 (uv는 Rust 기반 패키지 매니저, 문서 권장).
2. `@mcp.resource("file://airports")` — URI 스킴을 가진 읽기 전용 Resource.
3. `@mcp.tool` — `search_flights`, `create_booking` 등 액션 함수.
4. `@mcp.prompt` — `find_best_flights`, `handle_disruption` 템플릿.
5. Roo Code MCP 설정 JSON에 uv로 서버 파일 실행 커맨드 등록 후, "LAX→JFK 항공편 검색" 같은 요청으로 테스트.

### 시험·인터뷰 포인트

- "왜 커스텀 프롬프트 연동이 아니라 MCP인가?" → 호출 방법 설명과 실행 로직이 클라이언트마다 복붙되는 N×N 문제를 프로토콜 표준화로 제거하기 때문.
- "Resource와 Tool 구분 기준은?" → 읽기 전용·정적 데이터인가, 상태를 변경하는 액션인가.

---

## 2. LangGraph Tutorial — Autonomous Agent Architectures & State Machines

영상: https://www.youtube.com/watch?v=1w5cCXlh7JQ

### 핵심 개념

- LangGraph는 LangChain보다 저수준인 **오케스트레이션 프레임워크**. 에이전트의 흐름(어떤 단계로, 어떤 상태로 이동하는지)을 직접 제어할 때 쓴다. LangChain은 단순 에이전트에 쉽지만, 상태·단계가 많아지면 제어력이 부족하다.
- 그래프 구성 요소:
  - **State**: 단계마다 주고받는 공유 상태 (보통 `TypedDict`로 정의)
  - **Node**: 상태를 입력받아 갱신된 상태를 반환하는 함수
  - **Edge**: 노드 간 연결. 방향성 있는 일반 엣지와 조건부 엣지(conditional edge)가 있다.
  - **START / END**: 그래프 진입·종료 특수 지점. 항상 필요.
- 노드는 LLM 호출일 수도, 일반 파이썬 함수일 수도 있다. 노드가 상태 형식에 맞는 dict를 반환하면 프레임워크가 자동으로 상태에 병합한다.

### 단순 예제 — 챗봇 (START → chatbot → END)

1. 상태 정의: `messages: Annotated[list, add_messages]` — 반환된 메시지가 기존 리스트에 자동으로 추가되는 reducer 지정.
2. 노드 정의: `chatbot(state)`가 `llm.invoke(state["messages"])` 결과를 `{"messages": [reply]}`로 반환.
3. 그래프 조립: `StateGraph(State)` 빌더에 `add_node("chatbot", chatbot)`, `add_edge(START, "chatbot")`, `add_edge("chatbot", END)`, 마지막에 `compile()`해야 실행 가능해짐.
4. 실행: `graph.invoke({"messages": [{"role": "user", "content": user_input}]})` → 누적된 state에서 마지막 메시지 content 출력.
5. 그래프 시각화는 Jupyter 노트북에서 LangGraph 제공 이미지 유틸로 확인 가능 (구조 검증용).

### 복잡 예제 — classifier + router (조건부 라우팅)

흐름: START → classify → router → (therapist | logical) → END

1. 상태 확장: `message_type: str | None` 추가 (아직 분류 전이면 None).
2. 분류 스키마: Pydantic 모델 `MessageClassifier`의 필드를 `Literal["emotional", "logical"]` + `Field(description=...)`로 정의. 설명(description)이 모델이 값을 채우는 기준.
3. 분류 노드: `llm.with_structured_output(MessageClassifier)`로 구조화 출력 강제 → system prompt(분류 기준) + 마지막 user 메시지 → 결과를 `message_type`으로 반환해 상태 갱신.
4. 라우터 노드: `state.get("message_type", "logical")`로 읽고 기본값을 logical로 둠(분류 실패 시 폴백). emotional이면 `{"next": "therapist"}`, 아니면 `{"next": "logical"}` 반환.
5. 조건부 엣지: `add_conditional_edges("router", lambda state: state.get("next"), {"therapist": "therapist", "logical": "logical"})` — 반환 키와 노드 이름을 path map으로 분리해 연결.
6. therapist/logical 노드: 구조는 동일하고 system prompt만 다름 (공감·검증 vs 사실·논리). 실제 앱에서는 노드별 모델·도구를 다르게 줄 수 있다.
7. 실행 루프: 초기 상태 `messages=[], message_type=None`에서 시작해 입력을 state에 누적하고 `graph.invoke(state)` 결과를 다음 턴 입력으로 재사용, `exit` 입력 시 종료.

### 준비물 (영상 기준)

- `uv init`, `uv add python-dotenv langgraph "langchain[anthropic]" ipykernel`
- `.env`에 `ANTHROPIC_API_KEY`, `load_dotenv()` 후 `init_chat_model("claude-3-5-sonnet-latest")` — 모델 교체는 이 지점만 바꾸면 됨.

### 시험·인터뷰 포인트 / 주의점

- "왜 structured output인가?" → 자유 텍스트 분류는 파싱이 깨진다. Pydantic `Literal` + `with_structured_output`으로 허용 값을 강제해야 라우터가 안전하게 동작.
- 분류는 확률적이다. 영상에서도 "아버지 조언" 같은 입력이 의도와 다르게 emotional로 분류되는 사례가 나옴 → 기본값 폴백, 분류 기준 prompt 다듬기가 필요.
- checkpointing/영속성은 LangGraph의 장점으로 소개되지만, 이 튜토리얼 코드는 턴 간 상태를 while 루프 변수가 들고 있는 방식이다. 실제 장기 세션은 checkpointer를 붙이는 게 다음 단계.

---

## 3. LangGraph Supervisor Agent — Multi-Agent Systems

영상: https://www.youtube.com/watch?v=HonlBK19F1o

### 핵심 개념

- **Supervisor 패턴**: 사용자가 supervisor와만 대화하고, supervisor는 지휘자처럼 서브에이전트에게 부분 작업을 위임한다. 서브에이전트는 결과를 supervisor에게 돌려주고, supervisor가 공유 **State(단기 메모리)**를 갱신한 뒤 다음 담당을 정한다.
- 고정 순서 워크플로(sequential)와 달리, 누가 다음에 일할지를 supervisor LLM이 매 턴 결정하는 게 차이.

### 데모 시스템 (SEO 글 생성)

flow: supervisor → content planner(아웃라인) → research agent(Tavily 웹 검색 도구) → writer agent(본문) → publisher agent(Markdown 파일 저장)

- 각 에이전트는 "state를 받아 출력하고 supervisor에게 반환"하는 파이썬 함수. planner/writer는 LLM + system prompt, researcher는 LLM + 검색 도구, publisher는 LLM 없이 파일 저장만 하는 일반 함수 — LangGraph가 의견형 프레임워크가 아니라 오케스트레이션 도구라는 점을 보여주는 구성.
- 실행마다 session ID 생성 (다중 사용자·채팅 분리용). 테스트 비용 절감을 위해 저렴한 모델 사용을 권장.

### 강사 결론 — 실제 운영에서는 sequential 선호 (중요)

- supervisor LLM이 환각하면 순서가 깨진다: planner·research 없이 바로 publisher에게 넘겨 세션이 끝날 수 있다.
- 그래서 순서를 prompt에 하드코딩하게 되는데, 그러면 supervisor의 "지능적 위임" 가치가 사라진다.
- 결론: supervisor는 미래 가능성(proof of concept) 수준, 현재 엔터프라이즈 운영에는 assembly line 같은 결정적 sequential flow가 안전. LangGraph 자체는 조건부 라우팅이 복잡한 시스템용이고 단순 챗봇에는 과잉.

### 시험·인터뷰 포인트

- "Multi-agent가 항상 좋은가?" → 결정적 순서로 충분한 파이프라인이면 sequential이 낫다. supervisor는 동적 위임이 실제로 필요하고, 결정 오류를 감당할 수 있을 때만 정당화된다.
- "공유 상태가 왜 중요한가?" → 각 서브에이전트 결과가 누적돼야 다음 담당이 맥락을 이어받는다. State가 그 단일 메모리.

---

## 4. Generative UI (unavailable) — Multimodal AI & Modern User Experiences

영상: https://www.youtube.com/watch?v=xH3_l50r1g8 — 2026-12-14 확인 시 unavailable. 아래는 같은 Readings 페이지 본문 기준 핵심.

### 핵심 개념

- **VLM 토큰 정렬**: 이미지를 patch로 나누고 ViT/CLIP 인코더로 인코딩한 뒤, MLP projector나 Perceiver resampler 같은 어댑터로 LLM 토큰 임베딩 공간에 투영한다. CLIP 같은 이중 인코더에서 LLaVA·Qwen-VL·PaliGemma 같은 통합 autoregressive 모델로 진화.
- **실시간 음성**: HTTP는 head-of-line blocking 때문에 턴테이킹이 느리다. WebRTC 미디어 파이프라인 + VAD(voice activity detection)로 barge-in(말 끊기) 처리, 500ms 이하 응답을 노린다. OpenAI Realtime API는 영속 WebSocket/WebRTC 세션, 서버 측 턴 감지, 오디오 스트림 위 병렬 function calling이 표준 레퍼런스.
- **문서 이해**: 휴리스틱 OCR에서 Donut·LayoutLM·ColPali·Nougat 같은 엔드투엔드 멀티모달 파서로 이동. 2D 레이아웃 좌표, 표·차트 grounding, 컬럼 드리프트 없이 표 데이터를 구조화 데이터와 연결하는 게 과제.
- **Generative UI**: 마크다운 채팅 버블을 넘어, LLM이 구조화된 컴포넌트 식별자와 props를 스트리밍하고 클라이언트가 준비된 React 위젯을 그 자리에서 마운트하는 Router Pattern. SSE 부분 스트림 + optimistic UI로 재렌더 thrashing을 피하고, 사이드바 canvas 워크스페이스와 함께 쓰는 형태가 영상 주제였다.

### 시험·인터뷰 포인트

- "왜 이미지 토큰을 그대로 LLM에 넣지 못하는가?" → 픽셀 연속 표현과 텍스트 토큰 임베딩 공간이 달라 projector 정렬이 필요.
- "실시간 음성에 WebRTC를 쓰는 이유?" → 저지연 미디어 스트리밍과 끊김 없는 양방향 세션 때문. 요청-응답 HTTP와 구조가 맞지 않음.

---

## 5. RAG Evaluation with DeepEval — Evaluation, Guardrails & LLM Reliability

영상: https://www.youtube.com/watch?v=402EyLS59ho

### 핵심 개념

- 데모에서 쿼리 몇 개 잘 됨 ≠ 운영에서 수천 쿼리가 환각 없이 도는 것. 확신을 주려면 **메트릭 점수 + 점수에 대한 이유(reason)**가 필요하다. 이유가 있어야 "무엇을 고칠지"가 나온다.

### 용어 정리

| 용어 | 의미 |
| --- | --- |
| **Golden** | 입력 질문 + 기대 출력 쌍의 큐레이션 집합. 앱이 잘해야 하는 대표 질문 15~20개 (예: 사원 정책 문서 기준 휴가 일수 질문과 정답) |
| **LLM Test Case** | 하나의 평가 단위: input, actual_output(실제 앱 답변), retrieval context(검색된 컨텍스트), expected_output(golden 정답) |
| **Dataset** | Golden + Test Case 집합. Confident AI에 alias 이름으로 저장·동기화 |
| **Metric** | 평가 기준(파라미터). evaluate 실행 시 각 테스트 케이스에 적용돼 점수+이유를 반환 |

### 워크플로

1. Golden에서 input을 꺼내 RAG 앱에 질의. 이때 앱 래퍼 함수(`query_rag`)가 **answer와 context를 함께 반환**하도록 만든다 (context 없이는 faithfulness 평가 불가).
2. input / actual_output / context / expected_output을 묶어 LLM Test Case 생성, golden 개수만큼 반복.
3. Confident AI 데이터셋 pull → 기존 input과 중복 제거 → 신규 golden append → push.
4. `evaluate(test_cases=..., metrics=[...])` 실행. 메트릭은 LLM-as-a-Judge(GPT-4.1 사용 사례)로 동작해 점수와 이유를 반환.
5. 임계값(예: 0.5) 미만이면 테스트 실패. 대시보드에서 메트릭 추이 비교 가능.

### 메트릭 (영상 등장분)

- **Answer Relevancy**: 답변이 질문 의도와 관련 있는가.
- **Faithfulness**: 답변이 검색 컨텍스트에서 도출 가능한가 (환각 검출).
- **Contextual Precision/Recall 계열**: 검색 컨텍스트 자체의 품질. 영상 실행에서는 relevancy·faithfulness 1.0이었지만 contextual relevancy가 0.35로 임계값 0.5 미달 — 이유가 "CA agents 프로세스를 직접 설명하는 문장이 컨텍스트에 적다"였고, 처방은 관련 맥락 데이터를 추가하는 것.
- **Hallucination** 메트릭도 목록에 포함해 선택 가능.

### 시험·인터뷰 포인트 / 주의점

- 점수만 있고 이유가 없으면 고칠 수 없다. reason 반환이 eval 프레임워크 선택 기준.
- relevancy가 낮으면 답변 문제가 아니라 **넣어주는 컨텍스트 데이터** 문제일 수 있다 — 메트릭이 가리키는 위치를 읽는 게 핵심.
- LLM-as-Judge 호출은 비싸다. 영상은 비용 때문에 golden 2개·1페이지 PDF로 축소 실행. 평가 설계 시 judge 비용을 예산에 넣어야 한다.
- 이 패턴은 RAG 전용이 아니라 어떤 LLM 앱에도 적용 가능. 단, context가 필요한 메트릭은 앱이 검색 결과를 노출해야 측정 가능.

---

## 6. Phoenix Observability (unavailable) — Production LLMOps

영상: https://www.youtube.com/watch?v=R9K1uM8v-F8 — 2026-12-14 확인 시 unavailable. 아래는 같은 Readings 페이지 본문 기준 핵심.

### 핵심 개념

- **Semantic caching**: 프롬프트를 임베딩해 벡터 유사도로 캐시 검색(Redis + RediSearch/HNSW). cosine similarity 약 0.95 (distance 0.05) 같은 임계값, 용도별 TTL, tenant/version 네임스페이스 분리, 시간 민감·개인화·도구 중심 요청은 캐시 우회. temporal 쿼리로 인한 cache poisoning 주의.
- **Model routing**: RouteLLM처럼 선호 데이터로 학습한 경량 라우터(행렬분해·BERT 분류기)가 쿼리 난이도를 판단해 쉬운 건 SLM, 어려운 건 frontier 모델로 분기 — Readings는 70% 이상 비용 절감 사례를 인용. 게이트웨이는 uptime·TTFT·TPS·가격을 보고 동적 선택.
- **Tracing / observability**: OpenInference + OpenTelemetry 네이티브 계측으로 멀티스텝 추론·도구 호출·토큰·지연을 waterfall trace로 수집. 벤더 종속 없는 오픈소스 스펙이 Phoenix의 위치. Langfuse는 데코레이터/SDK 계측, 사용자·테넌트별 비용 회계, 피드백 신호를 trace에 연결.
- **Resilience**: 테넌트별 token bucket rate limit, 429 처리, primary→secondary로 캐스케이드되는 circuit breaker로 사용자 예외를 숨기지 않고 폴백.
- **배포 전략**: canary(트래픽 5%를 green 프롬프트/모델에) + blue/green으로 무중단 교체, trace 에러율·환각 지표 실시간 모니터링 후 자동 롤백.

### 시험·인터뷰 포인트

- "Semantic cache 임계값을 왜 빡빡하게 잡는가?" → 유사해 보여도 의미가 다른 쿼리가 오염된 답을 받으면 correctness가 무너진다. TTL·namespace·bypass 정책이 함께 설계돼야 함.
- "라우팅으로 비용을 어떻게 줄이는가?" → 모든 쿼리에 frontier가 필요 없으므로 난이도 분류 후 모델 티어를 나누는 것.
- "운영 중 무엇으로 신호를 보는가?" → trace 단위 지연·토큰·에러 + 배포 채널(canary)별 지표 비교.

---

## 한눈에 보는 연결

코스 주제 사슬: LLM 기초 → 구조화 출력 → 임베딩/검색 → RAG → Tool Use/MCP → ReAct/State Machine → Multi-Agent → 멀티모달 → 평가 → LLMOps.

| 영상 | 연결되는 Tech Interview Prep |
| --- | --- |
| MCP (#1) | Tool Use Mechanics, Function Calling Protocols & The Client-Model Interaction Loop |
| LangGraph (#2) | ReAct Loop Limitations, State Machines & Cycle Bounding |
| Supervisor (#3) | Multi-Agent Architecture & Context-Efficient State Orchestration |
| Generative UI (#4) | Vision-Language Model Tokenization & Real-Time Speech-to-Speech Streaming Architectures |
| DeepEval (#5) | Evaluating Non-Deterministic Systems & LLM-as-a-Judge Failure Modes |
| Phoenix (#6) | Enterprise LLM Gateway Architecture — Rate Limiting, Semantic Caching, Failover & PII Governance |

공부 순서 제안: #2(LangGraph 상태·조건부 엣지) → #3(supervisor vs sequential 판단) → #1(MCP 경계) → #5(eval 없이 운영 없음) → #4·#6(멀티모달·LLMOps 확장). 각 영상 후 대응하는 Tech Interview Prep 과제의 rubric을 열고 "내 답변에 이 개념이 어디서 쓰이는가"를 표시하면 면접 답변 구조가 잡힌다.
