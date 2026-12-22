# 글자 없는 사진·음성 변환 제안서

작성 2026-12-22, 담당 어울(Claude Code). 상태: **사진 설명은 2026-12-22 신산님이 이미지의 해외 업체(OpenAI) 전송을 허용해 '가' 방식으로 구현·배포, 공급자 등록 전(§10). 이후 신산님이 공급자를 Anthropic으로 바꿔 연결 코드를 추가했다(§11). 음성은 보류.** §1~§9는 결정 전에 쓴 제안 원문이다. 가격은 같은 날 각 회사 공식 페이지에서 읽었고 세금은 별도다. 모델의 실제 품질과 속도는 시험하지 않았다.

## 1. 권장안

| 대상 | 권장 | 이유 |
|---|---|---|
| 글자 없는 사진 | **지금 진행.** 모든 이미지에 글자 읽기와 사진 설명을 함께 실행. 모델은 OpenAI `gpt-6-luna` | 기존 연결 코드와 정산 방식을 그대로 쓸 수 있고, 추가 비용은 이미지당 약 0.001~0.002달러 |
| 음성 | **지금은 만들지 않음.** Eoul이 음성을 받는 모델로 보내는 방식을 먼저 사용. 변환이 필요해지면 OpenAI `gpt-transcribe`와 리턴제로를 비교 시험 | 정산 단위, DB, Eoul과의 계약을 모두 바꿔야 하고 실제 수요가 아직 확인되지 않음 |

진행하려면 §6의 결정이 필요하다. 가장 중요한 것은 **이미지를 해외 업체로 보내도 되는지**다.

## 2. 지금 상태

- 운영에는 글자 읽기(Upstage Document Parse)만 연결돼 있다. 사진 설명 공급자는 등록돼 있지 않다.
- 글자가 없으면 글자 읽기 단계에서 바로 실패한다(`media_bridge/gate.py`). 사진 설명 공급자를 등록해도 설명 단계까지 가지 못하므로 코드 수정이 필요하다.
- 과거 시험에 쓴 사진 설명 모델 `gpt-4o-mini`는 **2027-01-14 종료 예정**이라 다시 쓰면 안 된다. OpenAI가 안내한 대체 모델은 `gpt-6-luna`다.
- 음성은 형식 판별, 공급자 연결, 정산 단위가 모두 없다.

## 3. 글자 없는 사진

### 모델 후보

| 모델 | 100만 토큰당 입력 / 출력 | 사진 1,000장 예상 | 연결 작업 | 확인된 주의점 |
|---|---|---|---|---|
| **OpenAI `gpt-6-luna`** | 0.10 / 0.50달러 | 0.6~1.7달러 | 기존 연결 코드 사용 | 이미지 토큰 계산법이 공개 문서에 없어 이전 모델 방식으로 추정 |
| Anthropic `claude-haiku-5-5` | 0.10 / 0.50달러 | 0.7달러 | 새 연결 코드 필요 | 이미지당 10MB(base64) 제한이 있어 큰 사진은 축소 필요 |
| Google `gemini-3.5-flash-lite` | 0.30 / 2.50달러 | 1.6달러 | OpenAI 호환 주소 사용 가능, 시험 필요 | 요청 전체 20MB 제한 |
| Upstage Solar Pro 4 | 0.30 / 1.20달러(정가) | 해당 없음 | 해당 없음 | 공식 모델 문서에 이미지 입력 지원이 없음 |

- 예상 비용은 1,200만 화소(4000×3000) 사진과 설명 500토큰을 가정했다. 모델이 답하기 전에 쓰는 추론 토큰은 뺐으므로 실제로는 더 나올 수 있다.
- `gpt-6-luna`의 낮은 값은 이미지를 축소해 보낼 때(약 3,000토큰), 높은 값은 원본 그대로 보낼 때(약 14,100토큰)다.
- 글자 읽기 비용은 별도다. 현재 단가는 1,000장에 5달러이고 등록된 일정상 2027-02-16부터 10달러다. 글자가 없어도 청구되는 것으로 본다. **전체 비용은 대부분 글자 읽기에서 나온다.**
- 권장 이유는 연결 작업이 가장 적다는 점이다. 품질 순위가 아니므로, 도입 전에 같은 사진 20장 정도로 `claude-haiku-5-5`와 비교한다.

### 실행 방식

| 방식 | 장점 | 단점 |
|---|---|---|
| **가. 모든 이미지에 둘 다 실행(권장)** | 간판처럼 글자가 조금 있는 사진도 장면을 설명함. 기존 정산 단계를 그대로 사용 | 글자만 있는 화면도 해외 업체로 감. 사진 설명이 실패하면 그 요청 전체가 실패 |
| 나. 글자가 없을 때만 설명 | 문서와 화면 캡처는 Upstage에만 보냄 | 간판 글자만 읽힌 풍경 사진은 장면 설명이 빠짐. 건너뛴 단계 때문에 정산 완료 조건과 단계 순서를 다시 설계해야 함 |

### Media Bridge 작업(가 방식)

1. 글자가 없다는 결과를 실패가 아닌 "글자 없음"으로 처리하고 사진 설명으로 넘어간다. 둘 다 결과가 없을 때만 실패시킨다.
2. 큰 이미지를 축소해 보내고, 추론 때문에 답변이 잘리지 않도록 추론 설정과 출력 한도를 정한다.
3. 공급자와 단가를 등록한다. 기본값에 따라 금액 한도와 종료일은 두지 않는다.
4. 시험: 글자 없는 사진, 글자가 조금 있는 사진, 설명 실패, 여러 장 정산.

DB 구조 변경은 예상하지 않는다.

## 4. 음성

| 후보 | 10분 비용 | 방식과 제한 | 주의점 |
|---|---|---|---|
| OpenAI `gpt-transcribe` | 0.045달러 | 요청 한 번에 결과, 파일 25MB | 한국어 지원이 문서에 이름으로 적혀 있지 않음 |
| Google Gemini Transcribe 1 | 약 0.032달러 | 최대 8시간 | 한국어 품질과 연결 방식 미확인 |
| 리턴제로(RTZR) | 약 167원 | 접수 후 결과를 조회하는 방식, 2GB·4시간, 가입 시 10시간 무료 | 결과가 3일간 보관됨. 본문 비저장 원칙과 맞는지 결정 필요 |
| 네이버 CLOVA Speech | 미확인 | 미확인 | 공식 페이지에서 가격을 읽지 못함 |

`gpt-4o-transcribe`, `gpt-4o-mini-transcribe`, `whisper-1`은 2027-02-26 종료 예정이라 제외했다.

**지금 만들지 않는 이유**
- 정산이 페이지와 토큰만 다루므로 "음성 길이" 단위를 Bridge와 Eoul에 함께 추가해야 한다. DB의 단계 제한도 바꿔야 한다.
- 견적을 내려면 변환 전에 음성 길이를 확실히 알아야 한다. 형식별 길이 확인 기능이 없다.
- 긴 녹음은 응답 제한 시간(모델 80초, Gateway 115초)을 넘길 수 있다. 접수 후 조회하는 방식이 따로 필요하다.
- 요청 본문이 48MB까지라 음성 원본은 약 35MB까지만 받을 수 있다.

## 5. Eoul과의 역할 분담

| 일 | Eoul | Media Bridge |
|---|---|---|
| 모델 선택 | 이미지·음성을 받는 모델이 있으면 원본 그대로 전달 | 관여하지 않음 |
| 변환 필요 판단 | 받을 수 있는 모델이 없을 때만 Bridge 호출 | 요청받은 것만 변환 |
| 변환 모델 선택과 호출 | 관여하지 않음 | 글자 읽기, 사진 설명, (추후) 음성 변환 |
| 비용 | 견적 확인, 승인 ticket 발행, 전체 정산 | 견적, 실제 사용량, 영수증 |
| 원본과 결과 | 저장하지 않음 | 처리 후 원본 삭제, 본문 저장하지 않음 |

- **사진:** 이미지마다 [글자 읽기, 사진 설명] 견적이 반복된다. 이미 Eoul에 요청한 4단계 수정에 포함된 형태라 추가 계약 변경은 없을 것으로 본다. 4단계 시험 값 대조 때 이 형태도 함께 확인한다.
- **음성: 두 문서의 범위가 다르다.** 신산님 지시로 확정된 Eoul 설계 §23.7은 "이미지·음성을 글자로 바꾸는 변환은 Media Bridge가 담당"한다고 적고 있다. Eoul 담당 세션은 "음성은 현재 Bridge 범위가 아니며 라우팅만 한다"고 답했다. 이 제안은 역할은 §23.7대로 두고 **구현 시기만 미루는 안**이다.

## 6. 신산님이 정하실 것

1. **이미지를 해외 업체(OpenAI)로 보내도 되는지.** 운영 설정의 처리 지역은 `KR`이고 등급은 `INTERNAL`이다. 허용하면 이 표시도 실제와 맞게 정리해야 한다. 허용하지 않으면 사진 설명은 보류한다. 확인한 후보 중 국내에서 처리한다고 확인된 모델은 없다.
2. **실행 방식:** 가(둘 다 실행, 권장) 또는 나(글자가 없을 때만).
3. **음성:** 구현을 미룰지(권장), 지금 시작할지.

1번을 허용하시면 OpenAI 키 등록이 필요하다. 키는 신산님이 관리 화면에서 직접 등록하신다.

## 7. 진행 순서

1. Eoul 4단계 시험 값 대조와 배포
2. 사진 설명 구현과 시험 → 사진 20장으로 두 모델 비교 → 신산님 승인 후 배포
3. 실제 음성 요청이 생기면 짧은 한국어 녹음으로 `gpt-transcribe`와 리턴제로 비교 → 계약 변경안 작성

## 8. 확인하지 못한 것

- 글자 없는 사진에 Upstage가 실제로 어떤 응답을 보내는지. 코드는 빈 글자를 "글자 없음"으로 처리하지만 실제 사진으로는 확인하지 않았다.
- 후보 모델의 한국어 설명 품질, 응답 시간, 업체별 데이터 보관 기간.
- 여러 장일 때 정산 승인 시간 60초 안에 처리되는 장수. 기록상 글자 읽기는 장당 1.4~2.3초였고(3건), 사진 설명은 성공 기록이 없다.

## 9. 근거

- OpenAI: [가격](https://developers.openai.com/api/docs/pricing), [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna), [이미지 토큰](https://developers.openai.com/api/docs/guides/images-vision), [종료 일정](https://developers.openai.com/api/docs/deprecations), [gpt-transcribe](https://developers.openai.com/api/docs/models/gpt-transcribe), [음성 변환 안내](https://developers.openai.com/api/docs/guides/speech-to-text)
- Anthropic: [Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/overview), [이미지 제한과 토큰](https://platform.claude.com/docs/en/build-with-claude/vision)
- Google: [가격](https://aistudio.google.com/docs/pricing), [이미지 토큰](https://aistudio.google.com/docs/image-understanding), [OpenAI 호환](https://aistudio.google.com/docs/openai)
- Upstage: [가격](https://www.upstage.ai/pricing/api), [Solar Pro 4](https://console.upstage.ai/docs/models/solar-pro-4)
- 리턴제로: [가격](https://developers.rtzr.ai/docs/pricing/), [파일 변환](https://developers.rtzr.ai/docs/stt-file/)
- 코드: `media_bridge/gate.py`(글자 없음 처리), `media_bridge_gateway/accounted_v2.py`(견적과 완료 조건), `media_bridge_gateway/entrypoints.py`(공급자 연결), `media_bridge_control/models.py`(단계 제한). 기준 commit 7edd7ca.
- Eoul 설계: `docs/superpowers/specs/eoul-gateway-design.md` §23.7

## 10. 결정과 구현 (2026-12-22)

- 결정: 이미지를 OpenAI로 보내는 것을 허용. 실행 방식은 권장안 '가'(모든 이미지에 둘 다 실행), 음성은 권장안대로 미룬다.
- 글자가 없으면 사진 설명으로 넘어가고, 글자와 설명이 모두 없을 때만 실패한다. 사진 설명이 연결되지 않은 경로는 전과 같이 실패하며 이미지를 OpenAI로 보내지 않는다.
- 긴 변이 2048픽셀을 넘거나 8 MiB를 넘는 이미지는 방향을 바로잡고 줄여서 JPEG로 보낸다. 줄이면 사진의 위치 정보 등 부가 정보도 빠진다. 그보다 작은 이미지는 원본 그대로 보내므로 부가 정보가 남는다.
- OpenAI 요청에는 `store: false`를 넣고, `gpt-6-luna`에는 추론을 끄는 설정(`reasoning_effort: none`)을 넣는다. 추론은 기본으로 켜져 있고 출력 한도를 함께 쓰기 때문이다.
- OpenAI 공식 문서 기준: API 자료는 별도로 동의하지 않는 한 학습에 쓰지 않는다. 다만 악용 감시 기록은 기본으로 최대 30일 보관된다. 한국은 저장 지역으로만 제공되고(별도 신청, 이미지는 추가 승인) 처리 지역으로는 제공되지 않는다. 출처: [자료 처리](https://developers.openai.com/api/docs/guides/your-data), [자료 지역](https://developers.openai.com/api/docs/guides/data-residency), [추론](https://developers.openai.com/api/docs/guides/reasoning).
- 코드는 2026-12-22 운영에 배포했다(main 8dbbfb9). 남은 일: OpenAI 키를 넣은 `openai-vision` 공급자 등록, 단가 등록, 경로에 사진 설명 추가, 처리 지역 표시(`KR`)를 Eoul과 함께 정리, 실제 사진으로 품질·시간·정산 확인.

## 11. Anthropic으로 변경 (2026-12-22)

- 신산님이 관리 화면에서 사진 설명 공급자를 `openai-vision`에서 `anthropic-vision`으로 바꿨다. 모델은 `claude-haiku-5-5`를 쓴다. 카탈로그 기본값이던 `claude-3-5-sonnet`은 2025-10-28에 종료된 모델이라 새 기본값으로 바꿨다.
- 비용 예상: 2048×1536으로 줄인 사진은 최대 4,784토큰, 설명 500토큰을 가정하면 1,000장에 약 0.7달러다(입력 0.10, 출력 0.50달러/100만 토큰, 10만 토큰 이하 요청 기준). 글자 읽기 비용은 별도다.
- 요청: 추론을 끈다(`thinking: disabled`). 기본으로 켜져 있고 출력 한도를 함께 쓰기 때문이다. Anthropic이 안전 정책으로 답을 거절하면(`stop_reason: refusal`) 실패로 처리한다.
- 이미지 축소 기준을 8 MiB에서 7 MiB로 낮췄다. Anthropic은 base64로 바꾼 크기 10MB까지만 받는다.
- 안전장치: Gateway가 시작할 때 연결한 공급자와 변환 경로의 공급자가 같을 때만 이미지를 보낸다. 실행 중에 공급자의 회사나 주소가 바뀌면 재시작 전까지 키를 보내지 않는다. 두 공급자를 모두 켜 두면 OpenAI를 먼저 고르고, 경로가 Anthropic이면 변환을 막는다. 하나만 켜 둔다.
- 자료 처리(공식 문서): 올린 이미지를 학습에 쓰지 않는다. 기본 보관 기간은 30일이다. 처리 지역은 전 세계 또는 미국만 고를 수 있고 저장 지역은 미국뿐이며, 한국은 없다. 출처: [이미지](https://platform.claude.com/docs/en/build-with-claude/vision), [처리 지역](https://platform.claude.com/docs/en/manage-claude/data-residency), [보관 기간](https://platform.claude.com/docs/en/manage-claude/cmek-data-retention), [모델과 가격](https://platform.claude.com/docs/en/models/haiku-5-5/overview).
- 남은 일: 관리 화면의 모델을 `claude-haiku-5-5`로 변경, 배포, 단가와 경로 적용, 처리 지역 표시를 Eoul과 정리, 실제 사진 확인.
