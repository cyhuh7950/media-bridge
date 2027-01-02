# Media Bridge 배포형 운영 플랫폼 설계

> 상태: 제안·검토중
> 버전: 0.2
> 작성: 어울
> 기준: 신산님 요구사항 정리, 2026-09-18

## 1. 문제와 목표

**제품 정의(신산님, 2027-01-02):** Media Bridge는 미디어를 변환하는 제품이 아니라 Solar처럼 글자만 다루는 모델을 보완하는 틀이다. 모델이 다루지 못하는 입력은 모델 앞에 넣은 엔진이 처리한다. OCR 엔진을 넣으면 이미지 속 글자를, 사진 설명 엔진을 넣으면 사진을, STT 엔진을 넣으면 음성을 다룰 수 있다. 어떤 입력을 지원하는지는 제품의 고정 기능이 아니라 앞에 넣은 엔진이 결정한다.

설치형 Media Bridge는 한 PC에서 단일 사용자가 미디어를 분석하고 Non-Vision LLM으로 전달하는 개인 실행 환경이다. 배포형은 서버의 공용 Endpoint를 통해 여러 LLM·Agent·사용자가 호출하고, Provider·키·라우팅·비용·운영 상태를 중앙에서 관리해야 한다.

목표는 다음과 같다.

- 외부 클라이언트가 OpenAI 호환 또는 Anthropic 호환 Endpoint로 Media Bridge를 등록하고 호출한다.
- 사용자·클라이언트별 API 키, tenant, 권한, 만료와 폐기를 관리한다.
- 모델 앞에 둘 분석 엔진(OCR, 사진 설명, STT)과 Non-Vision LLM Provider를 카탈로그에서 선택하고 필요한 키만 설정한다.
- 분석 Provider와 Non-Vision LLM Provider를 명시적인 라우팅 프로필로 N:N 연결한다.
- 요청·사용량·비용·Provider 상태·오류·감사 이벤트를 운영자가 확인한다.
- 미디어 검증·분석·정제에 실패하면 LLM 호출을 하지 않는 fail-closed 경계를 유지한다.

## 2. 비목표

- 설치형 CLI의 단일 사용자 lifecycle을 배포형 관리 화면으로 대체하지 않는다.
- Provider API 키 원문을 DB·로그·snapshot·브라우저 저장소에 보관하지 않는다.
- 모든 Provider를 자동으로 발견하거나 임의의 endpoint를 안전성 검증 없이 허용하지 않는다.
- embedding·reranker·비디오는 이 설계의 범위가 아니다. 음성은 STT 엔진을 등록했을 때만 처리하며, 현재 범위는 §4.5와 §4.6을 따른다.
- 운영 배포·인증서·실제 외부 비용 호출은 개발 작업의 완료로 간주하지 않는다.

## 3. 역할과 권한

| 역할 | 권한 |
| --- | --- |
| 기본 관리자 `admin` | 삭제 불가. 시스템·사용자·Provider·라우팅·비용·감사 설정을 관리한다. 기본 비밀번호는 `admin`이며 변경 기능은 제공하지 않는다. 2단계 인증을 요구한다. |
| 운영 관리자 | Provider·모델·라우팅·비용·모니터링·키를 관리한다. 계정·보안 정책 변경은 제한할 수 있다. |
| 사용자/서비스 계정 | 자신에게 발급된 API 키와 허용된 tenant·모델·정책으로 Endpoint를 호출한다. |
| 조회자 | 대시보드·상태·통계·감사 결과를 읽지만 Secret·키 원문·변경 기능은 사용할 수 없다. |

## 4. 핵심 흐름

### 4.1 외부 요청

```text
LLM·Agent·OmniRoute
  -> HTTPS /v1/responses 또는 /v1/chat/completions
  -> API key·tenant 인증 및 권한 확인
  -> 모델·라우팅 프로필 선택
  -> media가 있으면 분석 Provider 선택·실행
  -> 원본 제거·정제된 텍스트 생성
  -> Non-Vision LLM Provider 선택·호출
  -> 호환 응답과 사용량·비용 이벤트 반환
```

Anthropic 호환 요청은 내부 정규화 후 동일한 미디어·라우팅 경계를 통과하고, 응답은 요청된 Anthropic 형식으로 반환한다. 알 수 없는 모델, 만료·폐기된 키, 비활성 Provider, 정책 위반, 분석 실패는 downstream 호출 0회로 종료한다.

### 4.2 Provider 연결

분석 Provider와 LLM Provider는 1:1 고정 연결이 아니라 **라우팅 프로필을 통한 N:N 연결**을 기본으로 한다.

```text
분석 Provider A ─┬─ LLM Provider A
분석 Provider B ─┼─ LLM Provider B
분석 Provider C ─┴─ OmniRoute
```

라우팅 프로필은 입력 미디어 유형, 모델 capability, tenant, 우선순위, 비용 상한, fallback 순서를 명시한다. 시스템은 프로필을 기준으로 자동 선택하되, 운영자가 승인하지 않은 조합을 임의로 만들지 않는다.

### 4.3 변환 중 취소와 시간 초과 (MB-CANCEL-1)

2026-12-24 신산님 지시로 추가했다. 이미지·PDF를 동시에 변환하는 `/v1/chat/completions`, `/v1/responses`, `/v1/prepare`, `/mcp`에 적용한다. 화면은 없고 호출 프로그램과 운영자의 업무를 기준으로 한다. `/mcp/v2`의 취소 처리와 지연 개선은 이 항목에서 제외한다.

| 업무 ID / 상황 | 사용자가 할 일 | 사용자에게 남겨야 하는 이유 | 제품이 대신할 일·근거 | 결과 확인·실패 시 다음 행동 |
| --- | --- | --- | --- | --- |
| MB-CANCEL-1 · 요청자가 취소하거나 앞단이 시간 초과로 연결을 끊음 | 연결을 끊는다. 별도 취소 요청은 없다 | 더 기다릴지는 요청자만 결정할 수 있다 | 남은 공급자 호출과 모델 요청을 보내지 않는다. 이미 보낸 호출은 끝까지 기다려 정산하고 임시 파일을 지운다 | 운영자는 정산 기록에서 보낸 호출이 SETTLED이고 남은 예약이 0인지 확인한다. 요청자는 같은 요청을 다시 보낼 수 있고 새 변환으로 처리된다 |
| MB-CANCEL-1 · 공급자가 시간 안에 답하지 않음 | 자동 처리 | 직접 조작이 없다. 실패 사실은 오류 응답으로 알려야 다시 보낼지 정할 수 있다 | 새 호출을 멈추고 함께 보낸 호출은 정산한다. 답이 없는 호출은 청구 여부를 알 수 없어 예약액을 HOLD로 남긴다 | 요청자는 안전한 오류 코드를 받고 다시 보낼 수 있다. 운영자는 HOLD 기록을 공급자 청구와 대조한다 |
| MB-CANCEL-1 · 서버 안에서 변환 작업이 취소됨 | 자동 처리 | 직접 조작이 없다 | 이미 보낸 호출의 정산과 임시 파일 삭제를 마치고 새 호출은 보내지 않는다 | 정산 기록과 빈 임시 폴더로 확인한다. 컨테이너 강제 종료 때는 정산을 보장하지 못하므로 진행 중인 요청이 없을 때 교체한다 |

### 4.4 `/mcp/v2` 동시 변환과 취소 (MB-V2-PARALLEL-1)

2026-12-24 신산님 지시("개선 진행")로 추가했다. Eoul이 쓰는 `/mcp/v2`도 §4.3과 같은 규칙으로 여러 장을 동시에 변환하고, 요청자가 떠나면 멈춘다. 화면은 없다. Eoul 변경 없이 기존 accounting/v1 계약 안에서 처리한다.

| 업무 ID / 상황 | 사용자가 할 일 | 사용자에게 남겨야 하는 이유 | 제품이 대신할 일·근거 | 결과 확인·실패 시 다음 행동 |
| --- | --- | --- | --- | --- |
| MB-V2-PARALLEL-1 · 여러 장을 한 번에 변환 | 지금처럼 견적을 받고 서명한 표와 이미지를 보낸다 | 비용 승인은 요청자만 할 수 있다 | 설정한 수만큼 동시에 변환한다. 호출마다 견적의 자기 자리(몇 번째 이미지의 어느 단계)를 한 번만 쓴다. 결과와 영수증은 견적 순서로 만든다 | 영수증이 PREPARED이고 단계 순서가 견적과 같다. 실패하면 오류 상태와 영수증을 받고 새 견적으로 다시 보낸다 |
| MB-V2-PARALLEL-1 · 요청자가 연결을 끊거나 한 장이 실패 | 연결을 끊는다. 별도 취소 요청은 없다 | 더 기다릴지는 요청자만 결정할 수 있다 | 남은 호출을 보내지 않고 보낸 호출은 정산한다. 연결이 끊긴 뒤에도 영수증을 만들고 쓰지 않은 예약을 바로 푼다. 보내지 않은 앞 단계는 금액 0의 RELEASED로 적어 견적과 자리를 맞춘다 | 요청자는 영수증 조회로 실제 비용을 확인한다. 답이 없던 호출만 HOLD로 남는다. 같은 멱등 키로는 다시 변환하지 않으므로 새 키로 보낸다 |
| MB-V2-PARALLEL-1 · 동시 변환 수 변경 | 필요한 운영자만 `MEDIA_BRIDGE_PARALLEL_MEDIA`를 바꾸고 Data를 다시 시작한다 | 공급자 계약의 분당 한도는 제품이 조회할 수 없다 | 설정이 없으면 4를 쓴다. 1~16만 받고 벗어나면 시작을 거부한다. 모든 변환 경로에 똑같이 적용한다 | 시작 로그와 상태 확인으로 적용 여부를 본다. 공급자가 429로 거절하면 값을 낮춘다 |

- 기본값 4는 PR #68부터 직접 경로에 쓰던 값이다. 공급자별 최적값을 잰 것은 아니다. 상한 16은 공급자 연결 풀 20개를 한 요청이 모두 차지하지 않게 정했다.
- 정산을 쓰지 않는 `prepare_for_model`은 같은 멱등 키의 요청이 한 변환을 나눠 쓴다. 기다리는 요청자가 모두 떠났을 때만 멈추며, 멈춘 뒤 같은 키로 다시 보내면 새로 변환한다.

### 4.5 STT 엔진 등록 (MB-STT-1)

음성을 다루려면 Solar 앞에 STT 엔진을 넣는다. 특정 회사나 서버에 묶지 않고 아래 세 방식으로 범용 엔진을 등록한다.

| 방식(protocol) | 등록할 수 있는 엔진 | 인증 | 텍스트 위치 |
| --- | --- | --- | --- |
| `openai-audio-transcriptions` | OpenAI, Groq, 같은 규격을 쓰는 자체 운영 엔진 | `Authorization: Bearer` 또는 없음 | `text` |
| `deepgram-listen` | Deepgram | `Authorization: Token` | `results.channels[0].alternatives[0].transcript` |
| `elevenlabs-speech-to-text` | ElevenLabs | `xi-api-key` | `text` |

- STT 엔진은 유형 `analysis`, capability `audio` 하나로 저장한다. 이미지용 capability와 섞거나 다른 방식과 조합하면 `speech_provider_invalid`로 거절한다. 엔진마다 받을 최대 길이(초)를 정할 수 있고 기본은 제한 없음이다(§4.6).
- 목록에서 고른 엔진과 방식이 다르면 같은 오류로 거절한다. Gateway가 목록 이름으로 문서·사진 엔진을 고르기 때문이다.
- STT 엔진을 다른 엔진이나 다른 서버 주소로 바꾸면 저장된 키를 지운다. 이전 회사의 키가 새 주소로 전송되는 것을 막는다.
- 주소는 HTTPS만 받는다. 키가 없는 사내 엔진은 API 키를 비워 등록하며, 이때 인증 헤더를 보내지 않는다.
- 들어온 입력에 맞는 엔진을 고른다. 음성은 라우팅에 있는 활성 STT 엔진으로, 이미지와 PDF는 STT가 아닌 엔진으로만 간다. 등록 순서와 이름은 영향을 주지 않는다.
- 말소리가 없거나 엔진이 실패하면 LLM을 호출하지 않는다.
- 파일 이름은 엔진에 보내지 않는다. 음성 파일 안의 부가 정보(제목, 위치 등)는 §4.6의 음성 정리 컨테이너가 지운다.
- 테스트 랩 상단 시험은 최대 2 MiB이며 외부 API와 같은 정리 과정을 거친다.

### 4.6 외부 프로그램의 음성 입력 (MB-STT-2)

외부 프로그램이 `/v1/chat/completions`나 `/v1/responses`로 보낸 음성을 라우팅에 등록한 STT 엔진이 글자로 바꾸고, 답변 모델은 그 글자를 받는다. 검토 과정과 근거는 [설계안](../superpowers/specs/2027-01-02-external-audio-input-design.md)에 있다.

| 업무 ID / 상황 | 사용자 조작 | 근거 | 제품 처리 | 결과·복구 |
| --- | --- | --- | --- | --- |
| MB-STT-2 · 음성 켜기 | STT 엔진을 등록하고 라우팅에 넣어 발행한다 | 어느 회사에 녹음을 보낼지는 운영자만 정할 수 있다 | 발행한 내용을 다음 요청부터 적용하며 재시작이 필요 없다. 길이 제한은 비워 두면 없다 | 라우팅에서 빼고 발행하면 꺼진다 |
| MB-STT-2 · 음성 보내기 | OpenAI 방식 그대로 음성을 보낸다 | 프로그램이 이미 쓰는 형식이다 | 형식 확인, 부가 정보 제거, 길이 측정, 엔진 선택, 사용량 기록을 모두 제품이 한다 | 실패하면 모델을 부르지 않고 원인별 오류를 돌려준다 |

- **엔진 선택:** 답변 모델에 지정된 라우팅 프로필(없으면 첫 활성 프로필)의 첫 활성 STT 엔진을 쓴다. 다른 프로필의 엔진으로 대신 보내지 않는다. 보내기 직전에 저장된 상태·주소·방식·모델·키 유무가 발행한 내용과 다르면 보내지 않는다.
- **모델 능력과 무관:** 이미지를 직접 보는 모델도 음성은 항상 STT를 거친다. 음성 원본이 답변 모델로 나가려 하면 보내기 전 마지막 검사가 막는다.
- **음성 정리 컨테이너:** 비밀값과 외부 통신이 없는 전용 컨테이너가 소리만 꺼내 16 kHz 한 채널 FLAC으로 다시 만들고 길이를 잰다. 음성은 디스크에 쓰지 않는다. 컨테이너가 없으면 음성만 실패하고 원본을 대신 보내지 않는다.
- **시간:** 정리와 인식, 현재와 이전 대화의 음성을 모두 합쳐 `MEDIA_BRIDGE_SPEECH_TIMEOUT_SECONDS`(기본 30초) 안에 끝나야 한다.
- **재사용:** 같은 접근 키가 같은 음성을 같은 엔진에 다시 보내면 앞서 얻은 글자를 쓴다. 메모리에만 `MEDIA_BRIDGE_TRANSCRIPT_REUSE_SECONDS`(기본 1,800초, 0이면 끔) 동안 두며 `store: false` 요청은 보관하지 않는다.
- **사용량:** 단계 `STT`, 단위 `audio_seconds`(초, 올림)로 기록한다. 길이는 Bridge가 잰 값이다. 단가가 없으면 "단가 없음"으로 적고 처리한다. 금액 한도가 있는 tenant는 기존 규칙대로 거절한다.
- **오류:** `speech_provider_unavailable`·`unsupported_audio`·`audio_too_long`·`speech_not_detected`는 400, `speech_timeout`은 504, `speech_failed`는 502다.
- **한계:** 중간에 잘린 파일은 앞부분만 인식될 수 있다. 녹음 속 지시문을 모델이 따를 위험은 줄이지만 없애지 못한다.
- **받지 않는 곳:** `/mcp`, `/mcp/v2`, `/v1/prepare`, `/assets`, 개인용 설치판. 이전 대화에 음성이 있어도 빼고 답하지 않고 거절한다.
- **다음 범위(별도 승인):** 긴 녹음의 접수·조회, Eoul 견적과 정산.

## 5. 기능 요구사항과 수용 기준

### Endpoint·호환성

- `GET /v1/models`로 활성 모델을 OpenAI 형식으로 제공한다.
- `POST /v1/responses`와 `POST /v1/chat/completions`를 제공한다.
- Anthropic 호환 경로와 요청·응답 변환 계약을 별도 명시한다.
- 운영 Endpoint는 HTTPS reverse proxy 뒤에 두며, 설치형 loopback 주소를 배포형 설정에 노출하지 않는다.
- OmniRoute에는 배포형 주소와 Media Bridge 서비스 키를 등록해 최소 text 요청을 성공시킨다.

### API 키·tenant

- 관리자가 사용자/서비스 계정별 키를 발급·폐기·만료시킬 수 있다.
- 원문은 발급 순간 한 번만 반환하고 이후 selector·digest·scope·tenant·상태만 저장한다.
- `Authorization: Bearer`와 tenant 경계를 검증한다. 중복 헤더·쿠키 인증·알 수 없는 tenant는 거부한다.
- scope는 최소 `models:read`, `responses:invoke`, `assets:write`로 분리한다.

### Provider 카탈로그

- 분석 Provider와 Non-Vision LLM Provider를 별도 유형으로 제공한다.
- 카탈로그에서 선택하면 endpoint·protocol·지원 capability·필수 Secret 환경변수 이름을 채운다.
- 사용자는 API 키 원문 또는 승인된 Secret 참조만 입력하며 Provider 이름과 endpoint를 임의로 입력하는 기본 흐름을 사용하지 않는다.
- 지원 목록 밖의 OpenAI 호환·Anthropic 호환 endpoint는 고급 등록에서 endpoint·protocol·모델 capability·Secret 참조를 명시하고 연결 시험을 통과해야 활성화한다.
- OmniRoute는 Non-Vision LLM Provider 후보로 등록할 수 있다. 이는 분석 Provider 등록과 분리한다.

#### OmniRoute 참조 결과와 Media Bridge 1차 목록

2026-09-19 OmniRoute `공급자` 화면의 현재 카테고리와 Provider 카드를 확인했다. OmniRoute에는 `API 키 호환 제공자`, `API 키 제공자`, `Image Providers`, `Local Providers` 등이 있으며, `OpenAI 호환 추가`와 `Anthropic 호환 추가`로 알려지지 않은 endpoint를 등록할 수 있다. `Image Providers`의 Black Forest Labs·Recraft·Stability AI 등은 이미지 생성 Provider이므로 Media Bridge의 이미지 **분석** Provider 목록에 자동 포함하지 않는다.

Media Bridge 카탈로그는 OmniRoute 전체 348개를 복사하지 않고, 실제 계약과 capability가 확인된 항목만 다음처럼 제공한다.

| 유형 | 1차 선택 목록 | Media Bridge 역할 | 기본 프로토콜/확인 |
| --- | --- | --- | --- |
| 분석 | Upstage Document Parse | 문서·PDF·스크린샷 OCR | `document-digitization`; 현재 설치형·배포형 기본 분석 계약 |
| 분석 | OpenAI Vision endpoint | 이미지 장면·텍스트 분석 | OpenAI Chat Completions 또는 Responses; vision capability 모델 확인 필요 |
| 분석 | Anthropic Vision endpoint | 이미지 분석 | Anthropic Messages; vision capability 모델 확인 필요 |
| 분석 | Google Gemini Vision endpoint | 이미지 분석 | Gemini 호환; 모델별 이미지 capability 확인 필요 |
| 분석 | 사용자 정의 OpenAI/Anthropic 호환 Vision endpoint | 사내·자체 호스팅 분석 | 고급 등록에서 protocol·capability·모델을 명시하고 연결 시험 |
| 분석 | OpenAI·Groq·Deepgram·ElevenLabs STT | 음성을 글자로 인식 | §4.5의 방식 |
| 분석 | 사용자 정의 STT (OpenAI 호환) | 사내·자체 호스팅 음성 인식 | 주소만 필수. 모델과 키는 엔진이 요구할 때 입력 |
| Non-Vision LLM | OmniRoute | 여러 LLM으로의 배포형 downstream | OpenAI 호환 endpoint; 배포형 Media Bridge에서 우선 연결 |
| Non-Vision LLM | OpenAI | 텍스트 생성 | OpenAI Chat Completions/Responses; text-only 모델 선택 |
| Non-Vision LLM | Anthropic | 텍스트 생성 | Anthropic Messages; text-only 모델 선택 |
| Non-Vision LLM | Google Gemini | 텍스트 생성 | Gemini 호환; text-only 모델 선택 |
| Non-Vision LLM | Upstage Solar | 텍스트 생성 | OpenAI 호환; 현재 설치형 기본 Solar profile |
| Non-Vision LLM | Mistral | 텍스트 생성 | OpenAI 호환 또는 Provider native contract 확인 |
| Non-Vision LLM | Groq | 텍스트 생성 | OpenAI 호환; 모델별 capability 확인 |
| Non-Vision LLM | DeepSeek | 텍스트 생성 | OpenAI 호환; 모델별 capability 확인 |
| Non-Vision LLM | OpenRouter | 다중 모델 gateway | OpenAI 호환; 실제 route/model readiness 확인 |
| Non-Vision LLM | Ollama·vLLM·LM Studio | 사설망·자체 호스팅 텍스트 모델 | OpenAI 호환; 배포형에서 endpoint 접근성 확인 |
| Non-Vision LLM | 사용자 정의 OpenAI/Anthropic 호환 endpoint | OmniRoute에 아직 없는 LLM | endpoint·protocol·모델·Secret 참조를 입력하고 connection test 후 활성화 |

위 목록의 Provider 선택과 모델 활성화는 별개다. Provider를 선택한 뒤에도 실제 모델 ID, text-only/vision capability, protocol, endpoint health를 확인해야 한다. OmniRoute의 `API 키 제공자`에 포함된 230개 항목은 Media Bridge에서 자동 노출하지 않고, 카탈로그 확장 검토 대상으로 둔다. API 키가 없거나 이미지 생성만 제공하는 Provider는 분석·Non-Vision 목록에서 제외한다.

#### 키 입력과 자동 설정

카탈로그 선택 시 endpoint, protocol, 지원 endpoint, 기본 capability와 Secret 환경변수 참조를 자동으로 채운다. 사용자는 API 키 또는 승인된 Secret 참조만 입력한다. Provider의 실제 키 원문은 서버 Secret에 저장하고, 화면에는 selector·상태·마지막 연결 시험 결과만 표시한다. 알려지지 않은 LLM은 `OpenAI 호환 추가` 또는 `Anthropic 호환 추가`로 등록하되, 동일한 connection test와 모델 capability 확인을 통과해야 한다.

### 라우팅·모델

- Provider, 모델, capability, tenant, 분석기 조합을 참조하는 라우팅 프로필을 생성·수정·비활성화한다.
- 기본 대상과 fallback 순서를 명시하고 health·quota·cost 정책에 따라 선택한다.
- `active` Provider와 모델만 발행된 snapshot에 포함한다.
- 모델 등록의 `input_modalities`는 Media Bridge가 받아 분석할 수 있는 입력 범위이며 downstream LLM의 원본 미디어 처리 capability를 뜻하지 않는다. 이미지/PDF는 연결된 분석 Provider로 변환·정제한 뒤 Non-Vision LLM에 전달한다.
- 원본 PDF 직접 전달은 `pdf_passthrough_verified`가 명시적으로 확인된 경우에만 허용한다. 이미지 입력에는 원본 직접 전달 검증 필드가 없으므로 분석 단계를 거친다.

### 분석·비용·모니터링

- 요청 수, 입력·출력 토큰, media 크기, latency, 성공·차단·실패, Provider별 사용량을 집계한다.
- Provider별 가격표와 모델별 단가를 관리하고 요청별 추정 비용과 기간별 확정 비용을 구분한다.
- tenant·사용자·Provider·모델별 예산과 hard limit을 지원한다. 한도를 넘으면 호출을 차단한다.
- 활동, 애플리케이션 로그, proxy 로그, console 로그, timeline, conversation, authorization/MCP/A2A 감사 이벤트를 민감정보 없이 제공한다.
- 운영 상태, runtime, 연결 복구력, Provider readiness를 별도로 표시한다.

## 6. 데이터 모델과 보존

핵심 엔터티는 `users`, `service_accounts`, `tenants`, `api_credentials`, `provider_catalog`, `providers`, `models`, `routing_profiles`, `routing_bindings`, `price_rules`, `budgets`, `usage_events`, `audit_events`, `snapshots`이다.

- `api_credentials`: selector, digest, scopes, tenant_id, expires_at, revoked_at, last_used_at만 저장한다.
- `providers`: kind(`analysis` 또는 `llm`), catalog_id, endpoint 참조, secret_ref, capability, status를 저장한다.
- `routing_bindings`: analysis_provider_id, llm_provider_id, media_type, model_id, priority, fallback_group, policy 조건을 저장한다.
- 요청 본문·media·API 키·provider 응답 원문은 운영 이벤트와 usage 집계에 저장하지 않는다.
- 원본 asset과 임시 변환물은 tenant 경계·TTL·명시적 삭제를 적용한다.
- 비용·사용량 이벤트는 재집계 가능한 request_id, tenant, provider, model, token/size/latency bucket을 보존한다.

## 7. 화면 정보구조

```text
Dashboard
├─ Endpoint
├─ API 키·사용자·Tenant
├─ Provider
│  ├─ 분석 Provider
│  ├─ Non-Vision LLM Provider
│  └─ 호환 endpoint 고급 등록
├─ Models
├─ Routing Profiles
├─ Policies
├─ Analytics / Usage / Provider Utilization
├─ Costs / Pricing / Budget
├─ Monitoring / Activity / Logs / Timeline / Conversations
├─ Audit
└─ System / Runtime / Connections / Test Lab
```

초기 설정은 관리자·2단계 인증·Endpoint 확인 뒤, Provider 선택과 키 설정을 기능별로 선택적으로 진행한다. Provider를 사용하지 않는 경우 콘솔로 이동할 수 있으며, 빈 endpoint·빈 Provider 이름을 먼저 입력하게 하지 않는다.

## 8. 보안·비기능 요구사항

- Secret은 환경변수·Docker Secret·외부 Secret Store 참조만 허용한다.
- API 키·Provider Secret·요청 본문·media·OCR/Vision 결과를 로그와 analytics에 기록하지 않는다.
- 모든 변경은 actor, 대상, 결과, request id를 감사 이벤트로 남긴다.
- 인증 실패·분석 실패·downstream 실패는 안전한 오류 코드만 반환한다.
- 1920×1080, 1440×900, 430×844에서 주요 관리 흐름을 검증한다.
- 키보드 focus, label, empty/loading/error/permission 상태와 4.5:1 본문 대비를 검증한다.
- Provider connection test, route preview, downstream 호출은 명시적 action으로 분리한다.

## 9. 미결정·승인 경계

- Anthropic 호환의 정확한 경로·streaming·tool 계약
- OmniRoute가 tenant 헤더를 전달하는 방식. 지원하지 않으면 Media Bridge 인증 adapter 또는 OmniRoute 쪽 custom header 설정이 필요하다.
- 가격표의 통화·반올림·외부 Provider별 실제 단가 갱신 주기
- 대화 보존 기간과 운영자 조회 범위
- Provider catalog의 1차 지원 목록과 실제 모델 ID
- persistent schema/migration, 인증·권한·Secret·비용 호출은 구현 전 별도 승인 대상이다.

## 10. 완료 기준

설계 완료는 이 문서의 요구사항과 미결정 경계를 신산님이 승인한 상태다. 제품 완료는 다음을 모두 충족해야 한다.

- OpenAI·Anthropic Endpoint의 실제 브라우저/API smoke
- 사용자별 키·tenant·scope·폐기 검증
- 분석 Provider → Non-Vision LLM N:N 라우팅과 fallback 검증
- OmniRoute 배포형 endpoint 연결 검증
- 비용·사용량·모니터링·감사 화면 검증
- PostgreSQL migration·snapshot·Secret 경계 검증
- 설치형 회귀 테스트와 배포형 통합·브라우저·Provider 검증
- 사용자·운영·연결·복구 매뉴얼 갱신
