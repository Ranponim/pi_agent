# 3GPP NEURAL ENGINE

**3GPP 텔레콤 표준 문서를 두 가지 방식으로 동시에 보는 대쉬보드**

같은 3GPP 원본(.docx)에서 두 가지 다른 인덱스를 만들고, 같은 질문을 양쪽에 던져 결과를 비교할 수 있게 해주는 도구입니다.

| 백엔드 | 데이터 모델 | 강점 |
|---|---|---|
| **GraphDB** | Neo4j 지식 그래프 (Section, Requirement, Procedure, Concept, CrossReference 노드 + 8가지 관계) | 정확한 구조·진화 관계·다중 홉 탐색 |
| **LLM Wiki** | Karpathy 스타일 영구 마크다운 위키 (spec/concept/procedure 페이지) | 사람이 읽기 쉬운 요약·유연한 재구성 |

대쉬보드는 **FastHTML + HTMX 2.0 + SSE(서버센트이벤트)** 기반의 생성형 UI로, 41개 라우트에서 양쪽 백엔드를 side-by-side로 보여줍니다.

---

## 목차

1. [대쉬보드가 풀려는 문제](#1-대쉬보드가-풀려는-문제)
2. [아키텍처: 백엔드 / 프론트엔드 구조](#2-아키텍처-백엔드--프론트엔드-구조)
3. [GraphDB vs LLM Wiki: 의미와 차이](#3-graphdb-vs-llm-wiki-의미와-차이)
4. [설치와 실행](#4-설치와-실행)
5. [일상적인 사용법](#5-일상적인-사용법)
6. [GraphDB와 LLM Wiki를 직접 비교하기](#6-graphdb와-llm-wiki를-직접-비교하기)
7. [데이터 파이프라인 상세](#7-데이터-파이프라인-상세)
8. [스크립트 전체 목록](#8-스크립트-전체-목록)
9. [트러블슈팅](#9-트러블슈팅)

---

## 1. 대쉬보드가 풀려는 문제

3GPP 문서 한 권은 500~2,000 페이지입니다. 36.xx(LTE PHY/MAC/RLC/PDCP/RRC), 37.324(SDAP), 38.xx(NR PHY/MAC/RLC/PDCP/RRC)까지 합치면 **19개 표준을 동시에 추적**해야 합니다.

엔지니어가 자주 묻는 질문들:

- *"HARQ가 LTE와 5G NR에서 어떻게 다른가?"* — **개념 비교**, GraphDB는 `harq` 노드 두 개를 반환, LLM Wiki는 prose 답변
- *"REQ-38.331-5.3.5-001이 바뀌면 영향받는 spec은?"* — **영향 분석**, GraphDB만 가능 (DEPENDS_ON 그래프)
- *"38.331 §5.3.5가 뭐지?"* — **spec lookup**, GraphDB는 정확한 매치, LLM Wiki는 요약
- *"왜 SDAP는 5G NR에만 있고 LTE에는 없지?"* — **크로스 spec 추론**, LLM Wiki 강점

이걸 **하나의 URL**에서 같은 질문으로 양쪽 백엔드를 동시에 호출하고 비교할 수 있게 만들었습니다.

---

## 2. 아키텍처: 백엔드 / 프론트엔드 구조

### 2.1 전체 구성

```
┌─────────────────────────────────────────────────────────────┐
│  이 Mac (개발/실행 머신)                                    │
│                                                             │
│  ┌────────────────┐    ┌──────────────────────────┐        │
│  │ Neo4j          │◀──▶│ FastHTML 대쉬보드        │        │
│  │ 5.26 Community │    │ :5001                    │        │
│  │ Docker         │    │  - HTMX 2.0              │        │
│  │ bolt://:7687   │    │  - SSE 스트리밍          │        │
│  └────────────────┘    │  - Tailwind + Stitch     │        │
│                        │  - 41개 라우트           │        │
│                        │  - Cytoscape 그래프      │        │
│                        └─────────┬────────────────┘        │
│                                  │ OLLAMA_ENDPOINT (env)  │
│                                  ▼                         │
│  ┌────────────────┐    ┌──────────────────────────┐        │
│  │ ingestion/     │───▶│ llm-wiki/                │        │
│  │ .docx → .md    │    │ specs/                   │        │
│  │ .md → JSON     │    │ concepts/                │        │
│  │ JSON → Neo4j   │    │ procedures/              │        │
│  │ JSON → wiki.md │    │ layers/                  │        │
│  └────────────────┘    └──────────────────────────┘        │
│                                                             │
└─────────────────────────────────┬───────────────────────────┘
                                  │ HTTPS (선택)
                                  ▼
                    ┌──────────────────────────┐
                    │ VM (선택, 권장)          │
                    │ Ollama 서버              │
                    │ :11434                   │
                    │ qwen3:30b-a3b (35B MoE)  │
                    └──────────────────────────┘
```

**핵심**: Ollama endpoint는 환경변수(`OLLAMA_ENDPOINT`) 한 줄로 바뀝니다. 로컬 placeholder든 VM이든 코드 변경 없음.

### 2.2 백엔드 컴포넌트

#### A. Neo4j (Docker)

| 항목 | 값 |
|---|---|
| 이미지 | `neo4j:5.26-community` (APOC 플러그인 포함) |
| 포트 | `127.0.0.1:7474` (HTTP/Browser), `127.0.0.1:7687` (Bolt) |
| 데이터 | `./neo4j-data/` (호스트 마운트) |
| 인증 | `neo4j/<NEO4J_PASSWORD>` (`.env`에서 설정) |
| 시작 | `docker compose up -d neo4j` |

**노드 라벨 7개**: `Specification`, `Section`, `Requirement`, `Procedure`, `Concept`, `CrossReference`, `Release` (+ 보조: `Message`, `Interface`, `IE`)

**관계 타입 8개**: `HAS_SECTION`, `HAS_CHILD`, `CONTAINS`, `REFERENCES`, `DEFINES`, `SUPERSEDES`, `EQUIVALENT_TO`, `DEPENDS_ON`, `INTRODUCES_CONCEPT`

**제약/인덱스** (10+12, idempotent): `ingestion/cypher/01_constraints.cypher`, `02_indexes.cypher`

**쿼리 라이브러리**: `ingestion/cypher/99_queries.cypher` — 20개의 검증된 데모 쿼리 (`/cypher` 페이지에서 열람)

#### B. Ollama (LLM 백엔드)

| 항목 | 값 |
|---|---|
| 권장 모델 | `qwen3:30b-a3b` (35B-A3B MoE) |
| 로컬 placeholder | `qwen2.5:7b` (4.4GB, dev/test용) |
| 엔드포인트 | `OLLAMA_ENDPOINT` (env) — 기본 `http://127.0.0.1:11434` |
| API | `/api/chat` (Ollama 0.30+ 신규), `/api/generate` fallback 자동 처리 |
| 스트리밍 | SSE로 대쉬보드에 전달, 토큰 단위 표시 |

**VM swap-in**: 35B 모델은 64GB+ VRAM이 필요해서 보통 별도 VM에서 실행. `.env`만 바꾸면 코드 변경 없이 swap.

#### C. ingestion/ (파이프라인, 5단계)

```
3GPP .docx  →  convert_3gpp.py  →  .md  →  parse_spec.py  →  JSON  ┬─→  ingest_graphdb.py  →  Neo4j
                                                                       └─→  ingest_wiki.py  →  llm-wiki/*.md (LLM)
                                                                               OR
                                                                        generate_wiki_template.py  (LLM 없이 fallback)
```

| 스크립트 | 역할 | 의존성 |
|---|---|---|
| `convert_3gpp.py` | `.docx` → `.md` (pandoc 사용) | `pandoc` (brew install) |
| `parse_spec.py` | `.md` → 구조화된 JSON (섹션/요구사항/개념/절차/크로스ref 추출) | `python-docx`, `beautifulsoup4` |
| `ingest_graphdb.py` | JSON → Neo4j 노드/관계 (Cypher 머지) | `neo4j` |
| `ingest_wiki.py` | JSON + LLM → 위키 페이지 (markdown + frontmatter) | Ollama |
| `generate_wiki_template.py` | LLM 없이 템플릿 기반 위키 생성 (fallback) | 없음 |
| `add_graph_relationships.py` | 9 SUPERSEDES + 8 EQUIVALENT_TO + 4 DEPENDS_ON + 2 INTRODUCES_CONCEPT 관계 추가 | Neo4j |
| `auto_stub_wiki.py` | 위키 링크가 깨진 곳을 자동 stub 페이지로 채움 | 없음 |

`ingestion/cypher/`의 3개 파일:
- `01_constraints.cypher` — 10개 unique 제약 (idempotent)
- `02_indexes.cypher` — 12개 lookup 인덱스 (idempotent)
- `99_queries.cypher` — 20개 데모 쿼리 라이브러리

`ingestion/tests/`:
- `test_ingest_graphdb.py` — 19개 spec의 노드 카운트 범위 검증 (real vs fixture 모드)
- `test_ingest_wiki.py` — 위키 linter (frontmatter, 깨진 wikilink, orphan 페이지 검사)

#### D. pi-agent/ (LLM 에이전트, 백엔드)

`pi-agent/runner.py`는 **인하우스 minimal 에이전트**로, Ollama를 호출해서 LLM 작업을 수행하는 CLI입니다. v12 이후 프로덕션 대쉬보드는 `dashboard/services/llm_client.py`로 LLM을 직접 호출하지만, **`pi-agent/`는 bulk 작업(offline 위키 생성 등)용 reference 구현체**로 보존되어 있습니다.

```
pi-agent/
├── runner.py          # 255 lines · CLI: run / health / smoke
├── config.toml        # 엔드포인트/모델 기본값
├── prompts/           # LLM 프롬프트 4종
│   ├── ingest_spec.md         # spec → 위키 페이지 생성
│   ├── update_concept.md      # 기존 개념 페이지 업데이트
│   ├── lint_wiki.md           # 위키 linter (frontmatter/링크 검사)
│   └── generate_comparison.md # GraphDB vs Wiki 비교 답변
└── skills/            # LLM에게 가르치는 3GPP 도메인 지식
    ├── 3gpp-spec-format.md    # 3GPP 문서 구조/약어/관행
    └── wiki-maintenance.md    # 위키 운영 규칙 (wikilink, frontmatter, log.md 업데이트)
```

**runner.py 사용법**:

```bash
source .venv/bin/activate

# 1. 스펙 한 건을 위키로 변환
python -m pi-agent.runner run \
    --prompt pi-agent/prompts/ingest_spec.md \
    --context raw/38-series/38.331/g20.md \
    --output llm-wiki/specs/38.331.md

# 2. LLM 연결 상태 확인
python -m pi-agent.runner health

# 3. 5토큰 빠른 생성 테스트
python -m pi-agent.runner smoke --model qwen3:30b-a3b
```

**프롬프트 4종의 역할**:
- `ingest_spec.md`: 원본 .md를 받아 3GPP 형식의 위키 페이지로 변환
- `update_concept.md`: 기존 개념 페이지의 diff 기반 업데이트
- `lint_wiki.md`: 위키 페이지의 형식/링크/프론트매터 자동 검사
- `generate_comparison.md`: GraphDB 결과 + spec 원문을 받아 비교 답변 생성

**skills/2종**:
- `3gpp-spec-format.md`: 3GPP의 레이어/릴리스 표기법, 표준 약어 (예: HARQ, RACH, PDCP) — LLM이 hallucination 없이 3GPP 도메인 답변을 만들도록 가이드
- `wiki-maintenance.md`: 위키 페이지의 frontmatter 스키마, wikilink 규칙, log.md 업데이트 방식

### 2.3 프론트엔드 컴포넌트

#### A. dashboard/ (FastHTML 앱)

```
dashboard/
├── main.py              # 1579 lines · 41개 라우트 (40 + 1 static) · 모든 inline template
├── services/            # 백엔드 wrapper (typed query helper)
│   ├── neo4j_client.py  # 184 lines · Cypher 쿼리 + get_driver()
│   ├── llm_client.py    # 104 lines · Ollama /api/chat (with /api/generate fallback)
│   └── wiki_client.py   # 110 lines · 파일시스템 위키 read/search
├── routes/              # 라우트 모듈 (services로 위임)
│   ├── pages.py         # _layout() + render_landing() 등 HTML 페이지
│   ├── compare.py       # /compare 관련 (GraphDB + LLM side-by-side)
│   └── api.py           # /api/* JSON + SSE 스트리밍
└── static/
    ├── css/tokens.css   # 229 lines · Stitch 디자인 토큰 (Material 3 정렬)
    └── js/cytoscape-init.js  # 82 lines · Cytoscape 그래프 노드/엣지 스타일
```

**FastHTML을 선택한 이유**: Python 단일 언어로 백엔드(데이터/쿼리)와 프론트엔드(HTML/HTMX)를 한 파일에서 다룰 수 있어서, 별도 JS 빌드 파이프라인 없이 SSE·HTMX partial·HTML 응답이 모두 자연스럽게 통합됩니다. 전통적인 FastAPI + React/Vue 스택 대비:
- ✅ 빌드 단계 없음
- ✅ 백엔드-프론트엔드 라우트가 한 파일 (`main.py`)
- ✅ SSE·HTMX·generative UI가 FastHTML의 `Beforeware`/`@rt` 데코레이터로 직관적
- ❌ 대규모 SPA·고도의 인터랙티브 컴포넌트에는 부적합 (그래프 시각화는 Cytoscape 위임)

#### B. HTMX + SSE (생성형 UI 패턴)

| 패턴 | 사용처 |
|---|---|
| **HTMX partial swap** | 사이드바·검색 결과 등 부분 갱신 |
| **SSE (Server-Sent Events)** | LLM 토큰 스트리밍 (`/api/wiki/stream?q=...`) |
| **Cytoscape.js** | `/graph/*` 페이지의 인터랙티브 노드-링크 그래프 |
| **Tailwind + Stitch tokens** | 47개 색상 토큰, 8개 타입 스타일, 글래스모피즘 |

**HTMX 2.0 사용 예** (`/concepts?q=harq`의 검색 부분 갱신):

```html
<input name="q" hx-get="/concepts" hx-trigger="keyup changed delay:300ms" hx-target="#results">
<div id="results">...</div>
```

**SSE 스트리밍** (`/api/wiki/stream?q=harq`):

```html
<div hx-ext="sse" sse-connect="/api/wiki/stream?q=harq" sse-swap="message" hx-swap="innerHTML">
  <!-- 토큰 단위로 push됨 -->
</div>
```

#### C. 41개 라우트 (URL 인벤토리)

**Pages (8)** — 사람이 읽는 페이지:
- `/` — 랜딩 (live 통계 + ingested specs + 위키 로그)
- `/specs`, `/specs/{id}` — 19개 spec 목록/상세
- `/concepts`, `/concepts/{name}` — 개념 목록/상세 + 검색 `?q=`
- `/concepts-diff` — 크로스 spec 개념 정의 비교
- `/procedures`, `/procedures/{id}` — 절차 목록/상세
- `/layers` — PHY/MAC/RLC/PDCP/SDAP/RRC 레이어 비교
- `/concept-coverage` — spec × 개념 매트릭스
- `/release-notes` — v0 → v12 릴리스 노트
- `/log` — 위키 작업 로그

**Compare (1, 핵심)**:
- `/compare`, `/compare?q=harq`, `/compare/specs` — **같은 질문, GraphDB vs LLM side-by-side**

**Graph (5, Cytoscape 시각화)**:
- `/graph/relationships` — 19개 spec 진화 관계 (SUPERSEDES/EQUIVALENT_TO/DEPENDS_ON)
- `/graph/spec/{id}` — spec 내부 구조
- `/graph/impact/{req_id}` — blast radius (영향 받는 노드)
- `/cypher` — 20개 데모 쿼리 라이브러리
- `/layers` — 레이어 비교 (위와 중복, 사이드 진입)

**Wiki (3)**:
- `/wiki/index` — 위키 네비게이터 (auto-stub 필터링)
- `/wiki/{path:path}` — MD → HTML 렌더러 (예: `/wiki/specs/38.331`)

**Tools & SEO (8)**:
- `/sitemap` (XML) — 40+ URL
- `/sitemap-html` — 7 섹션 비주얼 사이트맵
- `/robots` — robots.txt
- `/health` — JSON health probe (uptime 포함)
- `/metrics` — Prometheus metrics
- `/stats` — 빠른 통계
- `/css/tokens.css`, `/js/cytoscape-init.js` — 정적 자산

**API (15, JSON)**:
- `/api/summary` — 한 방에 모든 통계
- `/api/openapi.json` — OpenAPI 3.0 spec (17 paths)
- `/api/graph.json` — D3/vis.js/cytoscape 호환 풀 그래프
- `/api/edges.json` — 관계 타입별 요약
- `/api/specs`, `/api/specs/{id}`
- `/api/concepts`, `/api/concepts/{name}`
- `/api/concepts-diff`
- `/api/procedures`, `/api/procedures/{id}`
- `/api/wiki/search?q=`, `/api/wiki/file?path=`
- `/api/wiki/stream?q=` — **SSE** (LLM 답변 스트리밍)

---

## 3. GraphDB vs LLM Wiki: 의미와 차이

### 3.1 같은 데이터, 다른 인덱스

`ingestion/` 파이프라인은 **하나의 JSON**을 두 가지로 변환합니다:

```
parse_spec.py → spec.json
                  │
                  ├─→ ingest_graphdb.py → Neo4j (정확한 노드/관계)
                  │
                  └─→ ingest_wiki.py → llm-wiki/specs/38.331.md (LLM 요약)
```

| 차원 | GraphDB | LLM Wiki |
|---|---|---|
| **데이터 형식** | 노드 + 관계 (Cypher로 질의) | Markdown 페이지 + frontmatter (사람이 읽음) |
| **정확성** | 원문에 등장한 그대로 (ground truth) | LLM이 다시 쓴 요약 (환각 가능) |
| **질의 방식** | Cypher (정형 질의) | 자연어 (LLM prompt) |
| **관계 표현** | 8가지 엣지 타입 (SUPERSEDES 등) | 위키링크 `[[wikilink]]` (관계 종류는 의미로 추정) |
| **강점** | 다중 홉, 영향 분석, 정확한 매칭 | 자연어 답변, 추론, 요약, 가독성 |
| **약점** | Cypher 작성을 알아야 함, 시각화 어려움 | 환각(hallucination), 느림, 비용 |

### 3.2 언제 무엇을 쓰나

| 질문 유형 | 추천 백엔드 | 이유 |
|---|---|---|
| *"REQ-38.331-5.3.5-001의 정확한 텍스트"* | GraphDB | 원문 인용 보장 |
| *"HARQ가 LTE와 NR에서 어떻게 다른가?"* | **둘 다** (compare 페이지) | 개념 정의는 GraphDB, prose는 LLM Wiki |
| *"이 요구사항이 바뀌면 영향은?"* | GraphDB | DEPENDS_ON 그래프 traversal |
| *"38.300을 한 문단으로 요약해줘"* | LLM Wiki | GraphDB로는 prose 생성 어려움 |
| *"PHY 레이어의 핵심 절차는?"* | LLM Wiki | 여러 spec을 종합하는 요약은 LLM 강점 |
| *"spec 진화 히스토리"* | GraphDB | SUPERSEDES 체인 정확 |
| *"이 concept가 어떤 spec들에 등장해?"* | GraphDB | cross-spec 등장 횟수 정확 |
| *"교육용/문서용 prose"* | LLM Wiki | 사람이 읽기 좋음 |

### 3.3 한계

- **GraphDB**: 3GPP의 모호한 표현("typically", "may", "should")은 "shall"로 정규화되지 않음. 자연어 추론 불가.
- **LLM Wiki**: 환각 가능. wikilink 깨질 수 있음. 검증 메커니즘은 `ingestion/tests/test_ingest_wiki.py` linter에 의존.

---

## 4. 설치와 실행

### 4.1 1회 셋업 (dev 머신)

```bash
# 1. 의존성
brew install pandoc       # .docx 변환용
brew install --cask docker  # Neo4j용

# 2. 저장소
git clone <repo> 3gpp-dashboard
cd 3gpp-dashboard

# 3. Python 환경
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 4. 환경 설정
cp .env.example .env
# .env 편집:
#   NEO4J_PASSWORD=<강한 패스워드>
#   OLLAMA_ENDPOINT=http://127.0.0.1:11434     # 로컬 placeholder
#   OLLAMA_MODEL=qwen2.5:7b                    # dev 모델

# 5. Neo4j 시작 + 스키마 적용
docker compose up -d neo4j
./scripts/setup.sh
```

### 4.2 데이터 적재 (synthetic, 기본 19개 spec)

```bash
./scripts/ci.sh
# 7단계: schema → graphdb → wiki → tests → smoke → bench → summary
```

### 4.3 데이터 적재 (real 3GPP, 19개 .docx)

```bash
# 1. VM Ollama 확인 (선택, 권장)
./scripts/check_ollama.sh --endpoint http://YOUR_VM:11434
# → .env의 OLLAMA_ENDPOINT를 VM URL로 수정

# 2. 3GPP FTP에서 real .docx 다운로드 (~500MB, 19개 spec)
./scripts/download_3gpp_specs.sh --list         # 미리보기
./scripts/download_3gpp_specs.sh               # 전체 다운로드

# 3. Ingest 파이프라인
./scripts/real_data_setup.sh                   # 전체
./scripts/real_data_setup.sh --spec 38.331     # 한 spec
./scripts/real_data_setup.sh --skip-wiki       # graph만 (LLM 안 씀)
```

### 4.4 대쉬보드 시작

```bash
./scripts/run_dev.sh
# → http://127.0.0.1:5001
```

`run_dev.sh`는 다음을 자동 수행:
1. Neo4j health check
2. VM Ollama health check
3. Pi agent smoke test
4. `uvicorn dashboard.main:app --host 127.0.0.1 --port 5001 --reload`

---

## 5. 일상적인 사용법

### 5.1 가장 자주 쓰는 URL 5개

| URL | 용도 |
|---|---|
| http://127.0.0.1:5001/ | 시스템 전체 live 상태 (Neo4j/Ollama/위키) |
| http://127.0.0.1:5001/compare?q=harq | **핵심 비교 페이지** — 같은 질문, 양쪽 답변 |
| http://127.0.0.1:5001/specs/38.331 | spec 한 권의 모든 섹션·요구사항·개념 |
| http://127.0.0.1:5001/graph/relationships | 19개 spec 진화 관계 시각화 |
| http://127.0.0.1:5001/wiki/specs/38.331 | LLM이 작성한 38.331 요약 |

### 5.2 데이터 갱신

```bash
# 1) spec 한 건만 다시 ingest
./scripts/real_data_setup.sh --spec 38.331

# 2) graph만 (LLM 없이 빠르게)
./scripts/real_data_setup.sh --spec 38.331 --skip-wiki

# 3) 수동으로 한 단계씩
source .venv/bin/activate
python -m ingestion.convert_3gpp --input raw/38-series/38.331/g20.docx \
    --output raw/38-series/38.331/20.md
python -m ingestion.parse_spec --input raw/38-series/38.331/20.md \
    --spec-id 38.331 --version g20 --output ingestion/parsed/38.331.json
python -m ingestion.ingest_graphdb --parsed ingestion/parsed/38.331.json
python -m ingestion.ingest_wiki --parsed ingestion/parsed/38.331.json \
    --raw-context raw/38-series/38.331/20.md
```

### 5.3 데모 실행 (5개 질문, 30초)

```bash
source .venv/bin/activate
python scripts/demo.py --output docs/demo-results.md
# → 5개 데모 질문을 양쪽 백엔드에 던지고 시간·첫 줄 답변·청크 수 기록
```

### 5.4 성능 벤치마크

```bash
python scripts/bench.py --iterations 5 --output docs/performance.md
# → 31개 라우트의 p50/p95/max latency 기록
```

### 5.5 테스트

```bash
# GraphDB 노드 카운트 범위 검증
USE_FIXTURE_RANGES=1 python -m ingestion.tests.test_ingest_graphdb
python -m ingestion.tests.test_ingest_graphdb    # real 데이터 범위

# 위키 linter (frontmatter, 깨진 wikilink, orphan 검사)
python -m ingestion.tests.test_ingest_wiki
```

### 5.6 API 직접 호출 (curl)

```bash
# 한 방에 모든 통계
curl -s http://127.0.0.1:5001/api/summary | python3 -m json.tool

# OpenAPI spec
curl -s http://127.0.0.1:5001/api/openapi.json | python3 -m json.tool | head -30

# GraphDB 노드 그래프 (D3/cytoscape 호환)
curl -s http://127.0.0.1:5001/api/graph.json | python3 -c "import sys,json;d=json.load(sys.stdin);print(f'nodes: {len(d[\"nodes\"])}, edges: {len(d[\"edges\"])}')"

# LLM 스트리밍 (SSE)
curl -N http://127.0.0.1:5001/api/wiki/stream?q=harq
# → event: message \n data: <token> \n\n 청크 단위
```

### 5.7 Neo4j Browser에서 직접 Cypher 질의

http://127.0.0.1:7474 접속 → 인증 → `ingestion/cypher/99_queries.cypher`의 20개 쿼리 중 하나를 복사/실행

---

## 6. GraphDB와 LLM Wiki를 직접 비교하기

### 6.1 가장 빠른 방법: `/compare`

```
http://127.0.0.1:5001/compare?q=harq
```

이 페이지가 하는 일:
1. **GraphDB**에서 `q="harq"`로 concept를 검색 → HARQ 정의, 등장 spec, 관련 requirement 목록
2. **LLM Wiki**에서 같은 질문으로 qwen3:30b-a3b를 streaming 호출 → prose 답변 (토큰 단위)
3. 양쪽 결과를 **side-by-side**로 보여줌
4. 상단에 timing 표시 (GraphDB ms vs LLM 초)

### 6.2 시나리오별 비교

| 시나리오 | URL | GraphDB가 잘하는 것 | LLM Wiki가 잘하는 것 |
|---|---|---|---|
| 개념 비교 | `/compare?q=harq` | LTE/NR 양쪽 HARQ 정의 정확 인용 | 두 spec의 차이를 prose로 통합 설명 |
| spec lookup | `/specs/38.331` (GraphDB) vs `/wiki/specs/38.331` (Wiki) | 섹션 트리·요구사항·크로스ref 구조화 | 자연어 요약 + 관련 개념 위키링크 |
| 영향 분석 | `/graph/impact/REQ-38.331-5.3.5-001` | DEPENDS_ON 그래프 traversal (없으면 0) | LLM이 "만약 X가 바뀌면..." 추론 (Wiki) |
| 크로스 spec 추론 | `/concepts-diff?q=harq` | spec별 정의 + 등장 횟수 | LLM이 "왜 이렇게 다른가" 답변 |
| spec 진화 | `/graph/relationships` | SUPERSEDES 체인 시각화 | 없음 (Wiki는 진화를 명시적으로 추적 안 함) |

### 6.3 "어느 쪽이 맞나" 검증 워크플로

**추천 절차**:
1. **`/compare?q=<질문>`** — 양쪽 답변을 본다
2. **GraphDB 답변**의 spec ID, section 번호, requirement ID를 메모
3. **`/specs/{id}`** 또는 **`/wiki/specs/{id}`**로 가서 원문 확인
4. **불일치**가 보이면 LLM 환영일 가능성 — GraphDB 답변을 ground truth로 신뢰

### 6.4 5개 데모 질문 (자동 실행)

```bash
python scripts/demo.py --output docs/demo-results.md
```

질문 5개:
1. **Q1: 개념 비교** — "What is HARQ and how does it differ between LTE and 5G NR?"
2. **Q2: spec lookup** — "What does 38.331 §5.3.5 specify?"
3. **Q3: 영향 분석** — "What is the impact of REQ-38.331-5.3.5-001?"
4. **Q4: 크로스 spec 추론** — "Why was SDAP added in 5G NR but not LTE?"
5. **Q5: 개념 정의** — "What is PDCP security?"

각 질문은 3회 실행되어 timing variance를 측정합니다. 결과는 `docs/demo-results.md`에 기록됩니다.

---

## 7. 데이터 파이프라인 상세

### 7.1 단계별 입출력

| 단계 | 입력 | 출력 | 검증 |
|---|---|---|---|
| 1. `convert_3gpp.py` | `raw/{series}/{id}/g{ver}.docx` | `raw/{series}/{id}/{ver}.md` | section count, byte size |
| 2. `parse_spec.py` | `.md` | `ingestion/parsed/{id}.json` (sections/reqs/procs/concepts/xrefs) | 구조 검증 |
| 3. `ingest_graphdb.py` | `parsed/{id}.json` | Neo4j nodes + relationships | `test_ingest_graphdb.py` |
| 4. `ingest_wiki.py` | `parsed/{id}.json` + `raw/{id}/{ver}.md` | `llm-wiki/specs/{id}.md` (LLM 생성) | `test_ingest_wiki.py` |
| 4'. `generate_wiki_template.py` (fallback) | `parsed/{id}.json` | `llm-wiki/specs/{id}.md` (템플릿) | 동일 |
| 5. `add_graph_relationships.py` | Neo4j의 spec 노드들 | SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON, INTRODUCES_CONCEPT 관계 추가 | 수동 |
| 6. `auto_stub_wiki.py` | `llm-wiki/**/*.md`의 wikilink 스캔 | 누락된 페이지 자동 stub 생성 | 동일 |

### 7.2 Idempotency

- `01_constraints.cypher`, `02_indexes.cypher` — `IF NOT EXISTS`로 멱등
- `ingest_graphdb.py` — `MERGE` 사용, 같은 데이터 재실행해도 중복 없음
- `ingest_wiki.py` — `llm-wiki/specs/{id}.md`를 덮어씀
- `ingestion/parsed/*.json` — 직접 덮어씀

전체 파이프라인은 **언제든 재실행 가능**합니다.

### 7.3 라이브 상태 (2026-06-15 v12)

| 항목 | 값 |
|---|---|
| Version | v12 |
| 19 specs | 모두 real 3GPP Rel-18/19 (j-series) |
| Sections | 4,371 |
| Requirements | 405 |
| Procedures | 25 |
| Concepts | 232 |
| Cross-references | 18,054 |
| Wiki pages (real) | 26 |
| Routes | 41 (40 + 1 static) |
| LLM | local qwen2.5:7b (placeholder for VM qwen3:30b-a3b) |
| Neo4j | 5.26-community, APOC, 23,106 nodes / 10,809 edges |

---

## 8. 스크립트 전체 목록

| 스크립트 | 한 줄 설명 | 사용 시점 |
|---|---|---|
| `scripts/setup.sh` | 1회 셋업 (Neo4j 시작, Python deps, 스키마) | 신규 머신에서 처음 |
| `scripts/run_dev.sh` | 대쉬보드 시작 (preflight check 포함) | 일상 |
| `scripts/ci.sh` | 7단계 검증 (schema → graphdb → wiki → tests → smoke → bench → summary) | 배포 전 |
| `scripts/bench.py` | 31개 라우트 latency 벤치마크 | 성능 추적 |
| `scripts/demo.py` | 5개 질문 자동 데모, 양쪽 백엔드 timing | 회귀 검증 |
| `scripts/check_ollama.sh` | VM Ollama 5단계 진단 (TCP → /api/tags → 모델 → latency) | 새 VM 연결 시 |
| `scripts/download_3gpp_specs.sh` | 3GPP FTP에서 19개 spec .zip 다운로드 + 추출 | real 데이터 |
| `scripts/real_data_setup.sh` | convert → parse → graphdb → wiki 풀 파이프라인 | real 데이터 ingest |

---

## 9. 트러블슈팅

### Neo4j가 안 뜸

```bash
docker ps --filter "name=3gpp-neo4j"   # 상태 확인
docker compose up -d neo4j              # 시작
docker compose logs neo4j               # 로그
```

### Ollama에 연결 안 됨

```bash
curl $OLLAMA_ENDPOINT/api/tags                                # 연결 테스트
./scripts/check_ollama.sh --endpoint http://YOUR_VM:11434     # 5단계 진단
# 로컬: ollama serve &
# VM: 방화벽/사설망 확인
```

### `fast_app` import 에러

```bash
source .venv/bin/activate
pip install -r requirements.txt
# python-fasthtml 0.14.2가 핵심 의존성
```

### LLM 스트리밍 404

- Ollama 0.30+는 `/api/chat` (이전: `/api/generate`)
- `llm_client.py`가 자동 fallback 처리
- 만약 둘 다 실패하면 Ollama 버전 확인: `ollama --version`

### `.docx` 변환 실패

```bash
brew install pandoc   # 또는 apt install pandoc
pandoc --version
```

### LLM이 위키 페이지 생성을 실패함 (verification fail)

```bash
# LLM 없이 템플릿 모드로:
python -m ingestion.generate_wiki_template --parsed ingestion/parsed/38.331.json

# 또는 자동 stub으로:
python -m ingestion.auto_stub_wiki
```

### 특정 spec만 다시 ingest

```bash
./scripts/real_data_setup.sh --spec 38.331
# 또는 더 빠르게 (graph only):
./scripts/real_data_setup.sh --spec 38.331 --skip-wiki
```

### 데이터가 stale한 것 같음

```bash
# 1) .env 확인 (특히 NEO4J_URI, OLLAMA_ENDPOINT)
cat .env

# 2) Neo4j 카운트 확인
curl -s http://127.0.0.1:5001/api/summary | python3 -m json.tool

# 3) 대쉬보드 재시작 (hot reload)
pkill -f uvicorn
./scripts/run_dev.sh
```

### 위키 링크 깨짐

```bash
python -m ingestion.tests.test_ingest_wiki
# → broken wikilinks 목록 출력
python -m ingestion.auto_stub_wiki
# → 누락된 페이지를 자동 stub 생성
```

---

## 부록: 디렉토리 트리

```
3gpp-dashboard/
├── README.md                   (이 파일)
├── docker-compose.yml          # Neo4j 5.26 only
├── .env.example                # NEO4J_PASSWORD, OLLAMA_ENDPOINT, OLLAMA_MODEL
├── .gitignore
├── requirements.txt            # pinned versions
│
├── raw/                        # 3GPP .docx 원본 (synthetic + real)
│   ├── 36-series/              # LTE: 36.300, 36.211-214, 36.321-323, 36.331
│   ├── 37-series/              # 37.324 (SDAP)
│   ├── 38-series/              # NR: 38.300, 38.211-214, 38.321-323, 38.331
│   └── metadata/spec-index.json
│
├── ingestion/                  # 데이터 파이프라인 (5단계)
│   ├── convert_3gpp.py         # .docx → .md (pandoc)
│   ├── parse_spec.py           # .md → JSON
│   ├── ingest_graphdb.py       # JSON → Neo4j
│   ├── ingest_wiki.py          # JSON + LLM → wiki
│   ├── generate_wiki_template.py  # LLM 없이 템플릿
│   ├── add_graph_relationships.py
│   ├── auto_stub_wiki.py
│   ├── cypher/
│   │   ├── 01_constraints.cypher
│   │   ├── 02_indexes.cypher
│   │   └── 99_queries.cypher   # 20 데모 쿼리
│   └── tests/
│       ├── test_ingest_graphdb.py
│       └── test_ingest_wiki.py
│
├── llm-wiki/                   # LLM이 작성/유지하는 마크다운 위키
│   ├── AGENTS.md               # LLM 행동 스키마 (199 lines)
│   ├── index.md                # 카탈로그
│   ├── log.md                  # 작업 로그
│   ├── specs/                  # 19개 spec 페이지
│   ├── concepts/               # 6+ cross-spec 개념
│   ├── procedures/             # 절차
│   └── layers/                 # 6개 레이어 (PHY/MAC/RLC/PDCP/SDAP/RRC)
│
├── dashboard/                  # FastHTML 앱 (프론트엔드)
│   ├── main.py                 # 1579 lines · 41 라우트
│   ├── services/
│   │   ├── neo4j_client.py     # 184 lines
│   │   ├── llm_client.py       # 104 lines
│   │   └── wiki_client.py      # 110 lines
│   ├── routes/
│   │   ├── pages.py            # _layout + render_landing
│   │   ├── compare.py
│   │   └── api.py              # JSON + SSE
│   └── static/
│       ├── css/tokens.css      # 229 lines · Stitch 디자인 토큰
│       └── js/cytoscape-init.js # 82 lines · 그래프 스타일
│
├── pi-agent/                   # 인하우스 minimal LLM 에이전트
│   ├── runner.py               # 255 lines · CLI: run / health / smoke
│   ├── config.toml
│   ├── prompts/                # 4개 프롬프트 (ingest, update, lint, compare)
│   └── skills/                 # 2개 스킬 (3gpp-format, wiki-maintenance)
│
├── scripts/                    # 운영 스크립트 8개
│   ├── setup.sh
│   ├── run_dev.sh
│   ├── ci.sh
│   ├── bench.py
│   ├── demo.py
│   ├── check_ollama.sh
│   ├── download_3gpp_specs.sh
│   └── real_data_setup.sh
│
├── docs/                       # 7개 문서
│   ├── README.md (이 파일)
│   ├── api.json                # OpenAPI 3.0 spec (17 paths)
│   ├── handoff.md              # 프로덕션 배포 가이드
│   ├── architecture.md         # 시스템 아키텍처
│   ├── synthetic-specs.md      # dev 데이터 메모
│   ├── demo-script.md
│   ├── performance.md          # 벤치마크 결과
│   └── demo-results.md         # 데모 결과
│
├── neo4j-data/                 # Neo4j 영구 저장 (gitignored)
│
├── .sisyphus/
│   └── plans/                  # Momus-reviewed plan
│       ├── 3gpp-dashboard.md
│       └── 3gpp-dashboard-v12.md
│
└── .github/
    └── workflows/ci.yml        # GitHub Actions
```

---

## 라이선스

내부 프로젝트 (Internal).
