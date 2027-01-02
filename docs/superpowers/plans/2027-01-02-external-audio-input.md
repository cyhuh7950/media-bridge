# 외부 음성 입력 구현 계획 (MB-STT-2, 0·1단계)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** `/v1/chat/completions`와 `/v1/responses`로 온 음성을 STT 엔진이 글자로 바꾸고 텍스트 모델이 답한다.

**Architecture:** 정규화 단계가 음성을 내부 형식 `AudioPart`로 만든다. gate는 이미지와 같은 작업 목록에서 음성만 `SpeechEngine`으로 보낸다. 엔진은 음성 정리 컨테이너 → 사용량 기록 → STT 순서로 부른다. 공개 형식(`MediaPart`, `/mcp`, `/mcp/v2`, `/v1/prepare`)은 바꾸지 않는다.

**Tech Stack:** Python 3.12, httpx, SQLAlchemy/Alembic, PyAV 19.2.0(정리 컨테이너 전용), React.

**Spec:** `docs/superpowers/specs/2027-01-02-external-audio-input-design.md` (신산님 2027-01-02 승인)

## Global Constraints

- 실패하는 시험을 먼저 쓴다. 기존 시험을 지우거나 약하게 하지 않는다. 파일은 CRLF를 유지한다.
- 음성 원본, 인식한 글자, 키, 파일 이름을 로그·DB·디스크에 남기지 않는다.
- STT 제한 시간 기본 30초(`MEDIA_BRIDGE_SPEECH_TIMEOUT_SECONDS`). 길이 제한은 기본 없음. 글자 재사용 30분.
- PyAV는 `deploy/images/audio`에만 설치한다. `requirements.lock`, `pyproject.toml`, `.deb`, npm에 넣지 않는다.
- STT가 실패하면 텍스트 모델을 부르지 않는다. 원본 음성을 대신 보내지 않는다.
- 커밋, 병합, 배포, 프록시 변경, 유료 호출은 신산님 승인 뒤에 한다.

## Review Focus

- 음성만 있고 글자가 없는 메시지: 인식한 글자만으로 답한다.
- 같은 메시지에 이미지와 음성이 섞임: 번호가 순서대로 붙고 이미지 결과는 전과 같다.
- 분석 엔진이 음성뿐인 라우팅: 글자만 보낸 요청은 정상 처리된다(지금은 `conversion_failed`).
- 발행 뒤 엔진 주소가 바뀜: 녹음도 키도 보내지 않는다.
- 정리 컨테이너가 꺼짐: 음성만 502로 실패하고 이미지와 글자는 그대로다.

## Tasks

### Task 1: 빠지던 음성 막기
**Files:** `media_bridge/openai_responses.py`, `media_bridge_gateway/downstream.py`, `media_bridge_local/core/openai_responses.py`, `media_bridge_local/gateway/downstream.py`, `media_bridge_gateway/app.py`, `media_bridge/speech.py`; Test: `tests/gateway/integration/test_audio_input.py`, `tests/unit/test_speech.py`
- [ ] 시험: 이전 메시지의 음성이 모든 공급자 방식과 `previous_response_id`에서 조용히 빠지지 않는다. Chat의 상세 오류가 전달된다. Deepgram 요청에 `mip_opt_out=true`가 있다. 개인용 설치판은 음성을 거절한다.
- [ ] 구현: 검사에 `input_audio` 종류, `audio_url` 키, `data:audio/`를 더한다. `except ChatNormalizationError`를 `ValueError` 앞으로 옮긴다.

### Task 2: 음성 정리 컨테이너
**Files:** Create `deploy/images/audio/{Dockerfile,requirements.in,requirements.lock,server.py,clean.py}`; Modify `deploy/compose.yaml`; Test `tests/audio_cleaner/`, `tests/packaging/`
**Produces:** `POST /clean?format=wav|mp3|m4a|ogg|webm|flac` → 200 `audio/flac` + `X-Audio-Milliseconds`; 415 `unsupported_audio`; 413 `audio_too_large`; 503 `busy`. `GET /health`.
- [ ] 시험: 여섯 형식의 길이와 부가 정보 제거, 머리글을 속인 파일, 깨진 파일, 크게 불어나는 파일, 재생 목록 위장, 시간 초과, 컨테이너의 외부 통신 차단.
- [ ] 구현: 요청마다 자식 프로세스에서 풀고 상한을 넘으면 끝낸다.

### Task 3: 사용량 기록과 엔진 설정
**Files:** `migrations/versions/0022_speech_usage.py`, `media_bridge_control/{models,entrypoints,schemas,configuration,provider_catalog}.py`, `deploy/scripts/migrate.py`, `media_bridge_gateway/provider_accounting.py`, `web/src/operations/ProvidersPage.tsx`; Test: control·web
**Produces:** `RecordedSpeechBackend(backend, writer, provider_id, model_id)`; `providers.max_audio_seconds`(없으면 제한 없음); catalog `max_audio_bytes`.
- [ ] 시험: 단가 없음·0·있음, 거절은 비용 0, 결과 모름은 보류, 한도 있는 tenant에서 단가 최대 수량 초과는 보내기 전에 거절, 0022 적용과 STT 기록이 있을 때 되돌리기 거절.

### Task 4: gate와 두 API 연결
**Files:** Create `media_bridge/audio_input.py`(`AudioPart`, `ModelInputRequest`, 형식 판별), `media_bridge/audio_cleaner.py`(`AudioCleaner.clean`), `media_bridge_gateway/{speech_route,routing}.py`; Modify `openai_chat.py`, `openai_responses.py`, `detector.py`, `gate.py`, `transaction.py`, `entrypoints.py`, `runtime.py`, `downstream.py`
**Consumes:** Task 2의 HTTP 형식, Task 3의 `RecordedSpeechBackend`.
**Produces:** `PreRequestGate(speech_engine_for: Callable[[str], SpeechEngine | None] | None)`, `SpeechEngine.transcribe(part, deadline, stopped) -> str`, `GateFailureError.http_status`.
- [ ] 시험: 설계 §8의 입력·처리·재사용·회귀 행.

### Task 5: 테스트 랩, 문서, 전체 확인
- [ ] 테스트 랩 음성이 정리 컨테이너를 거친다. README, DESIGN, 매뉴얼, WORK_PLAN, WORK_STATUS를 고친다.
- [ ] 독립 검토, 전체 시험, ysna 엔진으로 실제 음성 시험(Solar는 모의).
