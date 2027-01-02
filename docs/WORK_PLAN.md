# 배포형 운영 플랫폼 구현 작업계획서

> 기준 설계: `docs/design/DESIGN.md` v0.2
> 상태: 제안·검토중
> 담당: Project Main 단일 writer
> 작업 규칙: 최신 `origin/main`에서 `codex/` branch와 `.worktree/`를 하나만 사용하고, checkpoint마다 commit·push한다. PR로만 main에 병합한다.

## 1. 목표와 범위

설계서의 Endpoint, API 키·tenant, Provider catalog, N:N routing, 분석·비용·모니터링을 구현한다. 설치형 CLI의 개인 실행 동작은 유지한다. Oracle/운영 배포는 개발 계획과 분리한다.

## 2. 단계 지도

| 단계 | 산출물 | 의존성 |
| --- | --- | --- |
| S0 계약 고정 | API·scope·Provider catalog·라우팅 결정 | DESIGN 승인 |
| S1 저장 모델·migration | Provider/Model/Routing/Key/usage/cost/audit schema | S0 |
| S2 Endpoint 인증 | OpenAI·Anthropic ingress, key·tenant·scope | S1 |
| S3 Provider catalog | 분석/LLM 선택형 등록과 Secret 참조 | S1 |
| S4 Routing engine | N:N binding, priority, fallback, fail-closed | S1·S3 |
| S5 운영 기능 | usage, pricing, budget, analytics, monitoring, audit | S2·S4 |
| S6 Console UX | Endpoint·키·Provider·Routing·Costs·Monitoring 화면 | S2~S5 |
| S7 통합 검증 | WSL 정식 DB·Provider sandbox·브라우저·OmniRoute 검증 | S1~S6 |

## 3. 단계별 상세 계획

### S0: 계약 고정

**설계 추적:** D-Endpoint, D-Credential, D-Provider, D-Routing, D-Operations

**수정 대상:** `docs/design/DESIGN.md`, `docs/WORK_PLAN.md`, `docs/WORK_STATUS.md`

**RED:** OpenAI/Anthropic 요청 예시, tenant 없는 요청, 폐기 key, 분석 Provider 실패, fallback 후보 없음 시나리오를 계약 테스트 fixture로 고정한다.

**GREEN:** 경로·헤더·scope·오류 코드·민감정보 비저장 규칙이 문서와 fixture에서 일치한다.

**완료 조건:** 신산님이 공개 계약, N:N routing, API key 보안, 비용·보존 경계를 승인한다.

### S1: 저장 모델과 migration

**파일:**
- Create: `migrations/versions/0004_managed_platform.py`
- Modify: `media_bridge_control/models.py`, `media_bridge_control/schemas.py`, `media_bridge_control/db.py`, `media_bridge_control/snapshots.py`
- Test: `tests/integration/test_managed_schema.py`, `tests/unit/test_secret_redaction.py`

**산출물:** provider catalog/provider/model/routing binding, service account/credential, usage/cost/budget/audit 모델과 인덱스. 키 원문은 저장하지 않고 digest·selector만 저장한다.

**RED:** duplicate binding, 다른 tenant 접근, 폐기 credential 재사용, snapshot에 secret 원문 포함 시 실패한다.

**GREEN:** upgrade·downgrade, tenant isolation, signed snapshot round-trip, redaction 테스트가 통과한다.

### S2: Endpoint와 인증

**파일:**
- Modify: `media_bridge_gateway/`, `media_bridge_control/api.py`, `media_bridge_control/credentials.py`, `media_bridge_control/security.py`
- Create: `tests/integration/test_openai_compatible_ingress.py`, `tests/integration/test_anthropic_compatible_ingress.py`

**산출물:** `/v1/models`, `/v1/responses`, `/v1/chat/completions`와 Anthropic 호환 변환, key·tenant·scope 검증, bounded safe error.

**RED:** bearer 누락/중복, tenant 누락, cookie 인증, unknown model, expired/revoked key, oversized body가 downstream 0회인지 고정한다.

**GREEN:** text JSON·SSE, model 목록, OpenAI/Anthropic 최소 요청, 실패 시 안전 오류가 통과한다.

### S3: Provider catalog와 선택형 등록

**파일:**
- Create: `media_bridge_control/provider_catalog.py`, `media_bridge_control/provider_registry.py`
- Modify: `media_bridge_control/api.py`, `media_bridge_control/secrets.py`
- Web: `web/src/operations/ProvidersPage.tsx`, `web/src/onboarding/ProviderStep.tsx`, `web/src/app/router.tsx`
- Test: `tests/unit/test_provider_catalog.py`, `web/src/operations/Operations.test.tsx`

**산출물:** OmniRoute 2026-09-19 카탈로그 조사 결과를 반영한 분석 Provider·Non-Vision LLM Provider 카탈로그, endpoint/protocol/model/capability 자동 채움, API 키·Secret 참조 입력, 연결 시험, OpenAI/Anthropic 고급 호환 endpoint 등록. 이미지 생성 전용 Provider는 분석 목록에서 제외한다.

**RED:** 임의 endpoint만 입력하고 catalog 없이 활성화, secret 원문 응답, kind가 분석/LLM과 불일치한 저장을 실패시킨다.

**GREEN:** Provider 선택 → 필요한 키만 입력 → 연결 시험 → enabled 전환과 Provider 없이 콘솔 이동 흐름이 통과한다.

### S4: N:N routing engine

**파일:**
- Create: `media_bridge_gateway/routing_profiles.py`, `media_bridge_gateway/provider_selection.py`
- Modify: `media_bridge_gateway/router.py`, `media_bridge_gateway/gateway.py`, `media_bridge_control/api.py`
- Test: `tests/unit/test_provider_selection.py`, `tests/integration/test_routing_profiles.py`

**산출물:** media type/model/tenant/cost/priority/fallback 조건을 포함한 routing profile과 binding. 분석 성공 후 Non-Vision LLM을 선택하며 미디어·정책 실패 시 호출하지 않는다.

**RED:** inactive provider, cycle, duplicate priority, capability 불일치, 모든 fallback 실패에서 downstream 0회 또는 bounded error를 확인한다.

**GREEN:** 1:1·N:N 조합, 기본 대상, fallback, health/예산 제한, OmniRoute target 선택이 통과한다.

### S5: 분석·비용·모니터링

**파일:**
- Create: `media_bridge_control/usage.py`, `media_bridge_control/costs.py`, `media_bridge_control/monitoring.py`
- Modify: `media_bridge_control/audit.py`, `media_bridge_gateway/`
- Test: `tests/integration/test_usage_cost_budget.py`, `tests/integration/test_operational_events.py`

**산출물:** usage/cost event, pricing, budget hard limit, provider utilization, activity/log/timeline/audit projection. 원문 요청·media·key는 집계에서 제외한다.

**RED:** 예산 초과 우회, tenant 간 집계 노출, secret/body 로그 기록을 실패시킨다.

**GREEN:** 성공·차단·실패·latency·token/size bucket 집계, 가격 계산, 예산 차단, 감사 조회가 통과한다.

### S6: 운영 Console UX

**파일:**
- Create: `web/src/operations/EndpointPage.tsx`, `web/src/operations/CredentialsPage.tsx`, `web/src/operations/RoutingProfilesPage.tsx`, `web/src/operations/CostsPage.tsx`, `web/src/operations/MonitoringPage.tsx`
- Modify: `web/src/app/router.tsx`, `web/src/styles/global.css`, `web/src/operations/ProvidersPage.tsx`
- Test: `web/src/operations/ManagedPlatform.test.tsx`, `tests/e2e/test_console_managed_platform.py`

**산출물:** Endpoint 복사/호환성 안내, key 발급·폐기, Provider 선택, N:N routing 편집, costs·analytics·monitoring·audit 화면과 empty/loading/error/read-only 상태.

**RED:** 1440px에서 overflow, 430px에서 입력 가림, 키 재노출, 권한 없는 action, Provider 빈 입력 강제가 재현되어야 한다.

**GREEN:** 1920×1080·1440×900·430×844에서 키보드·focus·label·status·오류 흐름을 실제 browser로 검증한다.

### S7: 통합 검증

**수정 대상:** `docs/WORK_STATUS.md`, `docs/DEVELOPMENT_ENVIRONMENT.md`, `docs/manuals/`, 배포 계획 문서

**검증:**

- 로컬 unit/typecheck/lint/build
- WSL-server 정식 PostgreSQL migration과 통합 테스트
- Provider sandbox 또는 승인된 실제 연결 시험
- 실제 OmniRoute에 배포형 HTTPS Endpoint와 service key를 등록한 최소 text 요청
- OpenAI·Anthropic 브라우저/API smoke
- 비용·모니터링·감사 화면 browser test

**완료 조건:** 필수 테스트·typecheck·lint·build·브라우저·DB·Provider·OmniRoute 검증이 모두 통과하고, 미검증 범위를 문서에 명시한다.

### MB-CANCEL-1: 동시 변환 중 취소와 시간 초과

**설계 추적:** DESIGN §4.3 MB-CANCEL-1. 검수·진행 기록은 WORK_STATUS의 `PMO-REVIEW MB-CANCEL-1`에 누적한다.

**선행 작업:** PR #68 동시 변환(main 49a482f, 운영 Data 배포 완료).

**수정 대상:** `media_bridge/gate.py`, `media_bridge_gateway/app.py`, `docs/manuals/developer/gateway.md`

**RED:** 실제 서버에 9장을 보내고 OCR 중과 사진 설명 중에 연결을 끊으면 남은 호출까지 모두 전송되는 것, 내부 취소 때 보낸 호출이 끝나지 않는 것을 재현한다.

**GREEN:** 네 경로 모두 끊긴 뒤 새 공급자 호출과 모델 요청 0건, 보낸 호출 전부 SETTLED, 남은 예약 0, 임시 파일 0. 공급자 시간 초과는 해당 호출만 HOLD이고 나머지는 SETTLED. 순서 유지와 정상 정산 등 기존 시험에 새 실패가 없다.

**시험:** `tests/control/integration/test_abandoned_conversions.py`, `tests/gateway/integration/test_parallel_images.py`, 전체 시험. 환경은 임시 PostgreSQL 16, 실제 uvicorn 서버와 소켓, 가짜 공급자다.

**배포·복귀:** 신산님 승인 뒤 Data만 교체한다. DB 변경은 없고 직전 이미지로 되돌린다.

**제외:** `/mcp/v2` 취소와 지연, 실제 Claude Desktop 지연 측정, 실제 공급자를 쓰는 시험.

### MB-V2-PARALLEL-1: `/mcp/v2` 동시 변환과 취소

**설계 추적:** DESIGN §4.4. 검수·진행 기록은 WORK_STATUS의 `PMO-REVIEW MB-V2-PARALLEL-1`에 누적한다.

**선행 작업:** MB-CANCEL-1(main 7cd521e, 운영 Data 배포 완료).

**수정 대상:** `media_bridge/gate.py`, `media_bridge/service.py`, `media_bridge/preparation_v2.py`, `media_bridge_gateway/provider_accounting.py`, `media_bridge_gateway/accounted_v2.py`, `media_bridge_gateway/app.py`, `media_bridge_gateway/entrypoints.py`, `docs/manuals/developer/gateway.md`

**RED:** 8장이 한 장씩만 처리되는 것, 변환 중 연결을 끊어도 8장을 모두 보내는 것, 실패·중단 영수증의 단계 자리가 견적과 맞아야 하는 것, 동시 변환 수를 설정할 수 없는 것을 실패하는 시험으로 고정한다.

**GREEN:** 8장을 4장씩 변환하고 결과·영수증은 견적 순서다. 연결이 끊기면 새 호출 0건, 보낸 호출 SETTLED, 남은 예약 0, 임시 파일 0이고 영수증이 바로 조회된다. 시간 초과는 그 호출만 HOLD다. 모든 영수증이 Eoul의 자리별 검사 규칙을 통과한다. 같은 견적 단계를 두 번 쓰지 못한다. 기존 시험에 새 실패가 없다.

**시험:** `tests/control/integration/test_accounted_parallel.py`, `tests/gateway/integration/test_mcp_v2_prepare.py`, `tests/gateway/integration/test_parallel_images.py`, 전체 시험. 환경은 임시 PostgreSQL 16, 실제 uvicorn 서버와 소켓, 가짜 공급자다. Eoul 검사 규칙은 eoul-gateway b1bae66e의 코드를 읽어 시험에 옮긴다.

**배포·복귀:** 신산님 승인 뒤 Data만 교체한다. DB 변경은 없고 직전 이미지로 되돌린다.

**제외:** 견적·표·영수증 계약 변경, Eoul 코드 변경, 실제 공급자와 실제 Claude Desktop 지연 측정(별도 승인).

### MB-STT-1: STT 엔진 등록

**설계 추적:** DESIGN §1 제품 정의, §4.5.

**수정 대상:** `media_bridge/speech.py`(신규), `media_bridge_control/provider_catalog.py`, `schemas.py`, `configuration.py`, `test_lab.py`, `api.py`, `media_bridge_gateway/entrypoints.py`, `runtime.py`, 관리 화면의 Provider·테스트 랩·첫 설정, 업무 매뉴얼

**수용 기준:** 범용 STT 엔진 5종을 목록에서 골라 등록한다. 키가 없는 엔진도 등록된다. 테스트 랩에서 음성이 텍스트로 바뀌어 LLM에 전달되고 음성 원본은 LLM에 가지 않는다. 무음과 엔진 실패에는 LLM 호출이 0건이다. STT 엔진을 등록해도 이미지·PDF 경로와 Eoul 견적은 그대로다.

**시험:** `tests/unit/test_speech.py`, `tests/control/unit/test_speech_provider.py`, `tests/control/integration/test_speech_engine_api.py`, `tests/gateway/unit/test_entrypoint.py`, 화면 시험, 전체 시험. 실제 엔진 시험은 ysna 서버의 STT 엔진으로 한다.

**배포·복귀:** 신산님 승인 뒤 Control과 Data를 교체한다. DB 변경은 없고 직전 이미지로 되돌린다. STT 엔진을 등록한 뒤 이전 Data로 되돌리면 STT가 들어간 경로에서 이미지 견적이 끊길 수 있으므로, 먼저 STT를 라우팅에서 빼고 다시 발행한다.

**제외:** 외부 API의 음성 입력, 음성 길이 정산, 긴 녹음, 음성 파일의 부가 정보 제거(MB-STT-2에서 일부 처리).

### MB-STT-2: 외부 프로그램의 음성 입력

**설계 추적:** DESIGN §4.6, `docs/superpowers/specs/2027-01-02-external-audio-input-design.md`의 0단계와 1단계. 세부 순서는 `docs/superpowers/plans/2027-01-02-external-audio-input.md`.

**수정 대상:** `media_bridge/audio_input.py`·`audio_cleaner.py`(신규), `gate.py`, `speech.py`, `openai_chat.py`, `openai_responses.py`, `media_bridge_gateway/routing.py`·`speech_route.py`(신규), `transaction.py`, `entrypoints.py`, `provider_accounting.py`, `deploy/images/audio/`(신규), `deploy/compose.yaml`, `migrations/versions/0022_speech_usage.py`, Control의 Provider·테스트 랩, 개인용 설치판의 입력 검사, 문서

**수용 기준:** 두 대화 API에 보낸 음성이 글자로 바뀌어 답변 모델에 전달되고 음성 원본은 가지 않는다. 엔진에는 정리한 소리만 가며 파일 이름과 부가 정보는 가지 않는다. 음성이 실패하면 모델 호출이 0건이고 음성을 빼고 답하지 않는다. 같은 음성은 같은 접근 키 안에서만 재사용한다. 정리 컨테이너는 외부로 통신하지 못한다. 기존 이미지·PDF·Eoul 시험에 새 실패가 없고 `/mcp`·`/mcp/v2`·`/v1/prepare`의 형식이 그대로다.

**시험:** `tests/gateway/integration/test_audio_input.py`, `tests/gateway/unit/test_speech_route.py`, `tests/audio_cleaner/`, `tests/control/integration/test_speech_usage.py`, `tests/packaging/`, 화면 시험, 전체 시험. 실제 엔진 시험은 ysna 서버의 STT 엔진과 모의 답변 모델로 한다. 공통 환경에는 PyAV가 없어 실제 파일을 푸는 `tests/audio_cleaner/test_clean.py`가 건너뛰어진다. 음성 정리를 바꾸면 `deploy/images/audio/requirements.in`, pytest, httpx를 설치한 별도 가상환경에서 `MEDIA_BRIDGE_REQUIRE_PYAV=1`로 `tests/audio_cleaner`를 반드시 실행하고 결과를 따로 적는다.

**배포·복귀:** 신산님 승인 뒤 음성 정리 컨테이너 → DB 0022와 Control → Data 순서로 바꾸고, 새 Data를 확인한 뒤에만 STT 엔진을 라우팅에 넣어 발행한다. 되돌릴 때는 STT를 라우팅에서 빼고 발행한 뒤 Data를 직전 이미지로 바꾼다. STT 사용 기록이 생긴 뒤에는 DB를 0021로 내릴 수 없으므로 0022를 아는 Control을 유지한다.

**제외:** 긴 녹음의 접수·조회, Eoul 견적·정산, ysna 엔진용 프록시 변경, 유료 시험.

## 4. 통합·branch·checkpoint

각 Stage는 RED 테스트 → 최소 구현 → GREEN → 해당 범위 검증 → commit → SSH alias push 순서로 진행한다. branch는 최신 `origin/main`에서 하나만 만들고 `.worktree`에서 checkout한다. PR은 정확한 검증 commit으로만 생성하며, main 병합 후 merged-main smoke와 branch/worktree 삭제를 수행한다.

## 5. 위험·rollback·승인 경계

- 공개 Endpoint·API 계약 변경: 설계 승인 필요. rollback은 이전 snapshot과 이전 image로 되돌린다.
- DB schema/migration·persistent data: 별도 승인과 backup/restore 검증 필요.
- 인증·권한·Secret: 원문 노출 없이 security review와 폐기 검증 필요.
- 실제 Provider 비용·OmniRoute 운영 연결: sandbox 우선, 운영 호출은 별도 승인.
- Anthropic 변환·tenant header 계약이 확정되지 않으면 S2/S7 완료로 판정하지 않는다.

## 6. 계획 변경 이력

| 일시 | 변경 | 이유 | 승인 |
| --- | --- | --- | --- |
| 2026-09-18 | 초안 작성 | 설치형과 차별되는 배포형 운영 범위 확정 | 검토중 |
| 2027-01-02 | MB-STT-1 추가 | 제품 정의를 "글자만 다루는 모델 앞에 엔진을 넣는 틀"로 바로잡고 STT 엔진 등록부터 개발 | 신산님 지시 |
| 2027-01-02 | MB-STT-2 추가 | 외부 프로그램이 보낸 음성을 STT 엔진을 거쳐 답변 모델에 전달 | 신산님 승인(0·1단계 코드 작성) |
