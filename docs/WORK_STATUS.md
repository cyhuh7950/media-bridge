# Media Bridge 작업현황

## 2026-10-16 — S18 소비자 요청의 system·JSON 형식·출력 상한 전달 보정 착수

- Data 반영 후 승인2회 실제 소비자 시험: Daon_User QA-A에서 정상 Run6f9427bb는 Media Bridge/uss/solar-pro4/external_api completed·저장결과1/인용1, 원문346bytes/hash·다른사용자/다른Notebook404·실제화면복귀/새로고침을 확인했다. 자료밖 Runf27a9d9e는 JSON응답 object/필수키타입형성이지만 소비자 TEXT_GENERATION_GROUNDING_INVALID로 저장결과0·accepted다. 이전 nonJSON 실패와 구분하고 이 부족안내 실패를 성공으로 표시하지 않는다. 정확한 검증거부분기는 원응답미보관으로 미확정이다. 두요청모두512/64KiB이하·추가인증각소비1·자동retry0/추가생성0이며 실제usage/청구액은미확인이다. QA default/정책은 원래값12/deny27로회수했고 helper세션철회·DB/Secret/Control변경0이다. S18 전체판정은 [1]이며 Daon_User WORK_STATUS의 상세근거를 따른다.

- 승인 Data 반영 실행: ysna Git exact b72d722의 추적 파일만 Docker context로 보내 ARM64 image `sha256:ef6dc0b34b3a019286b9cf4a092310c0a90e71d26c62f35929dcc73fb7a18d0e`를 빌드exit0했다. revision label 및 실행3파일 LF SHA b69bc211/138674b8/b8ca62a5는 WSL검증본과 일치한다. network-none/read-only 후보 import 뒤 기존Compose의 Data만 교체exit0·healthy, 환경/mount/network 동일·Control/DB ID불변·서버trackedclean을 확인했다. 기존 untracked compose/secrets와 이전 ca367ef65d rollback태그는 보존했다. Secret/DB/Control/PR/병합변경0, 실제 질문2회는 아직실행전이며 결과는 별도 확인한다.

- 신산님 후속 직접 승인: `Media Bridge Data 반영·실제 2회 시험 승인`. 검증 제품 b72d722를 기존 ysna Data에만 반영하고 Daon_User QA-A의 동일 합성 TXT 정상/부족 각1회로 확인한다. 이전 ca367ef65d는 `media-bridge-data:rollback-ca367ef6-20261016`으로 보존하며 새 후보 태그는 `media-bridge-data:s18-b72d722-20261016`이다. Git exact context만 빌드해 기존 untracked compose.ysna.yaml/secrets를 context에 포함하지 않는다. Control/DB·Secret·권한·환경·영속·네트워크·PR/병합은 변경하지 않는다. 최종 질문 결과·설정 회수는 Daon_User WORK_STATUS에 기록하고 현재 신규 유료 호출0/실제 답변 성공 미확인이다.

- WSL 시험 자원 회수: 정확한 QA checkout의 SHA/clean을 확인한 뒤 정상 Git remove로 분리하고 이번 전용 venv·wheel·시험 디렉터리 `/tmp/media-bridge-s18-qa-rx5tt84a`만 제거했다. 해당 디렉터리 잔류0·WSL 소유 checkout clean/a7a447a9 및 원래 등록 checkout1개를 확인했다. QA DB/volume·고정/공개 포트·Data 이미지 생성0이므로 회수 대상도 없었다. 시험 원본은 원격 작업 branch의 b72d722에 보존되어 재현 가능하다. 로컬 main a7a447a9·기존 stash는 보존한다. 현재 작업 branch는 검증 소스 보존 상태이며 아직 운영 배포·PR·병합·추가 유료 시험은 하지 않았다.

- WSL 실제 검증: Git exact `b72d7222c72faf3b3c15505ef6a06c1ca2c0c896`의 격리 checkout에서 **140 passed / 0 skipped / 2.06초 / exit0**, 변경 Ruff6파일·strict mypy3파일·diff check 모두 exit0을 확인했다. 실제 Gateway loopback HTTP/보안 회귀와 합성 Provider MockTransport를 구분하며 실제 외부 모델·DB·사용자 질문 저장 성공으로 확대하지 않는다. Python wheel build exit0, SHA256 `0cc8fdc23218eb07d977bdab5f66f627499963cb264a76122f207233e292dc1d`다.
- 패키지 smoke 1차 실패와 해소: venv의 최초 pip install은 PYTHONPATH에 있던 source의 build metadata를 이미 설치된 것으로 인식해 exit0이었으나 실제 venv package/metadata는 0개이고 import가 실패했다. 제품 코드를 바꾸지 않고 source PYTHONPATH를 제거한 상태에서 같은 wheel을 전용 venv에 명시적으로 재설치했다. 설치 코드의 import와 source 대조는 모두 성공했고 3파일 LF SHA256은 b69bc211/138674b8/b8ca62a5로 Git source와 일치했다. 기존 140시험을 불필요하게 재실행하거나 첫 실패를 PASS로 바꾸지 않았다. QA checkout clean, Data 이미지 build/기존 서비스 교체·Secret/DB·실제 유료 호출0이다.

- 최종 내부 읽기 리뷰: 기존 별도 reviewer가 baseline a7a447a9 대비 제품/시험6파일 diff 및 고정 지문을 대조해 Critical0/Important0/Minor0으로 보고했다. main의 실제 140PASS와 별도 증거이며 외부 독립 인수나 실제 모델 검증이 아니다. 공식 계약 참고는 OpenAI Chat https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create , Responses 형식 https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses , Upstage https://console.upstage.ai/api/chat 이다. GitHub `cyhuh7950/media-bridge`의 이번 전용 branch로 제품3·직접시험3·이 작업현황만 비강제 동기화해 WSL 격리 검증을 이어간다. 환경파일·Secret·사용자 자료는 포함하지 않고 main/운영 서비스/DB는 변경하지 않는다.

- 로컬 후보 고정·main 독립 실행: 기존 writer STOP 뒤 어울 main이 `tests/unit/test_openai_chat.py`, `tests/unit/test_backends.py`, `tests/gateway`를 새 실행해 **140 passed / 0 skipped / 5.36초 / exit0**을 확인했다. 변경 6파일 Ruff PASS, 제품 3파일 strict mypy PASS, diff check PASS다. 제품 SHA256(openai_chat/llm_backends/downstream)은 6052F973/AD577F1A/04071CA2이며 writer 고정 지문과 동일하다. 서명 요청→실제 backend outgoing body의 지시·JSON schema·cap과 잘못된/미지원 요청의 호출 전 차단을 합성 MockTransport로 검증한 것이며 실제 Provider 성공으로 계산하지 않는다.
- writer 결과 수집: 동일 S18 직접시험 RED 16FAIL/33PASS→GREEN 49PASS/27deselected, 관련 회귀 131PASS/0SKIP 및 Ruff/mypy를 수령했다. 내부 `AnalysisBackend.analyze` 계약을 바꾸지 않고 선택적 옵션 경로를 추가했으며 OpenAI Chat은 max_completion_tokens, Upstage Chat은 max_tokens, Responses는 max_output_tokens로 전달한다. malformed format type 배열/객체도 안전 오류로 거부한다. 기존 catalog가 지원하지 않는 Upstage Responses는 새로 개방하지 않았다. writer 환경의 서식 권한/NUL 캐시 오류는 정상 경로로 해소했으며 제품 실패 횟수는 0이다. 최종 내부 읽기 리뷰와 WSL 확인 전으로 실제 배포·추가 유료 호출0이다.

- WSL 자원 사용 계획: `/tmp/media-bridge-s18-qa-*`의 이번 생성 디렉터리 하나와 그 안의 전용 Python venv·시험 임시 파일만 사용한다. 기존 checkout의 lock 의존성을 설치하고 Git exact SHA에서 집중 시험·타입/정적 검사 및 필요 Data 이미지 빌드만 수행한다. DB·volume·포트·기존 서비스는 사용하거나 변경하지 않는다. QA 이미지가 생성되면 사용 컨테이너가 없는지 확인한 뒤 이번 태그/이미지만 회수하고, 전용 디렉터리도 절대 경로 검증 후 제거한다.
- WSL 준비 실행: 이번 정확한 임시 디렉터리는 `/tmp/media-bridge-s18-qa-rx5tt84a`이며 기존 `requirements.lock` 의존성을 전용 venv에 설치해 exit0을 확인했다. 시스템 Python·DB·서비스 변경0, 아직 제품 후보의 WSL 시험·이미지 빌드는 실행 전이다. 첫 읽기용 Python probe는 PowerShell→SSH 문자열 인용 오류로 실패했고 stdin 전달로 수정해 확인했다(제품 오류 아님, 원문 로그/Secret 출력0).
- WSL 실행 대상 확정: 원격과 일치한 제품 커밋 `b72d7222c72faf3b3c15505ef6a06c1ca2c0c896`을 기존 공급 checkout에서 Git fetch하고 위 전용 임시 디렉터리 안의 격리 checkout에 둔다. 집중 140시험·변경 Ruff/mypy·Python wheel 빌드/설치 후 설치 코드 지문을 대조한다. Data 이미지/실서비스는 이번 단계에서 만들거나 교체하지 않는다. 앞의 ‘포트 사용0’은 기존 서비스·고정/공개 포트 변경0이라는 뜻으로 정정하며 기존 TCP 회귀는 loopback 임시 포트를 열고 시험 종료 때 닫는다. DB·volume·실제 Provider 호출0은 그대로다.

- 실제 실행 코드 대조: ysna Data image `sha256:ca367ef65dd017b30f95a389e50b9b185a601c5b28a0da9661eaacfd05550569`·서버 checkout 4012739d를 읽기 전용으로 확인했다. 실행 중 openai_chat/downstream/llm_backends의 SHA256은 각각 a29f3a25/e61eb144/1d429340이며 로컬 main a7a447a9의 LF 내용과 일치한다. instructions 미추출·요청 옵션 미전달·고정 system 재생성을 실제 실행 코드에서 확인했고 Secret·요청/응답 원문은 출력하지 않았다. WSL 공급 checkout은 clean/a7a447a9이며 기존 실행 서비스는 변경하지 않았다. 공식 OpenAI Responses의 text.format과 Upstage Chat의 response_format/max_tokens 매핑을 확인했으나 실제 유료 모델 성공은 아직 시험하지 않았다.

- 신산님이 Daon_User 대화에서 Media Bridge 코드 보정·WSL 검증 범위 확대를 승인했다. 기준 main/origin a7a447a934c781137c546068a47756261582031a·clean, 작업 branch `codex/fix-s18-provider-contract-20261016`이며 기존 main·stash·사용자 자료는 보존한다. 수정 목표는 기존 OpenAI 호환 요청의 instructions/JSON schema/출력 cap 전달 누락 복구와 지원 불가 조합의 호출 전 안전 거부다. 새 DB·인증·Secret·라우팅·설치형 기능·원문/응답 로깅은 추가하지 않는다.
- 실제 서비스는 읽기 전용으로 image/실행 코드/경로만 대조하고, 제품 수정은 로컬 branch→집중 RED/GREEN·영향 회귀→Git 경유 exact SHA WSL 격리 검증으로 진행한다. 운영/Oracle/ysna 서비스 재배포·병합·추가 유료 호출은 승인 범위가 아니다. 현재 실제 호출0이며 실제 배포와 로컬 코드 일치는 아직 미확인이다. 담당 main 어울·기존 단일 writer 사용, 오류/미완료0이다.

## 2026-10-04 — OmniRoute Responses 스트리밍 호환 수정 진행

- 담당: 어울. 범위: 배포형 Gateway의 `/v1/responses`에서 `stream: true` 요청에 대한 응답 형식만 수정한다. 설치형, DB, 운영 Secret, 일반 JSON 응답은 변경하지 않는다. 기준 `main`/`origin/main`은 `ecc2f2f`; 작업 브랜치/worktree는 `codex/fix-omniroute-responses-stream` / `.worktrees/fix-omniroute-responses-stream`이다.
- 근거: Test Lab은 `stream: false`로 성공하지만 OmniRoute의 Responses 화면은 빈 답변이었다. 실제 Provider downstream은 `stream: true`를 받아도 `application/json`을 반환했다. OpenAI 공식 Responses 계약은 이 경우 typed SSE를 요구한다. OmniRoute의 실제 요청 본문과 운영 응답은 아직 직접 확보하지 못했으므로 원인 연관성은 운영 재시험 전까지 가설로 둔다.
- 변경 파일: `media_bridge_gateway/downstream.py`, `tests/gateway/unit/test_provider_responses_downstream.py`, 이 작업현황. Provider 완료 답변을 `response.created`부터 `response.completed`까지 SSE 이벤트로 감싸고, 비스트리밍 JSON 경로를 유지한다. 진정한 토큰 단위 실시간 생성은 이번 범위가 아니다.
- 테스트: 기존 downstream 6 passed. 새 재현 테스트 RED는 예상대로 `application/json != text/event-stream`, 수정 후 downstream 7 passed, Gateway 전체 71 passed. 변경 파일 Ruff·mypy 및 diff check 통과. 최초 Gateway 전체 시험은 Windows 기본 Temp 접근 거부로 29 passed/42 setup errors; 두 번째는 존재하지 않는 `.pytest_cache` 하위 경로 선택으로 같은 42 setup errors; 존재하는 ignored `.mypy_cache` 하위 임시 경로로 재실행해 71 passed. 두 환경 오류는 제품 코드 실패가 아니다.
- 원격 작업 브랜치에 제품·테스트 커밋 `cb8a794a3f7f01088a95b815c52ce962b7b4dbc7`을 `github-cyhuh7950` 별칭으로 push했다. WSL QA checkout을 그 exact SHA로 전환하고 격리 PostgreSQL에서 Python 전체 `593 passed, 6 skipped`, Ruff 전체 PASS, mypy 84 source files PASS를 확인했다. 별도 Node 22 QA 복사본에서 Web Vitest 41 passed, lint PASS, typecheck PASS, build PASS. 기존 React `act(...)`/key 경고가 있었고 `npm ci`는 high 취약점 2건을 알렸지만 이번 Gateway 변경과의 연관성은 조사하지 않았다.
- WSL의 전용 QA PostgreSQL `media-bridge-omniroute-qa-cb8a794-db`와 임시 복사본·venv `/tmp/media-bridge-omniroute-qa-ddee3m`은 정확한 대상 확인 후 제거했다. WSL 원본 QA checkout은 clean이며 이 QA 단계에서 운영 서비스·DB·Secret 변경은 없었다.
- WSL에서 제품 커밋 `cb8a794`의 Data x64 이미지를 빌드하고 신규 스트리밍 코드 포함을 확인했다. 검증 전용 태그·이미지는 사용 컨테이너가 없음을 확인해 제거했다.
- 신산님의 앞선 배포 요청에 따라 `ysna-server`의 기존 `/home/ubuntu/deploy/media-bridge`를 작업 브랜치 커밋 `4012739d478c1b3d0b54f40b06fe3c127aa12fff`로 전환하고 ARM64 Data 이미지만 빌드·교체했다. 새 이미지 `sha256:ca367ef65dd017b30f95a389e50b9b185a601c5b28a0da9661eaacfd05550569`, 이전 이미지 `sha256:59487d91c6f8e0f27b8881f824188c8771ed5758b836f288f1219ce26bc51ff8`는 `media-bridge-data:rollback-59487d9-20261004`로 보존했다. Control·DB는 재생성하지 않았고 세 컨테이너 모두 healthy. 공개 Control `/health` HTTP 200, 인증 없는 Gateway `/v1/responses` HTTP 401. 서버 전용 비추적 `compose.ysna.yaml`·`secrets`는 보존했다. DB migration·Secret 변경 없음.
- 이전 timeout 작업의 clean·main 포함 worktree와 로컬 브랜치는 제거했다. 삭제 시 Git 관리 기록 권한 오류 1회가 발생해 권한을 받아 남은 기록만 정상 정리했다. 원격의 기존 branch 상태는 별도 재확인 전이다.
- 사용자 확인: 신산님이 OmniRoute의 응답 API 화면에서 `uss/solar-pro4`의 답변 `안녕하세요! 무엇을 도와드릴까요?`가 표시된 스크린샷을 제공하고 정상 동작을 확인했다. 실제 요청의 `stream` 값과 전체 응답 프레임은 확보하지 못했다. 현재 수정은 완성된 Provider 답변을 SSE로 감싸며 실제 토큰 단위 생성은 하지 않는다.
- 2026-10-04 통합 전 재확인: 작업 브랜치 변경은 Gateway downstream·회귀 테스트·이 작업현황 3개 파일이며, 로컬 Gateway 71 passed, 전체 Ruff PASS, 변경 파일 mypy PASS, diff check PASS. 첫 Windows 시험은 존재하지 않는 `--basetemp` 상위 경로로 29 passed/42 setup errors였고, 존재하는 격리 경로로 재실행해 71 passed. WSL QA checkout은 제품 커밋 `cb8a794`에서 clean이고, 앞서 같은 코드의 전체 Python 593 passed/6 skipped 및 Web 41 passed·lint·typecheck·build를 기록했다. 병합·원격 동기화·브랜치 정리는 신산님 직접 요청에 따라 진행한다.
- 통합 전 전체 회귀 재시험용 자원: WSL-server에서 `media-bridge-merge-qa-20261004-db` 임시 PostgreSQL 컨테이너를 127.0.0.1:55432로만 열어 `/home/daon/deploy/media-bridge`의 Python 전체 테스트에 사용한다. 시스템 Python에는 SQLAlchemy가 없어 `/tmp/media-bridge-merge-qa-20261004-venv` 전용 venv를 생성해 프로젝트의 검증 의존성을 설치한다. 운영 DB·volume은 사용하지 않으며 시험 직후 이 컨테이너와 venv만 제거하고 잔류 여부를 확인한다.
- 통합 전 WSL 전체 검증 결과: 제품 커밋 `cb8a794`에서 격리 QA DB 사용 Python 전체 `593 passed, 6 skipped`, Ruff 전체 PASS, strict mypy 84 source files PASS; QA checkout clean. Web 파일은 이 작업에서 변경하지 않았으며 동일 제품 커밋의 앞선 Web 41 passed·lint·typecheck·build 결과를 유지한다. 통합 후 `main`에서 Gateway 회귀를 다시 실행한다.

## 2026-10-04 — 배포형 외부 Test Lab Responses 대기 시간 수정 진행

- 담당: 어울. 범위: 배포형 Control의 외부 클라이언트 시험만 수정한다. 설치형 소스·서비스와 운영 Secret·DB는 변경하지 않는다.
- 기준: `origin/main` `88e2566`, 작업 branch/worktree `codex/fix-external-test-timeout` / `.worktrees/fix-external-test-timeout`. ysna-server 정식 checkout은 `540f335`이며 최신 main과 배포형 제품 코드 차이는 없고, 현재 Control 이미지 digest는 `sha256:cc7e78e43c282c58bc5b6734d327f4cd24e87c4c1a3e2011795b08ea6a2198b6`이다.
- 원인 근거: Gateway 프록시에서 외부 시험의 asset upload는 201, 이어진 `/v1/responses`는 약 15초 뒤 499였다. 실행 중 Control의 `HttpGatewayClient`는 모든 Gateway 요청에 15초 read timeout을 적용하고 timeout을 `gateway_unavailable`로 표시한다. 다른 Responses 요청과 Chat Completions 요청은 200으로 성공했다.
- 변경 파일: `media_bridge_control/gateway_client.py`, `tests/control/integration/test_gateway_bff_client.py`. 일반 Gateway 요청의 15초 제한은 유지하고 Responses 응답 읽기만 최대 45초로 늘린다. DB schema·migration 동작, 프록시 설정, 설치형은 변경하지 않는다.
- 검증: 신규 테스트 RED에서 Responses read timeout이 실제 15초인 것을 확인했고 GREEN에서 관련 통합 2 passed, Control unit/Gateway 관련 137 passed. Windows 변경 파일 Ruff·mypy·diff check 통과. Windows 전체 mypy는 기존 `os.O_DIRECTORY` 1건, 전체 pytest는 DB 통합 단계 무응답으로 약 12%에서 중단됐다. `python` 경로 및 기본 Temp 접근 거부는 기존 `.venv`와 ignored `--basetemp`로 해결했다.
- 원격 작업 branch에 제품 커밋 `812fb2fff876ccc4ebfd3cf5ef20e853b2d39881`을 SSH 별칭으로 push했다. WSL 배포형 QA checkout도 해당 exact commit으로 전환해 137 passed, 전체 mypy 84 files 통과, 관련 Ruff 통과를 확인했다. 격리 QA PostgreSQL 사용 Linux 전체 pytest는 `591 passed, 6 skipped, 1 failed`; 실패는 기존 `docs/test_reports/FINAL_INDEPENDENT_VALIDATION_REPORT.md`를 허용하지 않는 `test_public_repository_docs.py` 검사다. 전체 Ruff도 기존 migration 파일 E501 2건으로 실패한다. 두 파일 모두 제품 커밋에서 변경하지 않았다.
- 동일 커밋의 WSL Control 이미지 build와 Web typecheck/build, Web Vitest 41 passed, ESLint 통과. 격리 이미지에서 일반 Gateway 15초·Responses read 45초를 확인했다. 임시 QA DB project `media-bridge-timeout-qa-812fb2f`, QA 이미지 태그 2개, `/tmp/media-bridge-timeout-qa-F0UeJ9vO` venv는 검증 후 정확한 대상만 제거했고 잔류 0을 확인했다. WSL checkout은 clean이다.
- 신산님은 기존 검증 결함 2종의 최소 수정과 이후 배포를 승인했다. `tests/packaging/test_public_repository_docs.py`에는 이미 추적된 내부 시험 보고서 디렉터리를 허용했고, `migrations/versions/0014_model_capability_no_expiry.py`에서는 E501 두 줄만 줄바꿈했다(동작·DB schema 변경 없음). 문서 허용 검사 RED에서 기존 보고서 1개를 검출했고 GREEN에서 관련 3 passed, 전체 Ruff 통과를 확인했다.
- 두 QA 결함 수정 커밋 `87a9204355187cc58d88a7fedec868123310f84f`를 `github-cyhuh7950` 별칭으로 push하고 WSL-server의 clean checkout에서 exact-SHA 검증했다. Python 전체 `592 passed, 6 skipped`, Ruff 전체 PASS, mypy 84 files PASS. Web Vitest 41 PASS, lint PASS, typecheck/Vite build PASS. Control 이미지 빌드 PASS; x64 이미지 내부에서 일반 요청 15초·Responses 읽기 45초를 확인했다. Web 시험 중 기존 React `act(...)`/key 경고가 출력됐으나 테스트 실패는 없었다.
- 배포: WSL x64 이미지는 ARM64 ysna-server에서 실행할 수 없어 실제 서비스에 연결하지 않았다. 서버의 기존 `/home/ubuntu/deploy/media-bridge`에서 동일 검증 소스 커밋 `87a9204`로 ARM64 Control 이미지를 빌드하고 실행 가능한 15초/45초 설정을 확인한 뒤, `media-bridge-control` 컨테이너만 교체했다. 실행 이미지 ID `sha256:97a9b916eaaa1a0db2a9b89afd510911e294a2dd4c67e5169e0961239c21230e`; 이전 이미지 `sha256:cc7e78e43c282c58bc5b6734d327f4cd24e87c4c1a3e2011795b08ea6a2198b6`는 `media-bridge-control:rollback-540f335-20261004` 태그로 보존했다. Control·Data·DB healthy, DB `schema_current`, 공개 `/health`와 `/test-lab` HTTP 200, 인증 없는 Gateway `/v1/responses` HTTP 401 확인. 기존 비추적 `compose.ysna.yaml`과 `secrets`는 보존했다.
- 임시 QA PostgreSQL project·x64 이미지 태그·venv·전송 archive·생성된 `web/node_modules`·이번 pytest cache는 정확한 경로에서 제거하고 잔류하지 않음을 확인했다. Web `dist`는 사전 소유 여부가 불명확해 보존했다. `web/node_modules`는 시험 컨테이너가 root 소유로 생성하여 첫 정리 시 권한 거부가 났고, 같은 격리 컨테이너 권한으로 해당 폴더만 제거했다. 잘못 적재된 운영 x64 시험 이미지 태그와 archive도 제거했으며 운영 ARM64/rollback 이미지는 유지한다.
- 판정: 배포형 timeout 수정은 운영 Control에 반영·기본 smoke 완료. 실제 인증된 이미지/PDF Provider 전체 흐름은 Secret·비용 경로라 이번 자동 검증에 포함하지 않았고 신산님이 `/test-lab`에서 확인해야 한다. 설치형 소스·서비스, 운영 DB 데이터·Secret, Data 컨테이너는 변경하지 않았다. 이 작업 브랜치는 사용자 인수 전까지 유지하며 main 병합은 하지 않았다.

## 2026-09-25 — 독립 검증 보고서 9차 근거·집계 보완

- 신산님 요청으로 `docs/test_reports/FINAL_INDEPENDENT_VALIDATION_REPORT.md`를 검토·보완했다. 작업 기준은 `main`/`origin/main` `9933dd2`; 작업 branch/worktree는 `codex/revise-independent-validation-report` / `.worktrees/revise-independent-validation-report`다. 이전 `installed-reasoning-level-config` 잔여 폴더는 접근·수정·삭제하지 않았다.
- 사용자 제공 보고서 원본은 main checkout의 미추적 파일이므로 보존했다. 동일 파일을 새 worktree에 복사해 그 사본을 수정한다.
- 반영: 추론 등급 브라우저 확인과 mock transport 우선순위 검증을 분리, DEF9-01을 확인된 코드·매뉴얼 불일치로 좁히고 의도/심각도는 미확정, DEF9-02를 제한 시간 무응답 관측으로 한정, OmniRoute 및 운영 server 상태를 미검증으로 표기, 테스트 케이스와 보조 검증의 혼합 합산 제거.
- 미해결 근거: Python 집계는 보고서 기재상 597 collected이나 `542 passed + 7 skipped + 47 blocked = 596`으로 1건 차이. 기존 실행 원시 로그가 없어 임의 보정하지 않는다. 실 npm 설치, 실제 Provider 적용, PostgreSQL 통합, OmniRoute 흐름, live server는 이번 수정에서 새로 실행하지 않는다.
- 검증은 보고서의 근거 범위·수치 정합성·diff 및 문서 whitespace 검사를 수행했다. 제품 코드 변경이나 제품 실행 테스트는 하지 않았다. 신산님 요청에 따라 다음 단계로 문서 변경을 commit하고 SSH 별칭으로 작업 branch push를 진행한다. PR/병합은 인증 계정 사용 없이 가능한 저장소 절차에 한정한다.

## 2026-09-24 — 설치형 Media Bridge 추론 등급 우선순위 설정 진행

- 신산님 지시: 설치형 Settings의 `Media Bridge`와 `Non-Vision LLM` 두 카드에서 등급을 설정한다. Non‑Vision LLM에 구체 등급이 지정되면 Media Bridge 등급보다 우선하고, `미지정 (Media Bridge 등급 사용)`이면 Media Bridge 설정을 사용한다. 배포형은 범위에 포함하지 않는다.
- 작업 branch/worktree: `codex/installed-reasoning-level-config`, `.worktrees/installed-reasoning-level-config`, 시작 HEAD `e45b0c9`. 설치형 `npm_runtime.py` 저장·조회·UI·Provider 시험·실제 downstream 구성 경로와 회귀 테스트를 수정 중이며 DB migration은 없다.
- RED→GREEN: 새 미지원 조합/기존 custom 설정 호환성 검사가 구현 전 실패했다. 변경 후 설치형 테스트 `16 passed`, `npm_runtime` + `solar_responses` 회귀 `27 passed`, 변경 파일 Ruff 통과.
- 전체 검증: Windows Python full suite `585 passed, 7 skipped, 5 failed`. Windows에 `os.O_DIRECTORY`가 없어 snapshot 원자 기록 통합 테스트 3건이 실패했다. 나머지 2건은 PowerShell subprocess stderr의 cp949 decode 문제였고 UTF‑8 모드 재검증에서는 `2 passed`다. 이 5건은 수정 파일·기능과 무관하다.
- 설치형 브라우저 미리보기: 지정 branch 소스를 `http://127.0.0.1:18648`에서 실행했다. Health 200, HTML에 Media Bridge 및 Non-Vision LLM 등급 선택기 표시, `/api/settings`에서 전역 `low`와 LLM `provider_default` 반환을 확인했다. 미리보기는 현재 유지 중이며 전용 임시 설정/HOME만 사용한다.
- 설치 artifact: Linux-x64 artifact를 commit `4c49f622db3409552e305d32c599a57f3f2b5e71` 기준으로 빌드하고 공식 검증 스크립트가 통과했다(SHA-256 `e94c8c7c7d672f7317779dfaa48ff7146779fc250d8833b7cb5b48b1175240b6`). 단, 격리된 npm 서비스 실행의 HTML/API에는 새 설정 필드가 반영되지 않아 패키징된 서비스 경로는 미검증으로 남긴다. 기존 `127.0.0.1:8642` 서비스는 이전 실행본으로 복구되었고 변경하지 않았다.
- 미검증: 실제 Upstage Provider 요청·패키징 서비스에서 새 UI의 반영·Linux 전용 snapshot 통합 테스트. 운영/배포형은 건드리지 않았다.
- 다음: 사용자는 미리보기 `http://127.0.0.1:18648`에서 두 선택기를 확인할 수 있다. 현재 branch 외 branch/worktree 정리, main 병합, 배포·설치 런타임 교체는 수행하지 않는다.

## 2026-09-24 — 외부 Responses의 image/PDF 전처리 경로 수정·배포

- 장애 원인: 모델 등록 `input_modalities`를 downstream LLM의 원본 Vision 지원으로 오해해 이미지/PDF를 Solar에 passthrough하거나 PDF를 차단했다. 반면 Control Test Lab은 분석 Provider OCR 후 Non-Vision LLM을 호출했다.
- 수정: 등록된 image/PDF는 입력 허용 여부만 확인하고 기본적으로 분석·텍스트 변환 후 전달한다. 이미지 외부 `/v1/responses` 기본 profile은 Control 시험과 같은 OCR 전용 `error_screenshot`, PDF는 `document`다. 원본 PDF 전달은 `pdf_passthrough_verified`가 있고 PDF만 요청한 경우로 한정한다. DB schema 변경·migration은 없다.
- 검증: Gateway 전체 및 연관 통합/단위 회귀 `119 passed`, 수정 파일 Ruff 통과. Git main에 `540f33519c5868e2270ca46862e6ef0dbeaeb9dd`를 별칭 push로 반영했다. ysna-server checkout도 동일 SHA다. DB `schema_current`로 migration 불필요를 확인했다.
- 배포: Control `sha256:cc7e78e43c282c58bc5b6734d327f4cd24e87c4c1a3e2011795b08ea6a2198b6`, Data `sha256:59487d91c6f8e0f27b8881f824188c8771ed5758b836f288f1219ce26bc51ff8`. Control/Data/DB healthy. 공개 `/test-lab` 및 `/` HTTP 200. `compose.ysna.yaml` 미추적 override 보존.
- 미검증: 실제 Upstage Provider 비용이 발생하는 image/PDF 외부 호출은 실행하지 않았다. 사용자가 [외부 Test Lab](https://media-bridge.sinsan.kr/test-lab)에서 선택한 이미지/PDF로 확인한다.

## 2026-09-24 — 외부 클라이언트 시험 `reasoning_effort_invalid` 수정·배포 완료

- 화면에서 추론 등급 `미지정(기본값)`을 선택한 요청이 Gateway에서 `reasoning_effort_invalid`로 거부되는 경로를 재현했다. 외부 시험 요청에서는 해당 필드를 생략하며, Gateway는 snapshot `defaults.reasoning_effort`에 기록된 `provider_default`를 유효 등급으로 취급해 거부하고 있었다.
- 회귀 테스트를 먼저 추가해 수정 전 실패를 확인했다. Gateway에서 snapshot 기본값 `provider_default`를 명시적 덮어쓰기 없음으로 처리하도록 수정했다. Provider에 저장된 자체 추론 설정을 유지한다.
- 검증: TDD RED→GREEN, Gateway 전체 `71 passed`, Ruff 및 diff 검사를 통과했다. ysna-server checkout을 `c7252e03c424618f8a61ef1d7a0e4c913f8264aa`로 반영하고 Control/Data 이미지를 재빌드·교체했다. Control/Data/DB 모두 healthy, 공개 `/test-lab` 및 `/` HTTP 200이다.
- 이미지 ID: Control `sha256:72596b3d1cff96018c47af286e1bdc0510e5ec0a552f6fdfe78bf21f11dde678`, Data `sha256:3922232e64c4986c8524141c0baf5630311185e8677aeb2958ca99c3caa3354c`.
- DB migration 불필요(코드 변경만). `compose.ysna.yaml` untracked override를 보존했다. 실제 외부 Provider를 호출해 버튼 결과를 확인하지는 않았으므로, 브라우저에서 새로고침 후 시험 버튼으로 최종 확인이 필요하다.
- 공개 URL: `https://media-bridge.sinsan.kr/test-lab`.

## 2026-09-24 — codex/manual-integrated-revision main 반영·ysna-server 배포 완료

- 신산님 직접 승인에 따라 PR을 생략하고 `github-cyhuh7950` SSH 별칭으로 원격 `main`에 병합 커밋 `474110a9c774443f5144ba7234e8de3f4af3a22a`를 반영했다. 원격 `main`과 ysna-server checkout 모두 해당 SHA를 확인했다.
- 검증된 코드 HEAD `46f085a` 기준 ysna-server Linux 전체 Python suite `589 passed, 6 skipped`, Ruff, strict mypy(84 source files), compileall, Web Vitest(41 passed), ESLint, TypeScript 및 production build가 통과했다. 뒤의 `06cde11`과 merge commit은 WORK_STATUS 기록만 추가했다. Windows 임시 checkout 재실행은 `583 passed, 7 skipped, 5 failed`; 세 건은 Windows의 `os.O_DIRECTORY` 미지원, 두 건은 PowerShell subprocess 출력 인코딩 환경 차이였다.
- 배포 전 DB는 `0008_model_provider`였고 alias 충돌 사전검사는 0건이었다. 운영 DB dump를 `/home/ubuntu/deploy/backups/media-bridge/pre-474110a-0008.dump`에 mode 600으로 생성하고 PostgreSQL archive 목록 검증을 통과한 뒤 `0009`~`0014`를 순차 적용했다. DB revision은 `0014_model_no_expiry`다.
- ysna-server `/home/ubuntu/deploy/media-bridge-7281f08` checkout에서 Control/Data 이미지를 커밋 `474110a` 기준으로 빌드·재기동했다. DB, snapshots, assets volume과 별도 `compose.ysna.yaml` override는 보존했다. Control/Data/DB 모두 healthy다. Control image digest `sha256:9ac8e18130b4ba190e3d52e2937ea4f3daadf38698cc2d1be944aafb3f8889a4`, Data image digest `sha256:bb14e5899d0e233bbce65f1013ffc9c612c984083d6eef943bbae35b597c0785`.
- `https://media-bridge.sinsan.kr/`, `/providers`, `/models`, `/routing-profiles`, `/credentials`, `/policies`, `/test-lab` 모두 HTTP 200을 확인했다. 실제 외부 Provider 호출은 하지 않았다.

## 2026-09-24 — main 병합·ysna-server 배포 게이트 재확인

- 후속 전체 테스트에서 `540 passed, 6 skipped, 7 failed, 42 errors`를 확인했다. 격리 DB 부재(42), MCP 테스트의 error_screenshot와 generic Vision 기대 불일치, 0400 Secret 권한 fixture 누락, 현 Compose 네트워크 및 내부 docs 정본과 어긋난 기존 packaging assertion, A1 staging overlay에서 제거된 mock Secret 선언 누락으로 분류했다.
- 테스트 보정: MCP 회귀 입력을 Vision 허용 generic으로 맞추고 Secret fixture에 실제 운영 요구 권한 0400을 적용했다. Compose 네트워크 계약을 현재 구성과 맞추고 staging overlay가 mock 전용 Secret 선언을 소유하도록 보완했다. docs packaging 검사는 기존 정본인 `design`, `superpowers`, `WORK_PLAN.md`, `WORK_STATUS.md`를 내부 문서로 허용한다.
- 통합 테스트용 임시 자원 예정: ysna-server의 `media-bridge-merge-qa-20260924-db` Docker 컨테이너, host port 55432, ephemeral container layer only(no named volume), 테스트 전용 DB/user `media_bridge_test`; 이유는 PostgreSQL integration suite, 사용 시간은 suite 수행 동안, 정리 방법은 해당 컨테이너만 stop/remove 후 port·container 잔류 확인이다. 운영 `media-bridge-db` 및 데이터 volume은 대상에서 제외한다.
- 임시 DB 사용 전체 suite는 `577 passed, 6 skipped, 12 failed`였다. traceback으로 API에 `ConnectionService` wiring 누락(NameError)을 확인했다. 나머지는 새 Provider 키 암호화 저장 및 모델의 Provider 연결 필수화 이후 낡은 기대·fixture, 서비스 생성 시 필수 `now`/`security` 누락, migration 테스트가 최신 head를 적용하고 구버전 revision을 기대, 라우팅 미구성 Test Lab preview의 과거 response 기대다. connection wiring은 제품 코드 결함으로 수정하고 테스트는 현재 계약으로 갱신한다.
- 후속 targeted 검증은 8 passed / 4 failed. 두 건은 새로운 LLM Provider 중복 fixture, 검증 모델 생성에 Provider 연결 누락, migration 이후 남은 기대 불일치, preview/run 계약 구분 오류였다. Provider 키 암호화·snapshot 서비스 생성·connection CRUD wiring은 재검증 통과했고, fail-closed 정책에서 `false`를 허용하던 실제 schema 결함은 `Literal[True]`로 막도록 수정했다. 회귀와 전체 suite를 재실행한다.
- 세 번째 targeted 회귀는 `12 passed`다. 전체 Ruff에서 정적 오류 17건이 드러났다. 상당수는 관리 API 감사 필드 추가 때 길어진 함수 선언/호출, 테스트의 fake credential 문자열 오탐 및 기존 auth test 형식 문제이며, branch code/style 12건을 교정해 전체 suite·Ruff·mypy·compileall을 재실행한다.
- Ruff 후속 검사 전 strict mypy가 nullable catalog model ID/capabilities, capability 만료 nullability, bootstrap 만료 방어, Test Lab profile/provider key typing, Control principal narrowing, unavailable/real Vision backend 공통 타입 등 12건을 보고했다. DB migration `0014`가 expiry nullable화를 의도하므로 SQLAlchemy 모델 타입도 nullable로 정합화하고 나머지는 구체 타입·방어 조건을 반영했다. 재검증 대기.
- Python 검증 최신 결과: Ruff 통과, strict mypy 84 files 통과, compileall 통과, 전체 pytest `589 passed, 6 skipped`. 프런트엔드는 Vitest `41 passed`, ESLint 통과, TypeScript·Vite production build 통과. 외부 실제 Provider 호출은 수행하지 않았으며 사용자가 서버에서 확인할 외부 호출 결과는 미검증이다.
- Windows npm cache가 `C:\Users\cyhuh\AppData\Local\npm-cache` 쓰기 오류를 냈으나 실제 `web` 작업디렉터리의 lockfile/node_modules로 test·lint·build를 수행해 통과했다. 실패한 초기 npm 호출은 코드 오류가 아니다.
- 신산님이 기존 서버 실행본 폐기를 허용했다. 정식 서버 Git checkout은 `codex/manual-integrated-revision` exact commit `b0d7107f9d411a48ba6f5904fd2f40528592f211`로 전환했다. 실행 중 Control/Data 컨테이너는 아직 기존 이미지로 유지되어 앱 실행본은 교체되지 않았다.
- 서버 Control 컨테이너에서 Secret 원문을 출력하지 않고 DB revision을 조회했다. 현재 `0014_model_no_expiry`이며 브랜치 migration target과 같아 migration은 no-op이다. 따라서 DB 변경 및 backup은 수행하지 않았다.
- 브랜치 Gateway 회귀를 프로젝트 `pyproject.toml` 버전 범위로 일회성·읽기전용 source container에서 실행: `54 passed, 16 failed`. 첫 버전 범위 밖 실행도 동일 16개 실패였으며 병합 gate는 미통과다. 주요 관찰: Gateway auth 응답 401, capability stale/zero-call, 미디어 변환 결과, downstream Protocol 테스트 실패. 실패 원인은 아직 분류 중이고 main baseline 비교는 하지 않았다.
- PR 조회 결과 해당 head의 PR은 없다. main 병합·앱 이미지 교체·배포 테스트는 보류한다. 신산님은 테스트 실패 수정 후 계속 진행하는 범위와 기존 서버 실행본 교체를 승인했다.
- 원인 분류: `tests/gateway/helpers.py`의 credential 만료 `2026-09-23` 및 정상 모델 capability 만료 `2026-08-24`가 현재 날짜 `2026-09-24`보다 과거다. `SnapshotCredentialVerifier`와 기본 capability resolution은 wall clock을 사용하여 HTTP 401 및 `stale`을 유발한다. `ResponsesDownstream` runtime Protocol은 `close()`를 요구하지만 두 test fake가 구현하지 않는다. `PreRequestGate.extract_context`에는 Vision 호출이 없으나 gateway 계약 테스트는 generic image/PDF 변환의 Vision 결과와 Vision 실패 시 fail-closed를 요구한다. `error_screenshot` 및 `document` 프로필은 각각 OCR 전용 경로 기대가 기존 통합 테스트에 명시돼 있다.
- 테스트 우선 구현을 위해 `tests/integration/test_router_gate.py`에 generic 비전 Non-Vision 이미지에서 OCR+Vision 결합과 zero-call Vision 실패 사례를 추가했다(원격 재실행 대기). 임시 QA Python venv `/tmp/media-bridge-merge-qa-20260924`를 ysna-server에 만들었고 프로젝트 `pyproject.toml` 제한 범위 의존성 설치를 완료했다. 테스트 뒤 해당 경로만 제거한다. 실제 Provider 호출은 포함하지 않는다.
- 새 generic Vision 테스트를 원격 venv에서 실행해 예상대로 `vision.calls == 0`에서 RED를 확인했다. 같은 실행에서 만료시각이 고정된 gateway auth fixture 때문에 다른 4개 사례가 401로 실패했다.
- 두 번째 test checkpoint `855834d`에서 gateway 정상 fixture의 capability/credential expiry를 null로 두고 만료 검증 사례만 명시적 과거 expiry로 유지했다. `ResponsesDownstream.close()` 누락 test fake를 보완하고 fail-closed Vision 검증은 generic profile로 분리했다.
- 두 번째 원격 회귀 후 `79 passed, 8 failed`. fixture expiry 수정으로 401 및 stale 실패가 해소됐다. 남은 원인은 generic Vision 호출 누락(비전 성공/실패 경로), `/v1/chat/completions`가 route security에서 404 처리되는 누락, 이미지/PDF 응답의 기대 Vision description 미포함이다.
- 구현: generic 변환에서 페이지별 Vision 분석을 실행해 OCR+Vision 문맥을 downstream에 전달하고 Vision FAILURE 시 fail-closed한다. `error_screenshot`·`document` profile은 기존대로 OCR만 수행한다. Chat Completions route에 `responses:invoke` scope gate를 연결했다. 원격 targeted/full 회귀 재실행 대기.
- 수정본 `0360b4a`에서 동일 87개 Gateway/Router 테스트 중 `86 passed, 1 failed`. 유일한 잔여는 PDF 요청이 자동으로 `document` profile(OCR-only)을 사용함에도 테스트가 Vision description을 기대한 계약 불일치다. assertion을 profile 의도에 맞게 정정하고 재검증한다. generic image Vision, fail-closed, chat route 테스트는 통과했다.
- assertion 수정 후 첫 재실행은 잘못된 들여쓰기 때문에 collection error로 종료됐다. 구문을 바로잡고 동일 회귀를 다시 수행한다.

## 2026-09-24 — Test Lab auto의 분석 모델 선택 결함 수정

- 실패 재확인: `auto`가 snapshot의 첫 registry 모델을 선택하는 기존 구현은 활성 snapshot에서 LLM 생성 모델이 아니라 분석 전용 Provider `document-parse`를 선택했다. 따라서 auto 경로가 최종 Non-Vision LLM 대상으로 이어지지 않는 확정 결함이다.
- 수정: auto 대상은 같은 활성 snapshot 내 공개 모델 중 활성 `kind=llm` Provider에 직접 연결되거나 해당 routing profile의 `llm_provider_ids`에 속한 첫 모델로 한정한다. 후보가 없으면 분석 모델을 임의 선택하지 않고 `model_unavailable`로 실패한다. 명시 모델, 공개 `/v1/models` 목록, snapshot 데이터는 변경하지 않는다.
- RED→GREEN: `auto`가 첫 분석 모델 대신 `solar-pro4`를 선택하고 해당 ID가 capability registry에서 `non_vision`으로 확인되는 통합 테스트를 추가했다. 수정 전 실패(기대 `solar-pro4`, 실제 `document-parse`), 수정 후 Gateway snapshot-generation + Responses HTTP 관련 12 passed. 변경 Python Ruff 및 `git diff --check` 통과.
- 전체 Gateway + Responses HTTP 회귀는 61 passed / 16 failed. 실패는 `test_http_network`, `test_mcp_gateway_shared_core`, `test_p2b_gateway_lifecycle`, `test_responses_transaction`, Gateway zero-call/redaction, downstream contract 및 entrypoint 테스트에 분포한다. 이번 자동 선택 코드와 직접 관련 없는 것으로 보이나 baseline 대조는 하지 않아 원인 귀속은 미확정이다. Starlette `BlockingPortal` deprecation 경고도 남는다.
- 화면의 `capability_unknown`은 안전한 synthetic test로 직접 재현되지 않았다. 현재 WSL 활성 snapshot에는 `document-parse`와 `solar-pro4`가 capability registry에 함께 있고 auto의 잘못된 후보 선택을 고쳤다. 따라서 이를 해당 화면 오류의 직접 원인으로 단정하지 않는다. Data service 배포 뒤에도 오류가 지속되면 public Gateway domain의 실제 upstream/snapshot과 WSL Data Plane 간 차이를 추가 추적한다. 실제 Provider 호출은 수행하지 않는다.
- `adf25d1081abf5345fd90f3dd3ff41b7e93b58cc`를 origin SSH alias로 push하고 WSL-server의 정식 checkout에서 Data Plane만 재빌드·재기동했다. exact checkout SHA를 확인했고 Data 컨테이너가 healthy이며 내장 Data health check도 통과했다. snapshot/DB/Control 컨테이너는 변경하지 않았다.
- 재기동된 Data 컨테이너에서 현재 활성 snapshot으로 auto 선택 helper를 실행해 `solar-pro4`를 반환하는 것을 확인했다. Chrome에서 `http://172.27.253.53:18642/test-lab` 배포 화면도 열었고 두 흐름 모두 단일 `미지정(auto)` 선택과 등록 공개 모델을 표시한다.
- 제한: 안전상 외부 LLM Provider 실제 호출은 하지 않았다. 따라서 사용자 화면의 `capability_unknown`이 실제 endpoint에서도 해소됐는지는 아직 확인되지 않았다. 재시도에서도 지속되면 공개 Gateway domain이 가리키는 Data Plane/snapshot이 WSL 정식 checkout과 동일한지 다음으로 확인한다.

## 2026-09-24 — Test Lab 중복 auto 선택 제거 및 capability_unknown 확인

- 전체 파이프라인 및 외부 클라이언트 시험 공개 모델 선택에서 동작이 같은 `auto(자동 선택)` 옵션을 제거했다. 두 화면 모두 단일 `미지정(auto)` 선택만 보여주며, 명시 공개 모델 선택은 유지한다. 서버의 미지정→`auto` 변환과 실제 자동 라우팅 동작은 변경하지 않았다.
- RED→GREEN: 중복 옵션 부재 회귀 검증은 수정 전 두 선택 목록에서 중복 `auto(자동 선택)`을 발견해 실패했고 수정 후 TestLabPage 7 passed. TypeScript `--noEmit`, Vite production build 및 `git diff --check` 통과.
- `capability_unknown`의 유력 원인은 배포 Data Plane의 활성 capability snapshot이 Control의 공개 모델 목록보다 오래된 점이다. Control에 등록된 `us/solar-pro4`가 활성 snapshot에는 없으며 snapshot의 `solar-pro4` 항목 ID/alias와도 일치하지 않는다. 명시 모델 ID가 이 snapshot에 전달되면 capability 조회에서 거부될 수 있다.
- 활성 snapshot을 검증·발행하면 운영 라우팅 설정에 지속 변경이 발생하므로 이 작업에서는 실행하지 않았다. 외부 Provider 호출도 하지 않았다. 따라서 중복 UI 옵션 수정으로 `capability_unknown`이 해결됐다고 간주하지 않으며, snapshot 발행 및 동일 요청 재시험은 별도 조치로 남긴다.
- `5440f22bbf7c9dfe2c80e85d86393e235da442bd`를 설정된 `origin` SSH alias로 push하고 WSL-server 정식 배포 checkout에 반영했다. `media-bridge-control`만 재빌드·교체했으며 컨테이너 healthy, `/` 및 `/health` HTTP 200을 확인했다.
- Chrome에서 `http://172.27.253.53:18642/test-lab`을 열어 배포 화면의 두 공개 모델 선택 목록에 `미지정(auto)`가 한 번씩만 표시되고, 기존 공개 모델 선택도 유지되는 것을 확인했다. 실제 Provider 요청 결과와 snapshot 재발행은 미검증이다.

## 2026-09-24 — Test Lab 공개 모델 기본 선택 라벨 명확화

- 전체 파이프라인 및 외부 클라이언트 시험의 공개 모델 첫 선택 항목을 `미지정(기본 모델)`에서 `미지정(auto)`로 변경했다. 제출 값은 기존처럼 미지정 상태(`target_model` 생략)를 유지하며 서버가 `auto`로 변환한다. 별도 `auto(자동 선택)` 및 명시적 모델 항목은 유지했다.
- RED→GREEN: 두 선택 목록 라벨 회귀 테스트는 기존 화면에서 실패했고, 변경 후 TestLabPage 7 passed. TypeScript typecheck 및 Vite production build 통과.
- commit `4f82d6f043f9aa186083596311f9e3a7ecb68eb5`를 origin task branch와 WSL 배포 checkout에 반영하고 Control만 재빌드·교체했다. Control healthy, `/` 및 `/health` HTTP 200을 확인했다.
- 로그인된 Chrome의 `http://172.27.253.53:18642/test-lab`에서 두 공개 모델 선택 목록 모두 `미지정(auto)`로 표시되는 것을 확인했다. 기존 요청값 의미와 별도 `auto(자동 선택)` 항목은 유지했다. Provider 호출은 수행하지 않았다.

## 2026-09-24 — 외부 클라이언트 시험 invalid_request 기본 모델 수정

- Test Lab의 외부 클라이언트 흐름에서 모델 선택을 비워 둔 경우 `model` 필드 자체를 생략하던 동작을 확인했다. 미지정 입력은 Media Bridge가 OpenAI 호환 `auto`로 받도록 전달해, 요청 대상 Gateway가 현재 활성 snapshot을 기준으로 선택하게 수정했다. Control DB의 모델 목록으로 대체하지 않는다.
- RED→GREEN 회귀 검증: 기존 미지정 전달 동작에서 신규 기대값 테스트 1건 실패, 수정 뒤 handoff 3 passed. Control unit 전체 65 passed, 변경 파일 Ruff 및 `git diff --check` 통과.
- 제한: 캡처된 실제 Gateway `invalid_request` 상세와 Provider 응답은 없어 이 변경은 유력 원인 수정이며, 정확한 실제 요청에서의 해소는 아직 검증하지 않았다. 실제 Provider 호출은 하지 않았다.
- checkpoint `3070f6d5cc47795d86f21c70b43deb917d56b392`를 origin task branch와 WSL 배포 checkout에 반영했다. Control 이미지만 재빌드·교체했으며 Control healthy, `/`와 `/health` HTTP 200, Data 및 DB healthy를 확인했다. 실제 Provider 호출은 수행하지 않았다.
- Chrome의 `http://172.27.253.53:18642/test-lab`에서 배포 화면을 열었다. 외부 클라이언트 흐름 시험에서 공개 모델은 계속 `미지정(기본 모델)`로 보여도 내부 요청은 `auto`를 전달한다. 다음 단계는 신산님이 동일 입력으로 외부 흐름 시험을 재시도하는 것이다. Provider 호출 smoke 및 DB credential 회전은 별도 승인 전 수행하지 않는다.

## 2026-09-23 — 외부 클라이언트 흐름 시험 일반화 및 기본 모델 전달 수정

- 테스트 랩의 `OmniRoute → Media Bridge` 전용 제목·안내·결과명을 `외부 클라이언트 → Media Bridge`로 일반화하고 OmniRoute는 예시 중 하나로 표기했다. 외부 endpoint·접근 키·공개 모델·추론 등급 입력은 유지한다.
- `capability_unknown`의 원인이 될 수 있는 결함을 코드에서 확인했다. 기존 Test Lab은 미지정 또는 `auto`를 Control DB에서 정렬상 첫 모델로 치환했지만, 호출 대상 Media Bridge는 자신이 발행한 snapshot으로 모델을 해석한다. Control DB와 해당 Gateway snapshot이 다르면 다른 모델 ID가 전달된다. 다만 캡처된 실제 `capability_unknown` 요청/서버 로그는 없어 그 화면 오류와의 직접 인과는 미확정이다.
- 수정: 외부 흐름 시험은 모델 미지정을 요청에서 생략하고 `auto` 및 명시적 `provider/model`은 그대로 전달한다. 모델 선택·자동 라우팅의 주체를 요청 대상 Gateway로 일원화했다. UI도 특정 route 제품명이 아닌 외부 클라이언트 일반 흐름으로 표시한다.
- RED→GREEN: 미지정·`auto`·명시 모델 전달 회귀시험은 기존 DB 선조회 동작에서 미지정 및 `auto` 두 건이 실패했고, 수정 후 세 케이스 모두 통과했다. Test Lab UI 6 passed, Control handoff 및 Gateway HTTP 회귀시험 10 passed, Web typecheck/build, 변경 Python Ruff 및 `git diff --check` 통과.
- 미검증: 배포된 브라우저가 여전히 OmniRoute 전용 화면을 보이는지 여부는 현 환경에 반영되지 않은 번들일 수 있다. 실제 `capability_unknown` 요청의 서버측 재현, 원격 Gateway snapshot 정합성 및 실제 endpoint smoke는 미수행이다. 설치형·배포형 runtime은 변경하지 않았다.

## 2026-09-24 — 외부 클라이언트 흐름 수정 배포 시도

- 신산님 배포 지시에 따라 현재 사용자 브라우저의 `http://172.27.253.53:18642/test-lab` 화면을 직접 확인했다. 서비스는 접근 가능하지만 화면은 아직 `OmniRoute → Media Bridge` 구버전이다.
- 정식 배포 절차의 SSH 별칭 `WSL-server` 접속은 `wsl-server` 이름 해석 실패, Git 원격 별칭 `github-cyhuh7950` 접속도 이름 해석 실패로 push 전 단계에서 중단됐다. SSH 설정·인증정보·대체 접속 주소는 변경하지 않았다.
- 검증 재실행: Windows 기본 임시 경로 접근 거부로 첫 pytest가 `3 passed, 7 errors`였으나, worktree 내부의 신규 격리 basetemp로 재실행해 Control handoff 및 Gateway HTTP 회귀시험 `10 passed`.
- 상태: 로컬 수정은 준비됐으나 안전한 remote checkpoint, WSL exact-commit 배포와 실제 화면 확인은 미완료. SSH 별칭 이름 해석이 복구되면 현재 branch의 검증 commit을 push하고 WSL 정식 checkout에서 배포를 재개한다.

## 2026-09-24 — 외부 클라이언트 흐름 수정 WSL 배포 완료

- 신산님 배포 지시에 따라 검증 commit `5dbeb6be8cbca62e953a1626470a3215c72d2cf4`를 설정된 Git SSH 별칭으로 push하고 WSL-server의 깨끗한 정식 checkout에 fetch·checkout했다.
- 운영 DB와 Data Plane을 건드리지 않고 `media-bridge-control`만 Compose로 재빌드·교체했다. 이미지 빌드에서 TypeScript와 Vite production build가 통과했고 Control 컨테이너 상태는 `running / healthy`다.
- 사용자 브라우저로 `http://172.27.253.53:18642/test-lab`을 새로 열어 실제 배포 UI를 확인했다. 제목이 `외부 클라이언트 → Media Bridge 전체 흐름 시험`으로 표시되고 OmniRoute는 외부 클라이언트 예시 문구에만 남아 있다.
- 로컬 handoff·Gateway 회귀시험 10 passed. 미검증: 실제 외부 Provider 호출에서 기존 `capability_unknown` 재현 여부 및 auto 모델 라우팅 동작은 실제 요청으로 확인하지 않았다.

## 2026-09-23 — 모델 Capability 설정 추가

- 모델 생성·수정 화면에 `text`, `image`, `pdf` Capability 선택을 추가하고 선택값을 `input_modalities`로 저장한다. 모델 Capability 계약이 지원하지 않는 `ocr`는 모델 입력 Capability 목록에 노출하지 않는다.
- `Capability 근거`는 선택 입력으로 변경했다. 백엔드 모델 capability evidence 컬럼을 nullable로 변경하는 `0012_optional_model_capability_evidence` migration을 추가했다.
- 검증: Web Operations 14 passed, Web typecheck/build passed, Control unit 62 passed, migration rollback 14 passed, public model contract 11 passed, diff 검사 통과.

## 2026-09-23 — Provider 약어 저장 오류 수정

- Provider 수정 화면에서 기존 약어 `US`가 서버 계약의 소문자 형식과 맞지 않아 저장 요청이 422로 거부되던 문제를 확인했다.
- 편집 화면 초기화·입력·저장 요청 모두 Provider 약어를 소문자로 정규화했다. Provider 선택 목록과 API 키 저장 경로는 변경하지 않았다.
- 검증: Operations 14 passed, Web typecheck/build passed, `git diff --check` passed. 배포형 Control 재빌드·재기동 후 브라우저 Provider 저장 smoke를 수행한다.

## 2026-09-23 — OmniRoute 흐름 시험의 모델·추론 등급 분리 설정

- Test Lab의 `OmniRoute → Media Bridge 전체 흐름 시험`에 독립적인 공개 모델과 추론 등급 선택을 추가했다.
- 위의 전체 파이프라인 시험 선택값과 분리하며, OmniRoute 실행 시 아래 설정값을 `/test-lab/run` 요청에 전달한다.
- 검증: Test Lab 5 passed, Web typecheck/build passed. 배포형 Control 이미지 재빌드·재기동은 커밋 push 후 수행한다.

## 2026-09-23 — 모델과 내부 라우팅 책임 분리

- 모델 생성 화면에서 `내부 실행 라우팅`을 필수 입력·조회 항목으로 제거했다. 모델은 공개 `provider/model`, 기준 Non‑Vision LLM Provider, 모델별 추론 등급·capability만 관리한다.
- 모델에 라우팅 연결이 없는 경우 Data Plane은 snapshot의 첫 번째 활성 routing profile을 Media Bridge 기본 라우팅으로 사용한다. 활성 기본 라우팅이 없으면 기존 모델 Provider fallback을 유지한다.
- RED→GREEN 검증: 공개 모델 무라우팅 계약 및 기본 라우팅 선택 테스트 추가 후 Python 관련 unit 66 passed, Web Operations 13 passed, Web typecheck/build passed, 변경 Python Ruff passed.
- 미검증: 실제 브라우저에서 모델 생성·snapshot 발행 후 외부 Provider 호출과 WSL 재배포. 이번 변경은 로컬 작업 브랜치에만 반영했으며 설치형은 수정하지 않았다.

## 2026-09-23 — OmniRoute 호환 공개 모델·추론 등급 구현 진행

- `codex/manual-integrated-revision`에서 구현 중이다. 설치형은 수정·배포하지 않는다.
- Provider 등록은 외부 모델을 자동 공개하지 않고, Provider 약어(alias)만 자동 생성하며 수정할 수 있게 했다. 모델 관리에서 `provider/model` 공개 모델을 생성하고 내부 routing profile과 연결한다.
- `/v1/models`에는 등록된 공개 모델만 노출한다. Provider 등록만으로 모델이 생기지 않으며, OmniRoute/OpenRouter 등 route형 카탈로그는 upstream Provider 선택 목록에서 제외했다. 사용자 정의 Provider 입력은 유지한다.
- 외부 모델 선택은 미지정(기본 모델), `auto`(Media Bridge 내부 선택), 명시적 `provider/model`로 구분했다. 요청 추론 등급 → 공개 모델 설정 → Provider 설정 → Media Bridge 정책 기본값 순으로 적용하며 공개 표준값은 `low|medium|high`이다.
- Test Lab의 전체 파이프라인과 외부 클라이언트 흐름 시험 모두 공개 모델·추론 등급을 선택한다. Provider 화면의 Secret 환경변수 입력·표시 경로는 제거하고 Provider API key는 DB 보관 경로만 사용한다.
- 검증: 변경 Python Ruff 통과, control unit/packaging 74 passed, Web build 및 Operations/Test Lab 16 passed. Gateway unit은 33 passed, 3 failed이며 실패 중 downstream capability fixture는 수정 후 해당 테스트가 통과했고, 나머지는 기존 FakeDownstream 계약 assertion 및 만료일 fixture 문제로 미수정·미해결이다.
- checkpoint `5c5adad` 및 Data Plane 기동 보완 `9fe2f9c`를 `github-cyhuh7950` SSH alias 원격 branch에 push했다. WSL-server의 기존 배포형 디렉터리는 `.env`만 보존하고 `9fe2f9c` checkout으로 교체했다.
- WSL-server 기존 DB `0010_previous_csrf_digest`에 승인된 `0011_public_model_routing` migration을 적용했고, 기존 Secret은 서버의 보존된 `media-bridge-runtime/deploy/secrets`에서 새 배포 디렉터리로 복구·검증했다. Secret 원문은 출력하지 않았다.
- 배포형 Control/Data/DB를 새 이미지로 재기동했다. Control `172.27.253.53:18642` 및 Data Plane health가 healthy이고 Control `/`, `/login`, `/health`는 HTTP 200이다. Data Plane `/v1/models`는 인증 없이 HTTP 401로 차단된다. 설치형은 건드리지 않았다.
- Data Plane 최초 기동에서 `openai-vision` 하드코딩으로 실패한 문제를 확인해, 등록된 분석 Provider를 사용하고 Vision Provider가 없으면 optional backend로 기동하도록 `9fe2f9c`에서 수정했다. 현재 DB에는 분석 Provider `upstage-document-parse`, LLM Provider `upstage-solar`가 있고 공개 모델은 아직 0개이므로 `/v1/models` 공개 목록과 실제 LLM 호출은 Provider/라우팅/모델 등록 후 확인해야 한다.
- 남은 미검증: 브라우저 admin 로그인·Provider/라우팅/모델 등록 smoke 및 외부 Upstage 호출. 로컬 Gateway entrypoint 테스트 1건은 fixture 만료일이 현재 날짜와 겹친 기존 시간 의존 실패이며, 이번 변경 경로와 무관하다.

## 2026-09-22 — WSL 배포형 clean redeploy 및 초기 Control 기동 복구

- 신산님 지시를 최신 기준으로 적용한다: WSL 배포형 Media Bridge의 이전 리소스는 정리하고 기존 `/home/daon/deploy/media-bridge/.env`만 보존한다. 기존 WSL DB/볼륨은 재사용하지 않고 새 DB로 시작한다. 개인 설치형 런타임과 다른 프로젝트 리소스는 범위 밖이다.
- 최초 배포에서 DB 볼륨이 없을 때 시스템 Secret 6개를 생성하고 재배포 시 유효한 기존 파일을 보존하며, 일부 누락 또는 기존 DB만 존재하면 중단하는 `deploy/scripts/secret_bootstrap.py`를 추가했다. Provider credential 정본은 계속 DB다.
- 이전 배포형 전용 DB/asset/snapshot volumes 6개와 이미지 2개를 제거했고 기존 `/home/daon/deploy/media-bridge`에는 `.env`만 남겼다. 신규 DB/Control health 확인 후 임시 보관했던 이전 DB backup도 제거했다. 개인 설치형 런타임과 타 프로젝트 리소스는 보존했다.
- ysna-server에서 현재 운영 Control이 참조하는 pepper(메타데이터만 확인)를 사용자가 제안해 새 WSL Secret으로 원문 노출 없이 전송했다. 새 DB의 bootstrap 재검증은 `deployment_secrets_preserved`; 전체 Secret 파일 권한·소유자 기준을 통과했다.
- 최소 수정 commit `0da6282158d129c02f40dcd50ccee3090c3c6a0e`를 기존 원격 branch에 push하고 WSL checkout도 fast-forward했다. 수정 image `media-bridge-control:0.1.0`, image ID `sha256:321a95691cc2bce84afbb740fcf4a4823405379dbc383c7480812d9dbff56564`; Control과 신규 DB 모두 healthy, DB revision은 `0009_provider_reasoning_effort`다.
- 이 수정의 unit 결과: 회귀 테스트는 수정 전 `control_plane_migration_required`로 RED, `0009_provider_reasoning_effort`를 허용한 뒤 GREEN. `tests/control/unit` 및 migration rollback 검사 합계 70 passed, 변경 파일 Ruff와 `git diff --check` 통과.
- 신산님 지시에 따라 Control의 published port를 환경변수화하고, WSL `.env`에는 `172.27.253.53:18642`만 설정했다(파일 mode 0600, 나머지 기존 항목은 유지). 지정 branch commit `49f5051` 및 계약 테스트를 push하고 WSL checkout을 동기화한 뒤 Control만 재생성했다. Compose mapping은 `172.27.253.53:18642 -> 8081`; Windows에서 `/` HTTP 200, Control healthy, DB healthy 및 revision `0009_provider_reasoning_effort`를 확인했다. 개인 설치형은 계속 `127.0.0.1:8642` 및 `172.17.0.1:8642`에서 실행 중이다.
- 직접 HTTPS 시험은 TLS `wrong version number`로 실패했다. Control 컨테이너는 TLS가 아닌 HTTP `8081`을 제공하고 Admin API는 HTTPS scheme/Host/Origin을 강제한다. health API는 HTTP 200이지만 로그인·onboarding은 usable하다고 입증되지 않았다. bootstrap POST는 안전검토에서 상태변경 위험으로 거부되어 수행하지 않았다. HTTP를 허용하도록 보안을 낮추지 않았다.
- Data service 및 Provider/Snapshot 기반 Gateway 검증은 미수행이다. 다음에는 18642 앞에 승인된 TLS termination과 인증서 경로를 구성해야 사용자 로그인/onboarding을 검증할 수 있다.

판정: PARTIAL — Control/DB health와 18642 HTTP route 확인; HTTPS 로그인/onboarding 및 Data/Gateway 검증은 TLS ingress 필요로 미완료
정본: `docs/design/DESIGN.md`, `docs/WORK_PLAN.md`, `docs/WORK_STATUS.md`, `docs/superpowers/specs/2026-09-22-llm-reasoning-levels-design.md`
작업계획: 배포형은 실행 가능한 지원 Non‑Vision LLM의 Provider/API/model별 설정과 downstream 반영, 설치형은 Upstage Solar 설정. 분석 Provider 및 N:N 연결 보존. 계획 구현은 `codex/manual-integrated-revision`에서만 진행하며 다른 branch/worktree는 생성하지 않음. 신산님은 nullable Provider DB column 및 migration을 승인했고 신규 WSL DB에 `0009_provider_reasoning_effort`를 적용했다. ysna-server DB에는 migration을 적용하지 않았다.
Git: `codex/manual-integrated-revision` / 원격 추적 `origin/codex/manual-integrated-revision` / 추가 branch 생성 금지
최근 완료 증거: `media_bridge_gateway/entrypoints.py`에서 기동 시 DB의 `upstage-solar`를 직접 읽어 Solar backend를 만들고, `GatewayTransactionFactory`에 같은 고정 downstream을 전달하는 것을 확인함. `media_bridge_control/configuration.py`의 snapshot에는 Provider 목록이 있지만 이 entrypoint는 snapshot Provider 목록으로 LLM downstream을 선택하지 않음.
현재 변경: 공통 resolver, Provider nullable `reasoning_effort`/`0009` migration, Control API·snapshot 및 Provider LLM 등록/수정 UI, Gateway의 DB Provider/model별 LLM dispatch, 설치형 Upstage Solar 선택 및 downstream 전달을 같은 feature로 구현 중. API key credential은 snapshot/file이 아니라 기존 암호화 DB를 Provider UUID로 조회한다. 분석 Provider와 N:N 라우팅은 변경하지 않는다.
실행·검증 결과: Task 1 resolver 43 tests와 Ruff 통과. Task 2 unit 4 tests, API/snapshot/schema checks 및 offline Alembic SQL 통과; PostgreSQL 통합 fixture 미검증. Task 3 Operations UI 12 tests, 변경 파일 ESLint, typecheck/build 통과; 전체 lint는 수정하지 않은 TestLab 파일에서 기존 오류 15개. Task 4 mock/unit/snapshot 72 passed. Task 5 adapters 15 passed; Task 6 personal/package suites 58 passed; 합산 관련 회귀 suite 88 passed. 설치형 작업 대상 Ruff, mypy, compileall 통과.
오류와 조치: Windows 기본 pytest 임시 경로 ACL 오류는 worktree 내 `.pytest-tmp-task4` 경로로 우회. `127.0.0.1:55432` PostgreSQL fixture는 `connect_timeout=1` 기준 connection timeout; Docker CLI와 WSL 접근은 불가하고 운영 DB는 테스트에 사용하지 않음. Task 4 전체 지정 Gateway suite는 `test_responses_transaction.py`의 기존 Vision fixture 기대값 2건(`red terminal`을 기대하나 실제 sanitization 입력은 OCR `ERROR 104`만 포함)에서 실패했으며 관련 test/gate/service/sanitizer는 이 branch에서 수정하지 않음. Gateway DB credential 통합 테스트는 PostgreSQL 연결 시간초과로 시작 불가.
미검증·승인 경계: Task 2 PostgreSQL API/migration/snapshot 통합 및 Task 4 DB credential fixture는 PostgreSQL fixture가 없어 미검증. Task 4 Gateway transaction suite의 기존 Vision 입력 기대값 2건은 현 구현 응답과 불일치. Task 3 전체 lint gate는 수정되지 않은 TestLab 파일의 baseline 오류. Full pytest/npm suite, DOCX visual render, 외부 Provider 호출, ysna의 실제 commit/image/health, 운영 DB migration 적용 및 배포는 미수행. 운영 DB 적용·배포 권한을 새로 넓히지 않는다.
오류 횟수·조치: PostgreSQL fixture unavailable 1회; 전체 lint baseline 1회; Gateway transaction Vision assertion 불일치 2건; DOCX render가 번들 LibreOffice 미탑재로 중단. 설치형 설정/API/downstream 회귀는 테스트 우선 RED→GREEN, 관련 personal/package suite 58 passed.
정확한 다음 조치: DOCX 렌더 runtime 경로를 확보해 visual QA를 완료하고, DB 통합·기존 Gateway assertion 판정 경계를 해결한 뒤 전체 Task 7 검증을 수행한다. ysna DB에 migration을 적용하거나 배포하지 않는다.

## 2026-09-22 — 배포형 reasoning migration gate 보완

- 배포 기동 migration 스크립트의 지원/목표 revision이 `0008_model_provider`로 고정되어 있어 `0009_provider_reasoning_effort`가 있는 이미지도 새 schema에서 시작하지 못하는 원인을 확인했다.
- `deploy/scripts/migrate.py`의 지원 revision, 구 schema에서의 forward 허용 목록, apply 목표 및 사후 검증을 `0009_provider_reasoning_effort`로 정렬했다. Provider DB의 nullable reasoning 설정만 추가하며, 기존 credential 저장 경로·설치형 runtime·Provider Secret은 변경하지 않았다.
- 회귀 검증: migration/package/control/gateway/provider backend 지정 테스트 44 passed; 배포형 관련 Ruff passed; Web 9 files/36 tests passed; typecheck/build passed.
- 테스트를 위해 별도 `.venv-deploy-verification`를 생성했다. WSL-server 운영 DB revision과 backup은 아직 미확인이다. 이 이미지를 기동하면 entrypoint가 migration을 자동 apply하므로 운영 DB 적용 승인 전에는 container를 시작하지 않는다.
- 다음: 지정 branch의 변경을 검토·checkpoint한 뒤 배포 서버의 compose·DB revision·backup 및 host bind 경로를 비밀값 없이 확인한다. `0009`는 `providers.reasoning_effort VARCHAR(16) NULL` 추가이며 rollback은 column drop이므로, DB 적용 직전 신산님께 대상 DB·revision·backup·rollback을 제시해 승인을 확인한다.

## 2026-09-22 — Provider 정본 및 WSL 배포 차단점

- Compose가 DB Provider credential을 이미 읽는 Gateway와 별도로 OCR/Vision/Solar API-key Secret 파일을 필수 선언하고 Vision endpoint/model도 환경변수로 요구하는 회귀를 확인했다. 배포형은 DB Provider의 endpoint/model/encrypted credential만 사용하도록 해당 3종 파일 Secret과 Provider endpoint/model 환경변수를 제거하고, Vision Provider를 DB에서 resolve하도록 수정했다. 설치형 generic backend 동작은 유지했다.
- WSL의 실제 설치형 프로세스는 `127.0.0.1:8642`와 Docker relay `172.17.0.1:8642`에서 응답 중이며 중단·재설치하지 않았다. 요청 IP `172.27.253.53:8642`는 현재 연결 불가다. 배포 컨테이너는 없고, `/home/daon/media-bridge` checkout은 없다.
- `/home/daon/deploy/media-bridge`는 dirty `main`이며 `origin/main` 대비 ahead 324/behind 253이므로 변경하지 않았다. 기존 Docker DB volumes `media-bridge_database`, `media-bridge-wsl_database`가 별도 compose project 소유로 존재하지만 대상 DB와 revision은 확인되지 않았다. 두 볼륨 모두 보존한다.
- 현재 Control API와 settings는 HTTPS 전용이며 평문 요청은 `https_required` 400으로 거부한다. 요청받은 `http://172.27.253.53:8642` 바인딩·HTTP 보안 우회는 적용하지 않았다. 안전한 HTTPS 진입 경로가 필요하다.
- Compose의 비-Provider 시스템 Secret 6개(db password, DB URL, security pepper, snapshot key pair, receipt secret)는 서버 기본 경로에 모두 없다. Provider API-key Secret 파일은 제거 대상이며 새로 만들지 않았다. Compose 기동 시 migration이 자동 apply되므로 확인되지 않은 기존 볼륨으로 기동하지 않았다.
- 추가 검증: migration + gateway/provider/backend + 신규 compose contract 선택 테스트 46 passed, 변경 Python Ruff passed. 전체 packaging suite는 68 passed/7 skipped/6 failed; 실패는 Windows 전용 `os.fchmod`, 기존 compose-network assertion, public docs tree assertion, PowerShell subprocess encoding 등이며 상세는 실행 결과 참조. 앞서 Web 36 tests/typecheck/build도 통과.
- 배포 재개 조건: HTTPS URL/인증서 진입 방식 확정, 새 격리 DB 사용 또는 기존 DB 중 정확한 대상 선택, 6개 시스템 Secret 생성·보관 승인, migration 대상·backup 승인. 설치형 runtime과 이전 volume 정리는 별도 지시 없이는 하지 않는다.

## 2026-09-22 — WSL-server deployment checkpoint

- 신산님 지시로 WSL 접속은 `WSL-server` SSH alias를 사용한다. 최초 확인에서 로컬 WSL distro를 잘못 대상으로 삼았으나, SSH alias 설정을 확인한 뒤 권한 승인 방식으로 접속했다.
- 원격 `/home/daon/deploy/media-bridge`는 `main` HEAD `be56d404af24966ac53f22e0804dbff3e32d91fa`, `origin/main` 대비 ahead 324 / behind 253이며 `docs/install/linux.md` 수정과 `docs/design/` untracked 상태다. 신산님은 이것이 이전 개발 내용이므로 제거 가능하다고 지시했으나 아직 정리하지 않았다.
- 원격 8642는 설치형 런타임이 이미 실행 중이다. `/home/daon/.local/bin/mb status`=`running 127.0.0.1:8642`, `mb health --json`=`healthy=true,status=200`; `172.17.0.1:8642` relay도 HTTP 200이다. 실행 바이너리는 `/home/daon/.media-bridge/runtime/bin/media-bridge-runtime`; config 및 credential 원문은 읽지 않았다.
- 요청 URL의 호스트 IP `172.27.253.53:8642`는 원격에서 HTTP 연결 실패했다. 현재 listener는 `127.0.0.1:8642`와 Docker relay `172.17.0.1:8642`뿐이라 WSL bind 주소 설정/서비스 재기동이 필요하다. 아직 설정이나 프로세스를 변경하지 않았다.
- 신산님은 WSL에 배포해 `http://172.27.253.53:8642`에서 확인하도록 지시했다. 현 시점 source 변경 배포는 미수행이며, source branch 변경은 미커밋 상태다. Provider·onboarding focused tests 15 passed, 전체 Web tests 36 passed, typecheck/build 및 설치형 회귀 27 passed, 관련 personal Python 파일 Ruff 통과.
- 전체 gate는 미통과/미완료: repository Ruff 10 errors (`media_bridge_control/api.py`의 `connections` 미정의 참조 포함), Web lint 15 errors (`TestLabPage*`), 전체 pytest는 71개 진행 후 장시간 무출력으로 중단. WSL DB migration 필요 여부·대상은 아직 판별/적용하지 않았다.
- WSL runtime 교체, `/home/daon/deploy/media-bridge` 정리, DB migration, commit/push는 미수행. 다음은 branch 전체 gate 문제 원인을 분리하고, 사용자가 승인한 이전 checkout 정리 범위와 설치형 runtime 업데이트/rollback 절차를 확인한 뒤 exact commit 배포 여부를 결정하는 것이다.

## 2026-09-19 — Provider catalog schema checkpoint

- `975f940` (`feat: add managed provider catalog schema`) pushed to `origin/codex/auth-totp-recovery-email`.
- Provider에 `llm`, `catalog_id`, `protocol`, `capabilities`를 추가하고 catalog 선택 시 endpoint/protocol/capabilities를 서버에서 보완한다.
- Alembic `0004_managed_provider_catalog`을 추가했다. 기존 legacy provider는 nullable metadata로 보존하고, 데이터가 있는 managed provider의 downgrade는 거부한다.
- 통합 PostgreSQL 검증은 WSL-server 실행 전까지 미검증으로 유지한다.

## 2026-09-19 — Provider catalog selection UI checkpoint

- `f5c14d4` (`feat: add provider catalog selection UI`) pushed to `origin/codex/auth-totp-recovery-email`.
- 설치형 onboarding과 배포형 operations 화면에서 분석/Non-Vision LLM 유형과 카탈로그 Provider를 선택한다.
- 선택한 카탈로그의 endpoint, protocol, capability, 권장 Secret 환경변수 이름을 자동 채우며 Secret 원문은 저장하지 않는다.

## 2026-09-19 — N:N routing profile checkpoint

- 분석 Provider와 Non‑Vision LLM Provider의 ID 목록을 각각 저장하는 `routing_profiles`와 관리 API를 추가했다.
- `priority`, `fallback`, `health`, `cost` 전략을 선택할 수 있고, 서버가 Provider 종류·존재 여부를 검증한다.
- Console에 여러 Provider를 선택하는 Routing 화면과 `/routing-profiles` 경로를 추가했다.

## 2026-09-19 — WSL PostgreSQL verification

- WSL-server 임시 checkout `465ae12`에서 전용 PostgreSQL 컨테이너를 생성해 `test_migrations.py`와 `test_connection_migration.py`를 실행했다: 4 passed.
- 같은 환경에서 `test_configuration_api.py`를 실행했다: 2 passed.
- 테스트 컨테이너 `media-bridge-test-pg`는 검증 후 제거했다.

## 2026-09-19 — Provider selection primitive

- `media_bridge_gateway/provider_selection.py`에 enabled·capability·health 필터와 priority/fallback/health/cost 선택 규칙을 추가했다.
- 후보가 없으면 `provider_route_unavailable`로 fail-closed 처리한다.
- Gateway snapshot/runtime wiring과 실제 downstream 호출 연결은 아직 남아 있다.

## 2026-09-19 — OpenAI-compatible model discovery endpoint

- 인증된 Data Plane에 `GET /v1/models`를 추가했다.
- 서명된 snapshot의 안전한 `models` 목록만 OpenAI 호환 `{object,data}` 형식으로 반환한다.
- `/v1/models`는 `responses:invoke` scope와 동일한 Data Plane 인증을 사용한다.
- 모델 목록은 실제 snapshot의 `registry.models` 구조와 top-level 호환 구조를 모두 읽는다.

## 2026-09-18 — 배포형 범위 초안

- 신산님 결정: 설치형과 구분되는 배포형은 외부 Endpoint, 사용자별 API key, 분석 Provider와 Non-Vision LLM Provider, N:N routing, 비용·분석·모니터링·감사 기능을 포함해야 한다.
- 결정된 기본 연결: 분석 Provider와 Non-Vision LLM Provider는 라우팅 프로필을 통한 N:N 연결이며 priority/fallback/health/cost 정책으로 자동 선택한다.
- 결정된 외부 연동: OmniRoute에는 설치형 localhost가 아니라 배포형 HTTPS Media Bridge Endpoint를 OpenAI 호환 Provider로 등록한다.
- 미결정: Anthropic 호환 세부 계약, OmniRoute의 tenant 헤더 전달 방식, 1차 Provider catalog의 최종 승인과 가격표 정책.

## 2026-09-19 — ysna-server deployment checkpoint

- Deployed branch commit `93a8312` to `/home/ubuntu/deploy/media-bridge` and rebuilt `media-bridge-control:0.1.0-deploy`.
- Applied approved Alembic migration `0004_managed_provider_catalog -> 0005_routing_profiles`; database reports `0005_routing_profiles`.
- Control Plane container is healthy and serving on its configured HTTPS proxy path.
- Data Plane container is not healthy because the snapshots volume has no signed `active.json` yet; initial setup/publish is required before gateway traffic can run.
- User smoke test remains pending by request. No user credentials or secret values were printed.

## 2026-09-19 — Provider setup optionality and catalog query fix

- `3f395ab` fixes the admin API path validator to preserve approved query parameters, so `/provider-catalog?kind=analysis|llm` can load.
- Provider onboarding now states the connection is optional and exposes an explicit skip-to-console action.
- Web tests (9 targeted), lint, TypeScript check, and production build passed.
- Deployed the updated Control image to ysna-server; Control container is healthy. A fresh login is required after the container recreation.
- Data Plane remains waiting for the initial signed snapshot, as previously recorded.

## 2026-09-19 — pre-snapshot console access fix

- `37aad3d` allows the administrative console and setup navigation before the first signed snapshot; the snapshot remains required only for gateway traffic.
- Targeted guard/API tests (10 passed), lint, TypeScript check, and production build passed.
- Rebuilt and redeployed Control on ysna-server; container is healthy.

## 2026-09-19 — encrypted Provider API key deployment

- `e051d8a` adds encrypted Provider API key persistence using the existing SecurityContext Fernet key; Provider responses expose only `has_api_key`.
- Provider create/onboarding and operations forms accept an API key without requiring an environment-variable reference.
- `0006_provider_api_keys` adds the encrypted column and permits DB-backed references. The migration was applied on ysna-server after replacing the existing provider secret constraint transactionally.
- Control image rebuilt and redeployed; Control and PostgreSQL containers are healthy. Data Plane remains snapshot-dependent.
- Web targeted tests (10), lint, TypeScript check, and production build passed before deployment.

## 2026-09-19 — Provider CRUD 화면 표준 수정·ysna-server 재배포

- `7998cb3` adds the standard Providers list actions: `Provider 등록` opens a dialog, each writable row has `수정`, and selected rows can be removed with `선택 삭제` after confirmation. Viewer remains read-only.
- Regression coverage added for registration dialog, edit dialog prefill, and bulk DELETE requests. Web tests `29 passed`, lint passed, TypeScript check and production build passed.
- Rebuilt and redeployed `media-bridge-control:0.1.0-deploy` on ysna-server from the pushed branch commit.
- Deployment initially restarted because existing Secret files were `ubuntu:ubuntu 0400` while the image runs as UID `10001`; values were not changed. Secret ownership was corrected to `10001:10001` with mode `0400`; Control and PostgreSQL are healthy afterward.
- Data Plane remains restarting because the signed snapshot is still absent; this is outside the Provider screen change and requires initial snapshot publish before gateway traffic.

## 2026-09-19 — ysna public 502 upstream network repair

- Public `https://media-bridge.sinsan.kr` returned OpenResty 502 because Nginx Proxy Manager was attached only to `proxy-network`; its configured upstream `media-bridge-control` is on `media-bridge_product`.
- Control and PostgreSQL were healthy; Data Plane remained snapshot-dependent and was unrelated to the Control console 502.
- Connected the existing `nginx-proxy-manager` container to Docker network `media-bridge_product` without changing source, secrets, or database data.
- Verification: NPM resolved `media-bridge-control` at `172.26.0.2`, upstream health returned HTTP 200, and the public URL returned HTTP 200.

## 2026-09-19 — 세션 복구 후 Provider 쓰기 권한 수정

- 원인: `/admin/v1/me`가 `username`과 `role`만 반환해 새로고침 후 프런트 CSRF 상태가 `null`이 되었고, 관리자도 Provider 쓰기 UI가 숨겨졌다.
- 수정: 세션 복구 시 백엔드가 새 CSRF 토큰을 발급하고, 프런트가 이를 메모리 상태에 반영하도록 했다. 기존 CSRF 검증은 유지한다.
- 검증: Web 테스트 `29 passed`, lint, TypeScript 검사, production build, Python `compileall` 통과. PostgreSQL 통합 테스트는 Windows 로컬 fixture 기동이 멈춰 미검증이며 통과로 표시하지 않았다.
- 다음 조치: 이 커밋을 ysna-server Control 이미지로 배포하고 공개 `/providers`에서 새로고침 후 관리자 등록 버튼과 실제 등록/수정/삭제를 확인한다.
- 배포 완료: `7fcf220` 기준 Control 이미지를 ysna-server에서 재빌드·재기동했고 컨테이너 health가 `healthy`가 되었다. 공개 `/`와 `/providers`는 HTTP 200을 반환했다.
- Data Plane은 서명된 초기 snapshot 부재로 계속 재시작 중이며, 이번 관리자 콘솔 수정과 무관하다. 브라우저 관리자 smoke는 신산님이 수행한다.

## 2026-09-19 — 카탈로그 표시명 Provider 저장 오류 수정

- 원인: 카탈로그 표시명 `Upstage Document Parse`가 공백을 포함한 Provider 이름으로 전송되어 서버 식별자 검증에 거부되었다.
- 수정: 카탈로그 선택 시 화면 표시명은 유지하고 저장 이름은 안정적인 `provider_id`(`upstage-document-parse`)로 자동 입력한다.
- Web 테스트 `29 passed`, lint, TypeScript 검사, production build 통과. ysna-server Control 재배포 후 공개 `/providers`에서 관리자 저장 동작을 확인한다.
- 배포 완료: `18745fd` 기준 Control 재빌드·재기동 후 health `healthy`; 공개 `/`와 `/providers` HTTP 200 확인. Provider 등록 화면의 실제 저장 smoke는 신산님이 수행한다.

## 2026-09-19 — 콘솔 로그아웃 버튼 추가

- 헤더에 인증된 사용자용 `로그아웃` 버튼을 추가해 CSRF 보호 `/admin/v1/auth/logout` 호출 후 로그인 화면으로 돌아가도록 했다.
- 회귀 테스트를 추가했고 Web 테스트 `30 passed`, lint, TypeScript 검사와 production build가 통과했다.
- 다음 조치: 이 커밋을 ysna-server Control 이미지로 재배포하고 공개 URL의 헤더 로그아웃 버튼 노출을 확인한다.

- 배포 완료: `4ca6def`에서 Control 이미지를 재빌드·재기동했고 올바른 Ed25519 Secret 매핑 후 health가 `healthy`가 되었다. 공개 `/`와 `/providers`는 HTTP 200을 반환한다.
- 배포 중 원격 전용 Compose 파일을 보존하지 않은 rsync 옵션으로 삭제하는 오류가 1회 발생했다. Secret 값과 DB/볼륨 데이터는 변경되지 않았고, 기존 컨테이너 설정을 확인해 `compose.ysna.yaml`을 Secret 원문 없이 복원·구문 검증했다.
- Data Plane은 기존과 같이 서명된 초기 snapshot 부재로 재시작 중이다. 실제 로그아웃 클릭 smoke는 신산님이 공개 URL에서 확인하면 된다.

## 2026-09-19 — 로그아웃 후 로그인 오류 표시 수정

- 원인: 로그아웃 후 `anonymous` 상태의 `errorCode`가 비어 있어도 로그인 실패 경고를 렌더링했다.
- 수정: 실제 오류 코드가 있는 경우에만 경고를 표시하고, 로그아웃 후 로그인 화면은 깨끗하게 표시한다.
- Web 테스트 `30 passed`, lint, TypeScript 검사와 production build 통과.
- ysna-server 배포 설정에 프록시 `FORWARDED_ALLOW_IPS=172.26.0.3`을 복구해 공개 로그인 요청이 `https_required`로 거부되지 않도록 했다. `admin/admin` API 응답은 이제 예상된 `totp_required`다.
- 배포 완료: `1cd737c` 기준 Control 이미지를 재빌드·재기동했고 health가 `healthy`; 공개 `/`와 `/providers`는 HTTP 200이다. 브라우저에서 로그아웃 후 로그인 화면에 오류 경고가 남지 않는 것을 확인했다.

## 2026-09-19 — 콘솔 기본 언어 한국어 통일

- 좌측 메뉴, 대시보드·Provider·라우팅·모델·정책·스냅샷·감사·시스템·연결·테스트 랩 화면의 사용자 노출 문구를 한국어로 통일한다.
- `upstage-document-parse`, `upstage-solar`, Endpoint URL과 같은 Provider 식별자·고유명사·기술 값은 원문을 유지한다.
- Web 테스트 `30 passed`, lint, TypeScript 검사와 production build 통과 후 ysna-server에 재배포한다.
- 배포 완료: `8c6e555` 기준 Control 이미지를 재빌드·재기동했고 health가 `healthy`; 공개 HTML은 최신 한국어 UI 번들을 제공하며 `/`·`/providers`는 HTTP 200이다.

## 2026-09-19 — 관리 화면 표준화 및 라우팅 프로필 일괄 삭제

- 라우팅 프로필, 모델, 정책, 접근 키, 연결 화면을 목록 중심으로 정리하고 등록·수정은 팝업, 삭제·폐기는 선택 일괄 작업으로 통일했다.
- 라우팅 프로필은 분석 Provider와 Non‑Vision LLM Provider의 N:N 연결을 유지하며 우선순위·대체 경로·상태 우선·비용 우선 전략을 한국어로 표시한다.
- 라우팅 프로필 DELETE API를 추가했다.
- Web 테스트 30 passed, lint와 TypeScript/build 통과. Python compileall·git diff --check 통과.
- ysna-server 재배포와 실제 브라우저 smoke는 다음 단계다.

## 2026-09-19 — 관리 화면 표준화 배포

- `0aae60f`를 ysna-server Control 이미지로 재빌드·재기동했다.
- Control 컨테이너 상태 `healthy`, 공개 `https://media-bridge.sinsan.kr/` 및 정적 번들 응답 HTTP 200을 확인했다. 공개 URL의 로컬 인증서 주체 불일치로 Windows curl은 `-k` 검증을 사용했다.
- Data Plane의 서명 snapshot 의존 상태는 기존과 동일하며 이번 Control 화면 변경 범위가 아니다.

## 2026-09-19 — Provider 선택 모델과 기준 모델

- Provider 카탈로그에 기준 모델을 추가했다.
- Provider 등록·수정 팝업에서 `기준 모델 (선택)`을 지정할 수 있으며, 비워두면 카탈로그 기준 모델을 자동 사용한다.
- Provider 응답에 적용 모델을 표시하고 `0007_provider_models` migration으로 사용자 지정 모델을 저장한다.
- Web 테스트 30 passed, lint·TypeScript·build·ruff·compileall 통과. 기존 PostgreSQL 통합 테스트는 로컬 fixture 기동 지연으로 미검증이다.
- 다음 단계: 커밋 후 ysna-server에 migration 적용과 Control 재배포, 공개 URL 확인.

## 2026-09-19 — Provider 기준 모델 migration guard 수정 및 재배포

- `9e69566`에서 배포 마이그레이션 스크립트가 `0007_provider_models`를 지원하고 해당 head까지 자동 적용하도록 수정했다.
- ysna-server 재배포 시 `0006_provider_api_keys -> 0007_provider_models`가 적용되었고 DB `alembic_version`은 `0007_provider_models`이다.
- Control 및 PostgreSQL 컨테이너는 `healthy`이며 Control 로그에서 migration 완료와 Uvicorn 기동을 확인했다.
- 서버 내부 공개 URL 확인: `/`, `/providers`, `/routing`, `/models` 모두 HTTP 200. Data Plane은 기존과 같이 서명된 초기 snapshot 부재로 재시작 중이다.
- 로컬 Windows에는 Python 실행기가 없어 migration pytest를 실행하지 못했다. Web 30 tests, lint, TypeScript/build와 배포 전 compileall 결과는 앞선 커밋 검증을 유지한다.

## 2026-09-19 — DB API 키 수정 팝업 자동값 검증 오류 수정

- DB에 저장된 Provider를 수정할 때 자동 표시되는 `provider_api_key`를 환경변수 이름 정규식으로 검증하던 UI 오류를 수정했다.
- DB 참조는 `Secret 저장 위치` 읽기 전용으로 표시하고, 환경변수 참조에만 대문자 환경변수 형식을 적용한다.
- Web Operations 테스트 6개 통과, lint와 TypeScript/build 통과. ysna-server 재배포 후 수정 팝업에서 저장 smoke를 확인한다.

- 배포 완료: `abeab1f` 기준 Control 이미지를 ysna-server에서 재빌드·재기동했고 Control과 PostgreSQL이 `healthy`이다.
- 공개 `/` 및 `/providers`는 서버 내부 확인 기준 HTTP 200을 반환한다. DB Provider 수정 팝업의 저장 smoke는 신산님이 브라우저에서 확인한다.

## 2026-09-19 — DB API 키 표시 문구 개선 재배포 확인

- `d9ecc9f`에서 DB 내부 식별자 `provider_api_key`를 수정 팝업에 노출하지 않고 `DB에 저장된 API 키 사용 중`으로 표시하도록 변경했다.
- Operations 테스트 6개, lint, TypeScript 검사, production build 통과 후 ysna-server에 재배포했다.
- Control 컨테이너는 `healthy`, 공개 `/`와 `/providers`는 HTTP 200이다.
- Chrome Provider 수정 팝업을 강제 새로고침 후 실제 확인해 최신 표시 문구가 노출되는 것을 확인했다.

## 2026-09-19 — Provider Secret 내부 정보 완전 비표시

- 신산님 결정에 따라 `provider_api_key`와 Secret 저장 위치를 Provider 목록·수정 팝업에서 모두 제거했다.
- 목록은 키 원문이나 내부 식별자 대신 `등록됨` 상태만 표시하고, 수정 팝업은 API 키 변경 입력만 제공한다.
- Operations 테스트 7개, lint, TypeScript 검사, production build 통과.
- `04e1987` 기준 ysna-server 재배포 완료. Control `healthy`, 공개 `/`·`/providers` HTTP 200.
- Chrome에서 강제 새로고침 후 목록의 `등록됨`과 수정 팝업의 Secret 필드 비표시를 실제 확인했다.

## 2026-09-19 — 한국어 라우팅 프로필 이름 저장 오류 수정

- 원인: 라우팅 프로필 이름 스키마가 ASCII 문자만 허용해 `기본 문서 분석` 같은 한국어 이름을 거부했다.
- `RoutingProfileCreate/Update.name` 검증을 Unicode 이름을 허용하는 공백 규칙으로 변경하고, 한국어 표시 이름 회귀 테스트를 추가했다.
- 로컬 검증: 라우팅 프로필 단위 테스트 3개, Operations 웹 테스트 7개, lint, TypeScript/build, Python compileall 통과.
- `1ca267a` 기준 ysna-server Control 이미지를 재빌드·재기동했다. Control 컨테이너는 `healthy`이며 공개 `/`·`/routing-profiles`는 HTTP 200이다.
- 브라우저에서 실제 저장 버튼을 누르는 사용자 smoke는 신산님이 확인한다.

## 2026-09-19 — 모델 Provider 지정 및 접근 키 목록 표시 수정

- 모델 등록·수정 팝업에 Non-Vision LLM Provider 선택을 추가하고, 저장 시 선택한 Provider를 함께 검증한다.
- 모델 capability 레코드에 Provider 연결을 저장하도록 `0008_model_provider` 마이그레이션을 추가했다.
- 정책 등록 기본 이름을 `기본 미디어 보안 정책`으로 변경하고 한국어 정책 이름을 허용했다.
- 접근 키 목록에서 selector 일부가 상태 열에 노출되던 렌더링 오류를 제거하고, API의 `revoked` 값으로 `활성`·`폐기`를 표시하도록 수정했다.
- 웹 테스트 7개, lint, TypeScript/build, Python compileall 통과. ysna-server 재배포 후 접근 키 폐기와 모델·정책 등록 smoke를 확인한다.

## 2026-09-19 — 0008 마이그레이션 적용 경계 수정

- Control 시작 마이그레이션 스크립트의 지원 목록과 단계 검증에 `0008_model_provider`를 추가했다.
- 초기 재배포에서 0007에 머물러 502가 발생했으나, 수정 후 DB head가 `0008_model_provider`로 적용되고 Control이 `healthy`가 됐다.
- 공개 `/`, `/models`, `/credentials`, `/policies`는 HTTP 200을 확인했다.

## 2026-09-20 — Test Lab routed upstream/downstream execution

- Test Lab은 항상 활성 라우팅 프로필을 선택하고, 선택한 라우팅의 analysis Provider로 파일을 실제 전송한 뒤 추출 텍스트를 LLM Provider에 전달한다.
- 결과 패널은 `extractedText`, `forwardedText`, `originalMediaForwarded`, `answer`를 포함한 실제 처리 결과 JSON을 표시한다. 변환 profile·수동 endpoint·API key 입력은 제거된 상태다.
- Provider 카탈로그의 base endpoint(`/v1`)는 downstream protocol에 맞는 `/chat/completions` 또는 `/responses`로 보정하고, Document Parse OCR 옵션을 함께 전송한다.
- 웹 Test Lab 테스트 3개, TypeScript/build, Python ruff·compileall 통과. `317b012` 기준 ysna-server 재배포 후 `/test-lab` HTTP 200 확인.
- PostgreSQL integration `test_test_lab_api.py`는 기존 preview 검증 계약을 전제로 해 새 실제 호출 계약에 맞춘 별도 갱신이 필요하며, 이번 확인에서 실행이 정체되어 PASS로 판정하지 않았다.

## 2026-09-20 — Test Lab managed access-key selection

- OmniRoute → Media Bridge 시험의 키 라벨을 OmniRoute API key에서 Media Bridge 접근 키로 수정했다.
- 접근 키 관리 목록에서 `responses:invoke` 권한이 있고 폐기되지 않은 키를 선택할 수 있게 했다. 원문 키는 일회성 발급 정책상 서버에서 복구하지 않고, 사용자가 보관한 `mbc_...` 원문을 별도 입력한다.
- TestLabPage 웹 테스트 4개와 TypeScript/build 통과.
- `033295c`를 ysna-server `/home/ubuntu/deploy/media-bridge-033295c`에 배포했고 Control 컨테이너 `healthy`를 확인했다. 기존 `tests/control/integration/test_configuration_api.py`와 `.pr-body.md`는 미관련 dirty 상태로 보존했다.

## 2026-09-20 — Test Lab redundant selector and error wording cleanup

- Media Bridge 접근 키 관리 목록 선택 상자는 호출에 사용되지 않는 식별자 표시였으므로 제거했다.
- 오류 문구의 `OmniRoute endpoint/API key` 표현을 `Media Bridge endpoint/접근 키 원문`으로 수정했다.
- TestLabPage 웹 테스트 4개와 TypeScript/build 통과. `36f96fa`를 ysna-server에 배포했고 `/test-lab` HTTP 200 및 Control `healthy`를 확인했다.

## 2026-09-23 — 관리 화면 수정자·수정일시 표시

- Provider, 라우팅 프로필, 모델, 정책의 등록·수정 시 로그인 사용자명을 `updated_by`에 기록하고 목록에 수정자와 수정일시를 표시한다.
- `0013_management_audit_fields` migration으로 네 관리 테이블에 감사 필드를 추가했다. 기존 행은 과거 수정자를 복원할 수 없으므로 값이 없을 때 `—`로 표시하며, 신규 등록·수정부터 실제 관리자 계정을 기록한다.
- 모델 Capability의 근거 메모는 선택 입력이며, 화면의 30일 만료를 모델 정책으로 강제하지 않는다. 파일·영수증 등의 보안 TTL과는 별개다.
- Web typecheck, Operations 14개, production build, Control unit 62개, migration packaging 14개 통과. PostgreSQL fixture 기반 migration integration은 로컬 실행이 정체되어 미검증이다.
- WSL-server에 `0d4b16f`를 배포했다. Control/Data/DB 컨테이너는 running, `http://172.27.253.53:18642/health`는 `ok`, DB head는 `0014_model_no_expiry`다.

## 2026-09-23 — 한글 접근 키 이름 발급 오류 수정

- 원인: `CredentialCreate.name`이 ASCII 영숫자만 허용해 화면에서 입력한 `임시`를 422로 거부했고, Web은 이를 `접근 키 작업을 완료하지 못했습니다.`로만 표시했다.
- 접근 키 이름은 Unicode 영숫자와 기존 구분자(`_`, `.`, `-`)를 허용하도록 검증을 수정하고, 한글 표시 이름 회귀 테스트를 추가했다.
- 수정 전 회귀 테스트는 정규식 불일치로 실패했고, 수정 후 단위 테스트는 통과했다. PostgreSQL 통합 테스트는 로컬 fixture 기동이 정체되어 중단했으므로 미검증이다.
- `952bacc`를 push하고 WSL-server에 재배포했다. Control/Data/DB 컨테이너는 running, DB head는 `0014_model_no_expiry`, 배포 컨테이너에서 `임시` 모델 검증 통과를 확인했다.

## 2026-09-24 — 통합 검증 및 main 병합·ysna-server 배포 인수 상태

- 요청 branch `codex/manual-integrated-revision`의 현재 검증 HEAD는 `46f085a09f32c54b6062a4f9ed384076b5c77762` (`Resolve console lint and request test typing`)이며 원격 branch에 push된 상태다.
- ysna-server 임시 QA 환경에서 Python 전체 테스트 589 passed, 6 skipped, Ruff 전체 검사, strict mypy(84 source files), compileall이 통과했다. HEAD `a35f53f` 기준 Python gate이며 그 이후 Python 변경은 없다. 최종 HEAD `46f085a`의 Web은 Vitest 41 passed(9 files), ESLint, TypeScript, Vite production build가 통과했다. 실제 외부 Provider 호출은 수행하지 않았다.
- ysna-server DB migration revision은 `0014_model_no_expiry`로 확인되어 branch의 migration 대상과 일치했다. 운영 DB migration 및 데이터 변경은 수행하지 않았다.
- GitHub PR 생성은 `cyhuh7950/media-bridge` API의 HTTP 422 `must be a collaborator`로 거부됐다. 로컬 `gh`의 등록 계정 token도 유효하지 않았다. 자격 증명이나 계정을 변경하지 않았고, 정책에 따라 main 직접 push/우회 병합은 하지 않았다. 따라서 PR, main 병합, 앱 재배포는 미완료다.
- QA DB 컨테이너 `media-bridge-merge-qa-20260924-db` 및 임시 venv `/tmp/media-bridge-merge-qa-20260924`는 정리 확인이 남았다. 정리 명령 전 SSH 별칭 `WSL-server` 접속이 `Could not resolve hostname wsl-server`로 실패해 원격 자원 상태를 확인하거나 삭제하지 못했다. 접근 복구 후 정확히 해당 두 QA 자원만 확인·정리한다.
- 재개 조건: GitHub에서 collaborator 권한이 있는 계정으로 연결 인증을 복구한다. 그 뒤 이 branch로 PR 생성→검토/필수 gate→병합→merged-main smoke→ysna-server 재배포 및 `http://172.27.253.53:18642/` 사용자 확인 주소 점검을 수행한다. 서버 접근이 복구되면 QA 자원 정리부터 재개한다.

## 2026-09-24 — 설치형 추론 등급 npm 후보 패키지 준비

- 작업 브랜치 `codex/installed-reasoning-level-config`에서 후보 버전 `@cyhuh/media-bridge@0.1.14` 준비를 진행한다. `main`, 사용자 PC의 `127.0.0.1:8642`, ysna-server, 공개 GitHub Release/tag 및 npm registry는 변경하지 않는다.
- 세 native runtime reusable workflow가 지정된 버전/source SHA를 받아 빌드하도록 조정했고, branch 전용 후보 workflow·artifact 일치성 조립기·격리 native install 검증기를 추가했다. Actions 권한은 `actions: read`, `contents: read`로 제한하고 수동 공개 workflow 실행은 no-op 안내만 하도록 했다. 실제 publish 경로는 정확한 `release-vX.Y.Z` tag에서만 연결된다.
- `packaging/npm/package.json` 버전은 0.1.14로 갱신했다. 직전 공개 runtime-manifest 0.1.13은 보존하고 후보 assembler가 임시 staging package/manifest를 생성한다.
- 검증: `node --test tests/npm/*.test.cjs` — 81 passed, 4 skipped, 0 failed(Windows 조건부 skip 포함); 두 후보 `.cjs` 스크립트 `node --check`, 두 Linux verifier `bash -n`, `git diff --check` 통과. 전용 npm cache를 이용한 `npm pack --dry-run --json`은 0.1.14 package 파일 10개만 포함함을 확인했다.
- 환경 한계: 호스트 Python은 설치되어 있지 않아 Python packaging suite와 세 플랫폼 native runtime 생성/설치는 아직 검증하지 않았다. GitHub Actions workflow YAML 전용 validator도 로컬에 없다. 후보 workflow의 실제 Windows x64/Linux x64/Linux ARM64 실행, tarball install·health·설정 UI/API 검증은 아직 `UNVERIFIED`이며 feature branch push 뒤 결과를 확인해야 한다.
- 구현 checkpoint와 후속 상태 문서를 기존 SSH alias로 순차 push했다. 최종 push 뒤 read-only `git ls-remote`에서 local/remote 동일 SHA와 clean branch worktree를 확인했다.
- 다음 조치: GitHub Actions의 `Build npm runtime candidate` 실행에서 Windows x64/Linux x64/Linux ARM64 실제 빌드·설치 결과를 확인한다. 현재 실행 결과는 로컬에서 조회할 수 없어 세 플랫폼 native 검증은 미완료다. Python packaging suite도 호스트 Python 부재로 미실행이다. Actions 실패 시 실패한 단계만 수정·재검증한다. 공개 publish, main 병합, 설치형 로컬 runtime 변경, ysna 배포는 계속 범위 밖이다.

## 2026-09-25 — npm 후보 Windows Actions 계약 테스트 실패 수정

- Actions 실행 `36014733494` (`d909374`)에서 Linux x64·ARM64 runtime build는 성공했고 Windows x64 job은 `Run artifact contract tests` 단계에서 실패했다. assemble/install 후속 job은 실패 선행조건 때문에 skip됐다. 익명 Actions 화면은 테스트 출력 대신 일반 exit code만 보여 상세 로그는 확인할 수 없었다. GitHub 계정으로 로그인하지 않았다.
- Windows에서 동일한 `tests/packaging/test_runtime_artifact_contract.py`를 재현했다. 두 계약 테스트가 reusable workflow 방식 이전의 `run-id`, workflow 내부 manifest 검증, 직접 `github.sha` 인자와 옛 npm publish 문자열을 계속 요구해 현재 pipeline과 불일치했다.
- 회귀 계약 테스트를 현재 구조에 맞췄다: 세 reusable build의 exact source SHA 전달, 5개 artifact 다운로드, `assemble-candidate.cjs`의 source/digest/manifest 검증, verifier로부터 전달된 source SHA 및 실제 npm tarball publish command를 검사한다. 이 계약 테스트 파일 변경도 후보 workflow를 다시 실행하도록 경로 필터에 등록했다.
- 검증: Windows 호스트에서 `tests/packaging/test_runtime_artifact_contract.py` 전체 14 passed. Actions 로그에서 보인 실패 job 단계를 로컬에서 재현하고, 수정 후 전체 계약 suite를 통과했다. native artifact 재빌드·후보 조립·격리 설치는 새 Actions 실행으로 재확인해야 한다.
- 다음 조치: 변경을 기존 SSH alias로 push해 path-filtered candidate workflow를 다시 실행하고 세 플랫폼 build, assembly 및 native install 결과를 확인한다. 공개 publish, main 병합, 로컬 runtime 변경, ysna 배포는 계속 범위 밖이다.

## 2026-09-25 — npm 후보 native install 재검증 중단

- 수정 checkpoint `0096ac4`에서 Actions run `36030131823`이 실행됐다. Windows x64·Linux x64·Linux ARM64 runtime build와 `assemble-candidate`가 모두 성공했고 candidate artifact가 생성됐다.
- `verify-native-installs`의 격리 설치·실행 단계는 세 플랫폼 모두 실패했다. 익명 run/job 화면은 `Process completed with exit code 1`만 표시하고 로그 링크는 로그인으로 제한된다. 비인증 공개 logs endpoint도 HTTP 403이었다. GitHub 계정·토큰은 사용하지 않았다.
- 공통 설치/검증 구간의 상세 stderr와 실패 명령을 확인할 수 없어 원인은 아직 미확정이다. runtime 설치 성공으로 판정하지 않으며, 추정 수정·추가 재실행은 하지 않는다.
- 다음 조치: 로그 열람 가능한 환경에서 해당 실패 step의 `npm install` 및 `verify-candidate-install.cjs` 출력 원문(토큰·Secret은 제거)을 확보한 뒤, 최초 오류부터 재현·수정한다. 공개 publish, main 병합, 로컬 runtime 변경, ysna 배포는 계속 범위 밖이다.

## 2026-09-25 — npm 후보 설정 저장 403 수정

- 신산님이 공유한 Actions 상세 로그에서 세 플랫폼 공통 실패는 health 확인이 아니라 `POST /api/settings`의 `403 !== 200`이었다. 설치형 runtime은 기존 same-origin 보호에서 `Origin`이 없는 설정 저장 요청을 거부한다.
- 제품의 인증·보안 규칙은 변경하지 않았다. 후보 설치 검증기에서 settings POST에 실제 loopback base URL의 Origin을 포함하도록 수정하고, loopback HTTP 서버가 수신 Origin·응답·JSON body를 확인하는 회귀 테스트를 추가했다.
- TDD 증거: 신규 회귀 테스트는 수정 전에 `postSameOriginJson is not a function`으로 실패했고, 수정 후 통과했다.
- 검증: `node --test tests/npm/media-bridge-release-candidate.test.cjs` 15 passed; `node --test tests/npm/*.test.cjs` 82 passed, 4 skipped, 0 failed; `git diff --check` 통과.
- 수정 commit `c331daf`를 기존 SSH alias `github-cyhuh7950`로 push했다. Actions run `36032355848`은 3분 52초 만에 전체 성공했으며, Linux x64·Linux ARM64·Windows x64 runtime build, 후보 조립, 각 플랫폼의 격리 npm install 및 설정 저장 검증이 모두 성공했다.
- Actions는 actions/checkout@v4, setup-node@v4, setup-python@v5, upload-artifact@v4 및 download-artifact@v4에 대해 Node.js 20 deprecation warning을 표시했고 Node.js 24로 실행했다. 이번 후보 검증은 통과했으며 warning 자체는 별도 추적 항목이다.
- 후보 artifact는 run `36032355848`에 생성됐다. 이는 검증 후보이며 공개 release나 npm publish가 아니다. 공개 publish, main 병합, 로컬 runtime 변경, ysna 배포는 하지 않았다.

## 2026-09-25 — 공개 npm 배포·main 병합 승인 및 통합 검증

- 신산님이 공개 npm 배포와 `main` 병합을 명시 승인했다. 설치형 npm `0.1.14`에 한해 진행하며 ysna-server와 사용자 PC의 `127.0.0.1:8642`는 변경하지 않는다.
- 최신 `origin/main`은 `7687bdb22b5ad9d2b85b2e342b74961f339144f5`로 갱신됐고 로컬 `main`도 fast-forward하여 같은 SHA다. 원격 변경은 runtime builders 3개, npm publish workflow, `.deb` 2개와 Windows MSI workflow 삭제다.
- 승인 범위에 따라 기능 브랜치에서 npm 관련 네 workflow만 유지해 충돌을 해결했다: linux-arm64, linux-x64, win32-x64 runtime builder와 `publish-npm-runtime-release.yml`. 원격 `main`에서 제거된 `.deb`/`.msi` workflow 3개는 복원하지 않는다.
- 최신 `origin/main`을 기능 브랜치에 병합 중이다. 통합 후 `node --test tests/npm/*.test.cjs`는 82 passed, 4 skipped, 0 failed; Python `tests/personal/test_npm_runtime.py tests/packaging/test_runtime_artifact_contract.py`는 30 passed; 관련 Ruff 검사는 통과했다. Python test 실행은 저장소 venv(`D:\Project\Media-Bridge\.venv`)를 사용했다.
- 이전 검증의 pytest 임시 폴더 2개는 정확한 worktree 내부 경로임을 확인했지만 Windows ACL access denied로 삭제되지 않아 보존했다. 이 외 소스·workflow 테스트에는 영향을 주지 않는다.
- 다음: exact integrated SHA의 세 플랫폼 candidate 검증 후 `main` 반영과 승인된 공개 npm release를 진행한다. 게시 여부는 registry와 public Release로 사후 확인한다.

## 2026-09-25 — Media Bridge 0.1.14 공개 npm 배포 및 main 통합 완료

- 최신 main을 포함한 통합 branch SHA `6d0b7a1fd7613352e26167ec580f11c1a86eccc6`에서 candidate Actions run `36037001746`이 성공했다. Linux x64, Linux ARM64, Windows x64 빌드, 후보 assembly 및 세 native runner의 격리 npm 설치·health·설정 저장 검증이 모두 통과했다.
- 통합 직전 npm suite `83 passed, 4 skipped, 0 failed`; Python 설치형/packaging 검증 `30 passed`; 관련 Ruff 및 `git diff --check` 통과. local main에서 npm suite를 다시 실행해 `83 passed, 4 skipped, 0 failed`를 확인했다.
- 최신 원격 `main`의 workflow 삭제 변경을 보존했다. npm runtime builders 3개와 npm release workflow만 복구했으며 `.deb` 2개 및 Windows MSI workflow는 삭제 상태로 유지했다.
- 원격 main은 검증된 `6d0b7a1`로 SSH alias `github-cyhuh7950`를 통해 fast-forward 반영됐다. 정확한 release tag `release-v0.1.14`도 같은 SHA를 가리킨다.
- Release workflow run `36037747821`은 세 플랫폼 runtime build, release assembly, GitHub Release asset 업로드 및 `publish-npm-package` OIDC step까지 모두 success다. 공개 GitHub Release는 [v0.1.14](https://github.com/cyhuh7950/media-bridge/releases/tag/v0.1.14)다.
- npm registry를 cache-bypass로 재조회해 `0.1.14` 존재, latest dist-tag `0.1.14`, tarball endpoint HTTP 200을 확인했다. Integrity: `sha512-GQuWUtTBMDjr1cdSBLnTq8QpNzI0WaJMtARtj3tvv2M17QVlfR3FWwgExY4ugl31vjzCx4C1XicrRI/7Iq3Q6A==`. 일반 캐시 조회는 잠시 `0.1.13`을 반환했으나 registry version endpoint와 cache-bypass metadata에서는 게시를 확인했다.
- README형 사용 매뉴얼의 공개 상태 설명을 0.1.14로 갱신했다. ysna-server와 사용자 PC `127.0.0.1:8642`는 배포·수정하지 않았다.
- 한계: 공개 registry에서 내려받은 tarball을 별도 새 local prefix에 설치하는 검증은 수행하지 않았다. 동일 release workflow의 공개 tarball을 만들기 전 exact integrated source candidate는 세 native runners에서 설치·기동·설정 저장까지 검증했고, 게시된 tarball URL은 HTTP 200이다.
- 정리 보류: 기능 worktree의 pytest 산출물 임시 폴더 3개는 Windows ACL access denied로 제거할 수 없어 보존 중이다. worktree와 기능 브랜치는 강제 삭제하지 않았다.

## 2026-11-17 — sinsan-server NPM 프록시 후단 HTTPS 로그인 보정

- NPM의 관리 콘솔은 Control 8081, API Gateway는 Data 8001로 연결하고 두 도메인에 Let’s Encrypt 인증서를 등록했다.
- 로그인 실패는 Control의 프록시 신뢰 목록이 변경된 NPM 주소를 포함하지 않아 발생했다. 프록시 신뢰 목록을 보정하고 Control만 재기동했다. 이전 Compose는 서버 백업 경로에 보존했다.
- 관리 콘솔과 health는 HTTP 200, 로그인은 2단계 인증 요구(`401 totp_required`), Gateway 모델 목록은 비인증 HTTP 401을 확인했다.

## 2026-12-15 — 운영 Gateway Solar 타임아웃 수정

- 담당 어울(Codex). 배포형 Gateway의 Solar 경로에 요청별 읽기 제한과 경과 시간 상한을 적용하고, 모델 시간 초과 및 호출 한도를 504/429로 분류한다. 실패 이벤트는 본문·키 없이 로그로 남긴다.
- 진단 브랜치의 미병합 커밋은 원격 복구 태그로 보존한 뒤 기존 브랜치를 정리했다. Gateway 단위 테스트 65개와 변경 후 집중 테스트 45개 통과. 실제 모델 호출과 시험 A는 미수행.
- sinsan-server 운영 기준은 Gateway 이미지 13b23da, 단일 서비스 교체 대상은 media-bridge-data. 이전 이미지와 기존 Compose를 복구 기준으로 보존한다.
- 배포 확인: 코드 `521da2f`, 이미지 ID `sha256:c3bb641daa36597165bee244467a493efb8eb6215d7ea54f974532f02eb16ca0`. Gateway healthy, 운영 컨테이너 환경값 55초, 공개 HTTPS `/v1/models`의 비인증 401 확인.
- 롤백: 서버 배포 폴더의 `compose.sinsan.yaml.pre-timeout-521da2f`를 복원하고 기존 이미지 `media-bridge-data:0.1.0-sinsan-13b23da`로 Data 서비스만 다시 시작한다. 실제 약관의 3쪽 재처리는 미검증이다.
- 저장소 통합 전 Gateway 단위 및 MCP 회귀 테스트 105개 통과. PR #17에 운영 배포 근거와 인수 미검증 범위를 기록했다.

## 2026-12-19 — Solar 80초·Gateway 프록시 115초 로컬 인수 후보

- 담당 어울(Codex). Daon2-RAG 인계 수락. 기준 main `52162fb`; 근거는 Daon2-RAG `docs/WORK_STATUS.md`의 2026-12-19 모델 단계 제한시간 분석(커밋 `7926b17a`). 16쪽 요청에서 57.424초 HTTP 504, 동일 시각 Gateway의 `downstream_timeout`/57.141초 로그를 인계받았다. 운영 55초·NPM 90초·Worker 120초는 인계 당시 값이다.
- 변경: `deploy/compose.gateway-timeout.yaml`의 Data 전용 모델 설정 기본값 80초, `deploy/nginx/media-bridge-gateway-timeout.conf`의 해당 공개 Gateway 호스트 전용 115초 지시어, `docs/install/docker-compose.md`의 적용·복귀 절차 및 관련 테스트 2개. Gateway 코드 기본값 30초와 OCR·다른 Provider 설정은 유지한다.
- 검증: 1/100 시간 축척, 실제 Solar 어댑터의 로컬 MockTransport로 55/62초→504, 80/62초→200, 80/86초→504, OCR 16초+모델 76초에 프록시 90초→504 및 115초→200을 확인했다. 프록시 경과 시간은 대역 deadline으로 모사했으며 실제 Nginx 구문 검사는 별도 수행했다. HTTP 연결·쓰기·풀 설정 유지 및 504/429/502 회귀를 포함한 테스트 122개 통과. 첫 회귀 실행은 로컬 소켓 제한으로 120개 통과/1개 연결 실패, 허용된 루프백에서 재실행 성공했다.
- 로컬 Docker Compose 렌더링에서 Data 80초, 복귀 환경변수 55초 및 Control 미적용을 확인했다. 로컬 격리 Nginx 1.27의 두 호스트 구성에서 `nginx -t` 성공. 운영 NPM 전체 생성 설정에서의 구문·유효값 확인은 적용 전 필수 항목이다.
- 판정: 로컬 설정·배포 후보 검증 완료. 운영 적용 승인·실제 모델 호출·운영 Gateway/NPM 재시작·Daon2-RAG Worker 변경·시험 A/B 재실행은 미수행이다. 실제 Solar 응답이 80초 내 완료되는지는 미검증이다. 다음은 신산님 승인 후 해당 두 설정만 반영하고 원래 55/90초 설정 및 이미지 복귀에 필요한 근거를 보존하는 작업이다.

## 2026-12-19 — Solar 80초·Gateway 전용 프록시 115초 운영 반영

- 담당 어울(Codex). 신산님 승인 인계에 따라 후보 `7bdc20f`의 회귀 테스트 122개를 재확인하고 PR #18을 `ca3501d`로 main에 병합했다. 서버에서 해당 main의 Gateway 소스가 운영 이미지 `521da2f`와 동일함을 확인했다.
- sinsan-server의 Data Compose 환경값 55→80초로 변경해 Data 서비스만 재기동했다. 기존 이미지 `media-bridge-data:0.1.0-sinsan-521da2f`의 image ID를 유지했다.
- NPM Proxy Host 25(`media-bridge-gateway.sinsan.kr`)의 비어 있던 Advanced 설정을 `proxy_read_timeout 115s;`로 변경했다. NPM 자체 생성 함수로 생성한 실제 설정은 해당 지시어만 추가됐고 `nginx -t`와 reload가 성공했다. 공통 90초 설정을 유지했다.
- 검증: Data 컨테이너 환경값 80초 및 healthy, 공개 Gateway 모델 목록 비인증 401 및 Control 공개 페이지 200. Control 컨테이너 ID·이미지·시작 시각, 타 Proxy Host 설정 파일 해시와 DB 행 해시 모두 동일하다. 실제 모델 호출 0건.
- 복귀: 서버 `/home/ubuntu/deploy/media-bridge/rollback-timeout-80-ca3501d`에 원래 Compose, Proxy Host 25 생성 설정, 원래 Advanced 값과 수정 시각 및 비교 근거를 보존했다. 복귀 시 해당 호스트만 원래 Advanced/생성 설정 복원 → Nginx 구문 검사·reload → 기존 Compose 복원 및 동일 521da2f Data 이미지 재기동 → 55초/90초·health·HTTPS 확인 순서로 진행한다.
- 판정: 운영 설정·기동 확인 완료. Daon2-RAG Worker 120초 및 ysna는 변경하지 않았다. 원본 16쪽의 실제 재시험과 80초 내 Solar 완료 여부는 해당 Daon2-RAG 담당의 검증 범위다.

### 후속 인계 및 저장소 정리

- 신산님 지시로 Daon2-RAG 담당 세션에 운영 80초/115초 반영 완료와 기존 원본 PDF 16쪽 단일 재시험 1회 수행 요청을 전달했다. 전달 도구 성공 확인. 시험 결과·실제 모델 소요 시간은 현재 미확인이다.
- 로컬 및 원격 main은 `0717e0d`로 일치하며 이번 타임아웃 작업 브랜치와 추가 작업 폴더 정리를 완료했다. 원격 `codex/u12-accounting`은 정리 직전 `52162fb`에서 별도 회계 기능 커밋 `7e5fd74`로 갱신됐다. SHA 조건부 삭제가 거부됐고 고유 변경을 확인하여 보존했다.
- 임시 산출물 재점검 결과 기존 `.pytest_cache`는 Windows 접근 거부로 남았다. 로컬 도구 설정과 개발 의존성은 보존했다. 이 후속 기록은 로컬에 저장했으며 진행 중인 별도 회계 브랜치의 통합·종료 전 추가 작업 브랜치 생성 및 기록의 Git 통합은 보류한다.

### U12 회계 브랜치 정리 조건 확인 (2026-12-19)

- 신산님 지시로 `codex/u12-accounting` 최신 원격 `3b00750`을 조회했다. Eoul-Gateway U12 A안의 Media Bridge 구현으로 tenant/request/attempt별 변환 사용량·비용, 별도 예산과 서명 영수증, 장애/부분 정산 복구, 운영 감사 및 0015~0019 migration을 포함한다.
- 담당 프로젝트 `D:/Project/eoul-gateway/docs/WORK_STATUS.md`의 2026-12-19 U12 장애 정산 복구·운영 후보 빌드 기록은 Bridge 종합 33 PASS 및 후보 이미지 빌드를 증명하지만 A12 실제 연동·정산, 보안 scan·운영 migration/전환 및 사용자 인수는 미완료다. Eoul-Gateway 담당 작업 진행 중, PR 미생성 상태이고 최신 원격에는 고유 커밋이 있다. 이 작업에서는 병합·삭제하지 않았다.
- main 로컬/원격 `0717e0d` 일치, 추가 작업 폴더 0. 정확한 `.pytest_cache`에 대해 일반 및 허용된 외부 실행에서 삭제와 소유권 복구를 시도했으나 Windows access denied 및 비관리자 토큰으로 실패했다. 해당 경로만 잔존하며 관리자 권한으로 삭제 필요하다.
- 다음은 U12 담당이 정확한 후보의 완료·필수 검증·인수 근거를 남기면 현재 main과 충돌 여부를 확인하고 승인 범위대로 PR 병합, 후속 작업현황의 Git 반영, 브랜치 정리 및 로컬/원격 동기화를 진행하는 것이다.

### 2026-12-21 — OmniRoute 경유 생성 옵션 HTTP 400 조사

- 담당 어울(Codex). Eoul-Gateway 담당의 인계로 OmniRoute Messages 경유 Media Bridge 400을 읽기 전용 조사했다. 운영 Gateway 이미지 `3b00750` healthy, 모델 제한 80초. Git main `0717e0d`, 별도 U12 브랜치 `3b00750` 미병합 상태다.
- 운영 설치 코드와 양 Git 기준의 `responses_generation_options`는 `store`, `tools`, `reasoning` 필드를 거부한다. 로컬 합성 fixture에서 기본 허용 필드는 ACCEPTED, `store:false`, `tools:[]`, `reasoning:{effort:"low"}`를 각각 추가하면 REJECTED임을 재현했다. 실제 실패 요청의 업스트림 필드명·유형은 미확인이다.
- OmniRoute 로컬 참고 소스 `20f39008`의 Responses 변환기는 저장 정책에 따라 기본 `store:false`를 삽입하고 도구·추론 옵션도 조건에 따라 전달한다. 해당 소스와 실제 OmniRoute 배포 revision의 일치 여부는 미확인이다.
- 보완 설계: 명시적 저장 금지 요청은 성공/스트림 완료 시 Gateway follow-up 상태 저장을 생략하고 공급자 측 저장 옵션도 지원되는 계약에서 유지해야 한다. 지원되지 않는 도구·추론 의미를 조용히 제거하지 않는다. 실제 필드명·유형과 공급자 계약 확인 후 RED→GREEN 및 회귀 필요.
- U12 미완료 브랜치의 통합·종료 전 별도 브랜치 예외는 신산님이 승인하지 않았다. 독립 수정 브랜치·소스 변경·운영 변경·실모델 호출·재시험은 0건. 원인 후보 확인, 구현 및 실제 연결 검증은 INCOMPLETE.

### 2026-12-21 — U12 브랜치 OmniRoute 저장 옵션 호환 수정

- 담당 어울(Codex). 신산님 지시 및 Eoul-Gateway 담당과의 협의에 따라 기존 `codex/u12-accounting` (`3b00750`) 단독 작성권으로 수정했다. 실제 실패 요청은 payload 캡처가 꺼져 있어 정확한 필드 목록이 미확인이다.
- 변경: `media_bridge/openai_chat.py`, `media_bridge/llm_backends.py`, `media_bridge_gateway/transaction.py`. Responses의 명시적 boolean `store:false`를 허용하고 일반/스트리밍 응답 모두 후속 상태 저장을 생략한다. OpenAI에는 false를 전달하고 Upstage 공식 Solar Pro3/Pro4 표준 채팅 endpoint의 stateless 계약에서는 지원하지 않는 필드를 제출하지 않는다. 미확인 endpoint, contributor 모델, true/잘못된 유형, 도구·중첩 추론 등 미지원 옵션은 거부한다. 공급자 참고: https://console.upstage.ai/docs/capabilities/generate/chat 및 https://console.upstage.ai/api/chat.
- RED: provider 합성 테스트 3건 및 Gateway 상태 테스트 2건 실패 확인. GREEN: 대상 76개 통과. WSL Linux 격리 PostgreSQL에서 전체 716 PASS / 6 SKIP / 0 FAIL, Ruff 전체 통과, mypy 89개 소스 통과. npm 83 PASS / 4 SKIP / 0 FAIL. Windows 실행의 기존 Linux 전용 O_DIRECTORY 실패 3건은 WSL에서 통과했고, 공개 설치 문서의 내부 도메인 노출 검사 및 기존 lint 5건은 보정했다. Linux skip은 별도 설치형 E2E/원격 HTTPS 브라우저 4건과 PowerShell 미설치 2건이다.
- 기준 운영: Data/Control 모두 `3b00750` healthy, Data 80초, Proxy Host 25의 유효 115초와 nginx -t 성공. U12 schema는 기존 운영 배포 상태를 유지한다. 신산님 병합·운영 반영 지시에 따라 Data 소스 변경만 배포할 예정이며 Control, DB, NPM 및 ysna는 변경 대상에서 제외한다.
- 실제 OmniRoute 재시험 및 U12 A12 실제 공급자 정산은 미검증이다. 본 변경에 따른 실모델 호출 0건. 운영 배포 후 Eoul 담당에게 정확한 후보와 실제 연결 재검증 필요 사항을 인계한다.

### 2026-12-21 — U12 및 OmniRoute 호환 수정 운영 반영

- PR #20으로 검증 후보 `56e016a`를 main `2c6694db602ed9681a5066afdae1908d803f2a4c`에 병합했다. 소스 트리 차이 없음과 원격 병합을 확인했다.
- sinsan-server에서 main의 tracked source 아카이브로 Data 이미지 `media-bridge-data:0.1.0-sinsan-2c6694d`를 빌드했다. image ID `sha256:a5093cf16f3dc51c57d7d6a9d24a6f813a60ebd8be271baeb9c613e66534e412`, revision label 일치, 이미지 및 운영 컨테이너 파서 smoke PASS.
- 이전 U12 overlay를 복사한 `u12-candidate-2c6694d/compose.u12-accounting.yaml`에서 Data 이미지 태그 한 항목만 바꿨다. 전체 렌더링의 다른 항목 동일 확인 후 Data만 재기동했다. Data 및 기존 Control healthy, Control ID/이미지/시작시각 일치, Data 80초, 기존 NPM Proxy Host 25의 115초·nginx -t 성공, 공개 Gateway 비인증 401 및 Control 200. DB migration, NPM 재설정 및 ysna 변경 없음.
- 복귀: 서버 `/home/ubuntu/deploy/media-bridge`에서 기존 `compose.sinsan.yaml`와 `u12-candidate-3b00750/compose.u12-accounting.yaml`을 사용해 `docker compose -f compose.sinsan.yaml -f u12-candidate-3b00750/compose.u12-accounting.yaml up -d --no-deps media-bridge-data` 실행 후 health, HTTPS, 80초/115초 확인. 기존 Compose 두 파일의 SHA256이 배포 전후 동일하며 기존 Data 이미지 `3b00750`을 보존했다.
- Eoul-Gateway 담당 세션에 운영 반영, 검증 근거 및 실제 OmniRoute 연결 재시험 요청을 인계했다. 실모델 호출 0건. 실제 연결 400 해소 및 A12 실제 정산은 아직 미검증이다.
- 후속 인계 결과: Eoul-Gateway 담당이 동일 OmniRoute `claude/mbs/uss/solar-pro4` Messages API에 합성 텍스트 1회 실제 호출해 HTTP 200, 예상 확인문구 일치, 모델 `uss/solar-pro4`, stop `end_turn`, 요청 ID `8ba72764-f067-4c75-9ef9-3efcd67b5c56`를 보고했다. 기존 HTTP 400의 정상 추론 해소를 확인했다. input_tokens 132 / output_tokens 0 산정 정확성과 A12 실제 공급자 정산은 별도 미검증이며, Claude Desktop 모델 picker 제한도 남아 있다.

### 2026-12-21 — 구조화 도구 왕복 및 실제 SSE/사용량 호환 후보

- 담당 어울(Codex). Eoul-Gateway 인계로 기존 운영 `2c6694d`의 미지원 계약을 모의 재현했다. 도구/선택 옵션은 400, tool result 유실, SSE는 모델 완료 후 합성 전송 및 usage 누락이었다. Eoul의 Chat wire 계약과 대조해 별도 `codex/structured-tool-stream`에서 개선했다.
- Chat 프로토콜 Provider 경로에서 역할 및 function call/result 보존, 도구 스키마와 선택 및 병렬 옵션 검증, upstream SSE 점진 전달·응답 usage/finish reason 변환, 오류/잘림/취소 시 upstream 종료 및 가짜 성공 종료 방지를 구현했다. 기존 seal·tenant·현재 미디어 변환 및 `store:false` 처리 경계를 유지한다. 기존 별도 text analysis 및 U12 회계 코드/DB는 수정하지 않았다. server-side 상태를 통한 도구 결과 이어붙이기는 지원 범위 밖이며 완전한 클라이언트 history를 요구한다.
- RED: 두 신규 사례 실패 재현. GREEN: 대상 80 PASS, 미디어/tool history 및 기존 tenant/followup 검증 24 PASS. 첫 전체 검증 후 기존 상태 기반 도구 선언 회귀 1건 수정, 최종 WSL Linux 격리 PostgreSQL 전체 722 PASS / 6 SKIP / 0 FAIL, Ruff 및 mypy 90개 소스 통과. 기존 SKIP은 설치형 E2E·원격 브라우저 4건 및 Linux PowerShell 부재 2건이다.
- 공급자 Solar Pro4 공식 문서상 context 512K, 최대 출력 128K, 입력+출력 예약은 context 이내다. 출처 https://console.upstage.ai/docs/models/history 및 https://console.upstage.ai/api/chat. Bridge 실효 토큰 최대치는 미검증이며, 4 MiB 요청 JSON, 현재 TextPart 200,000자, 32개 content parts, 게이트 sanitized text 200,000자, 신규 Chat 응답 8 MiB, 운영 모델 80초/프록시 115초의 제한을 적용한다. 위 공급자 토큰 최대치를 Bridge 한도라고 보고하지 않는다.
- 현재 상태: 로컬 코드 및 대역 검증 완료. 실제 운영 후보 및 실제 호출은 승인 확인 전 미수행이며, Claude Desktop 실제 도구 왕복 및 Eoul usage/정산 검증은 미검증이다.

### 2026-12-21 — 구조화 Chat 운영 적용 및 실제 Solar 종료값 보완

- PR #22에서 검증 후보 `e98b5e8`을 `7ad77c9b0253541806e667538bd14d61a7cae6dd`로 main 병합했다. 동일 소스로 sinsan-server Data 이미지 `media-bridge-data:0.1.0-sinsan-7ad77c9`(sha256:25b3793143bf2627ab2c84661d098260eee911c6cffe0b230b1187dabd603e43)를 빌드했다. 승인 범위 내 Data만 교체 후 healthy, Control 기존 ID/시각·이미지 유지, Gateway 비인증 401/Control 200, 80초 및 NPM 115초, nginx -t, live parser smoke PASS 확인. 기존 U12 및 복귀용 `u12-candidate-2c6694d/compose.u12-accounting.yaml` 및 이미지 보존.
- Eoul 담당 실제 검증에서 텍스트 200, SSE·양수 usage·terminal 200 확인. tool verifier는 upstream HTTP200에도 Bridge 502 `downstream_invalid_response`로 실패하여 두 번째 tool result 요청이 전달되지 않았다. NPM/Bridge 기존 로그에서 upstream 3건 모두 200 확인. 운영 snapshot의 실제 모델은 `solar-pro4`, 추론 설정 provider_default/None.
- 신산님 승인 하에 실제 합성 forced tool 진단 1회 수행(초기 자격 조회 오류는 호출 0건). HTTP200, finish_reason=stop, content=null, tool_calls=list, id/type/function.name/arguments의 문자열 계약 확인, prompt/completion/total 228/10/238. 실제 Solar의 stop+tool_calls 조합을 Bridge가 오류로 분류하는 원인 확인. 입력·응답 본문 및 키 미기록.
- 모의 stop 응답의 JSON/SSE 2개 실패를 재현하고 구조화된 함수 호출이 있으면 정상 tool_calls 종료로 변환하도록 보완했다. 기존 length·실패·취소 계약 유지. 대상 회귀 82 PASS, Linux 전체 724 PASS/6 SKIP/0 FAIL, Ruff/mypy 90개 통과. Eoul 담당과 중복 호출을 방지하며 배포 후 실제 왕복을 재시험한다.

### 2026-12-21 — Solar 도구 왕복 운영 검증 완료

- PR #23으로 검증 후보 `179d2d4`를 main `9033e898952d6708dde5227229cee69e16a0ffa9`에 병합했다. 운영 Data `media-bridge-data:0.1.0-sinsan-9033e89`, image ID `sha256:b71b3e44667ee8951a48739f8de11f948157c7b63c9e717c52040d47492c585c`, revision 일치 및 이미지 smoke PASS. Compose 렌더링에서 Data 이미지 한 항목만 변경했다.
- 배포 확인: Data/Control healthy, Gateway HTTPS 비인증 401, Control HTTPS 200, Data 모델 80초·NPM 해당 Proxy Host 115초, nginx -t 통과. Control 이미지/ID/시작시각 일치, U12 DB·NPM 수정 없음. 이전 `structured-candidate-7ad77c9/compose.u12-accounting.yaml`와 7ad77c9 Data 이미지 보존. 복귀 명령은 서버 배포 폴더에서 `docker compose -f compose.sinsan.yaml -f structured-candidate-7ad77c9/compose.u12-accounting.yaml up -d --no-deps media-bridge-data`이다.
- 05:34 UTC Eoul 실제 재시험에서 도구 호출/결과 처리 두 턴 HTTP 200 통과 보고를 받았다. Data의 Upstage Chat Completions 200 두 건 및 NPM 공개 Gateway 200 두 건을 직접 대조했다. Eoul에서 정책 generation 242 발행과 두 모델 별칭 복구를 보고했다. 앞선 실제 기본 텍스트/SSE/양수 usage/terminal도 통과했다. 실제 추가 중복 호출은 하지 않았다.
- 공급자 도구 호출 왕복과 SSE 호환 개선을 확인했다. 실제 최대 토큰 한도 및 Claude Desktop 모델 선택·실제 대화, U12 별도 정산 검증은 범위/담당별로 미확인이다.

### 2026-12-21 — Claude Desktop 최종 실사용 인수 결과

- Eoul-Gateway 담당 최종 인계: Eoul 자체 추론 라우팅의 403 오류 보정본 `ea011120`을 daon에 배포한 후 동일 Claude Desktop 검수 채팅의 `claude-mb-pro4`에서 정상 확인 문구 표시 및 응답 완료(PASS). Media Bridge 운영 버전은 기존 `9033e898`이다.
- Eoul audit 331, request `bfbd397c-09da-48ae-ba1d-279bbdb7d42a`, 05:45:21 UTC, generation 242, 단일 completed attempt/settled, 공급자 측 측정 input 44,627 / output 43 tokens, Eoul 설정 단가 기준 추정 44,842µ$를 담당자로부터 전달받았다. 실제 공급자 청구액을 독립 대조한 결과는 아니다.
- Eoul tool verifier 두 턴 성공(evidence `ac2ca7d9-93d4-46f3-bb06-7cb5eeb671e9`) 및 실제 stream verifier usage·stop/DONE 성공에 이어 Claude Desktop 실제 대화까지 검증했다. 해당 인수 결과로 앞선 Claude Desktop 실사용 미확인 상태를 해소한다. Bridge 별도 최대 토큰 실효 한도 및 U12 별도 회계 정산 검증은 여전히 미확인이다. 이번 후속 기록 작업에서 모델 호출·운영 변경은 수행하지 않았다.

### 2026-12-21 — 최종 운영 및 저장소 정리

- 담당 어울(Codex). 신산님 지시에 따라 최종 인수 기록 PR #25의 병합 main `7ccd1d3`과 원격 main의 커밋·소스 트리·WORK_STATUS Git 객체 일치, ahead/behind 0/0, 원격 branch main 하나 및 추가 worktree 0개를 확인했다.
- 실제 sinsan-server Data `9033e898` healthy, Control `3b00750` healthy, 모델 80초 및 Gateway NPM 115초를 재확인했다. 운영 소스와 최종 기록용 main의 차이는 문서 기록이다. 앞선 724 PASS/6 SKIP/0 FAIL과 Claude Desktop 실제 응답 PASS를 최종 검증 근거로 유지한다. 신규 공급자 호출 및 운영 변경 0건.
- 이전 테스트 임시 DB/파일 부재 확인, 빈 작업 폴더 및 이번 작업의 이용 중인 컨테이너가 없는 로컬 QA 이미지 정리 완료. 기존 개발환경(.env, .venv, web/node_modules)과 운영 복귀 이미지는 보존했다. 이 기록의 문서 전용 PR 병합 후 해당 branch/worktree를 정리하고 로컬·원격 main 및 clean 상태를 최종 확인한다.

### 2026-12-21 — WSL-server 이전 배포 및 검증 산출물 정리

- 담당 어울(Codex). 신산님 지시에 따라 WSL-server의 이전 `/home/daon/deploy/media-bridge-runtime` 체크아웃(`f61eae6`, 6.3MB)과 Secret 필요성을 확인했다. 해당 Secret 6개 모두 별도 `/home/daon/deploy/media-bridge/deploy/secrets`의 동일 이름 파일과 바이트 동일하며, 이전 체크아웃과 로컬 작업 branch의 커밋은 현재 main 이력에 포함되고 release 태그도 원격에 보존됨을 확인했다. Secret 원문과 해시 값은 출력하지 않았다.
- 두 과거 소스 경로를 참조하는 활성 서비스·Docker mount가 없으며, WSL의 활성 Eoul relay는 별도 `~/.local/bin` 스크립트를 사용하고 설치형 runtime은 중지 상태였다. 현재 sinsan-server Data/Control은 자체 로컬 Secret 및 볼륨을 사용하고 모두 healthy였다.
- 중복 Secret을 포함한 이전 runtime 체크아웃, 별도 과거 소스의 미사용 venv/pytest·mypy·Ruff 캐시, build·egg-info·web/dist·Python 캐시, 해당 작업의 /tmp 전용 QA 경로 5개를 삭제했다. 삭제 디렉터리 50개, 남은 과거 소스 용량 301MB→20MB, Git clean, /tmp 대상 0개 확인.
- 복구를 위해 WSL의 과거 `media-bridge` 소스(`2ddfafaa`, 원격 보존 태그 `archive/gateway-private-http-diagnostics-20261027`), 이전 Secret 6개, .env와 DB·assets·snapshots 볼륨, 설치형 설정 및 활성 Eoul relay를 보존했다. 정리 후 relay active, sinsan-server Data/Control healthy 확인. 별도 지속 데이터 삭제·운영 변경·모델 호출은 수행하지 않았다.

### Vision 429 billing error classification

- 신산님 승인 U08·U12 실제 이미지 검수 지원. Base main 655ac2a, branch codex/vision-credit-failure. 기존 운영 OpenAI Vision `gpt-4o-mini`에 합성 이미지 진단 1회에서 HTTP429/insufficient_quota/credit_balance_exhausted 및 usage 미보고를 확인하였다. OpenAI 공식 error-code 문서의 신용 잔액 소진과 일치한다. `_failure_code`가 모든 429를 rate_limit으로 축약하던 현상을 mock RED 2건으로 확인하고, Vision 응답에서 공식 과금/사용 한도 코드만 allowlist로 구분했다. 공급자 원문·임의 코드·키는 저장하지 않으며 unknown usage의 HOLD 동작을 유지한다. Windows 집중88 PASS, Ruff·mypy PASS. 운영 대체 자격 및 기존 보류액 확정 근거는 사용자 결정 대기. 기존 모델 호출 무조건 재시도 없이 유지, main 병합하지 않음.

### 2026-12-22 — U08·U12 인수 및 재개

- 재개 요약: 어울(Codex), 신산님 최신 지시로 기존 `a061799` 경로 수정 후보를 인수한다. 전체 회귀 검증 후 main 병합 및 sinsan-server Data 배포, 기존 Control DB의 현재 Document Parse 단독 설정을 서명 snapshot으로 재발행한다. OpenAI Vision 재등록·재호출 금지. 원본 서명 영수증을 보존하는 HOLD 보정 계약을 구현·검증하며, 승인된 두 건 이외 운영 원장 임의 변경은 금지한다.
- 검증 근거: 기존 main/원격 `655ac2a`, 후보/원격 `a061799` 일치, 후보 tracked clean. 운영 Data `9033e89` 및 Control `3b00750` healthy. snapshot 11은 Vision+OCR, 실제 DB는 OCR 단독이며 두 body의 변경 항목은 providers/routing_profiles다. Vision HOLD 2건 각 19,815µ$ 및 서명 HOLD 확인. 기존 WORK_STATUS 132360 bytes, SHA256 A3F741AA8EB0DB9454B3D0C7DFA04755C7126F295709B3578AAB394E0CE246FC. 별도 DEVELOPMENT_ENVIRONMENT.md는 없음. 기존 운영 복귀 기록과 실제 Compose를 대조한다.
- 후보 재검증: WSL Linux 격리 PostgreSQL 전체 730 PASS/6 SKIP/0 FAIL, Ruff 및 mypy 90개 파일 통과. 별도 설치형 E2E/브라우저와 Linux PowerShell 테스트는 미수행. 사용자 직접 지시의 배포 범위는 Data와 snapshot 재발행이다. 실제 이미지 호출은 Eoul 최종 검수 범위다.

### 2026-12-22 — U08·U12 OCR 전용 운영 반영 및 보정 계약 진행

- 담당 어울(Codex). PR #28 main 병합 SHA 9f4de3fdb824c6c6292894c69e9e95f475848e59. sinsan-server Data 이미지 9f4de3f, Control 이미지 3b00750 모두 healthy. Compose 렌더링 비교 결과 Data 이미지 1항목만 변경됐다. 운영 모델 제한시간 80초, gateway 비인증 모델 조회 401, Control 200 확인.
- 기존 Control 구성의 변경 항목 providers/routing_profiles를 검증하고 정상 서명 발행·감사 서비스로 snapshot 12를 발행했다. 활성 분석 경로 1개는 Upstage Document Parse 단독이며 운영 Data에서 snapshot=12, analysis=document를 확인했다. 문서 단독 선택에서 OCR 이후 Vision 호출을 건너뛰고 견적 및 정산 대상 단계 역시 OCR 단독이다. 실제 이미지 왕복은 Eoul 인수 검증 범위다. 신규 OpenAI Vision 등록·호출 0건.
- 기존 후보 branch/worktree 제거 및 Windows main을 origin/main에 fast-forward한 후 codex/vision-hold-correction 격리 worktree를 생성했다. 운영 원본 signed receipt 두 건과 현재 Vision HOLD 각 19,815µ$, HTTP 429, OUTCOME_UNKNOWN, usage UNKNOWN, 미계측/미캡처 및 원장 RESERVE+HOLD만 존재 조건을 읽기 전용으로 확인했다. 사용자 확인 청구액 0을 보정 근거로 사용한다.
- 보정 설계: 기존 accounting/v1 Ed25519 envelope와 trust를 재사용하는 kind=correction, 원본 전체 signed envelope SHA256 receipt_digest 및 receipt/tenant/request/allocation/attempt 바인딩, 기존 보류액·해제액 동일, provider_billed_micros=0, reason=user_confirmed_zero_charge. 운영자 전용 실행 경로, 예산·claim·attempt lock과 고유 attempt로 동일 보정을 한 번만 반영하고 기존 영수증·HOLD와 provider usage는 보존한다. 별도 0020 테이블·RELEASE 전표·현재 allocation/budget projection만 트랜잭션 반영, 비어 있지 않은 보정 테이블의 downgrade 차단. MCP get_accounting_corrections는 accounting:invoke의 tenant-scoped 조회만 허용한다.
- Eoul 담당 세션에 경로 배포·snapshot 및 보정 계약/검증 의존성을 전달했다. Eoul 측 동일 원본 서명·바인딩·금액 및 중복 검증 후 별도 release 전표 필요. 운영 보정 테이블 migration, Control/Data 호환 배포 및 정확히 두 건의 실제 release는 별도 운영 승인 및 Eoul 계약 검증 확인 전까지 보류한다. 원본 운영 원장 변경 0건.
- 보정 집중 시험 20 PASS(초기 구현), Ruff 전체 PASS 및 WSL 서버 mypy 127개 파일 PASS. Windows 개인형 패키지까지 WSL에서 mypy 시 플랫폼 종속 기존 오류 4건으로 실패하여 서버 패키지 범위를 재검사했다. 추가 바인딩·downgrade 보존 조건 및 전체 테스트 중이며 최종 결과 후 보완 기록한다.
- 보정 후보 전체 WSL pytest 731 PASS/6 SKIP/0 FAIL. 이후 서명 원본 추가 바인딩 확인 및 실제 보정 존재 시 downgrade 차단을 강화하고 영향 범위 재검증 22 PASS, Ruff 전체 PASS, 프로젝트 지정 mypy 91개 파일 PASS. 기존 Windows 개인형 플랫폼 종속 검사는 운영 서버 변경 범위와 무관하며 WSL에서 UNVERIFIED. 운영 migration·배포·원장 보정은 승인 및 Eoul 대응 확인 대기.
- Eoul 담당 세션의 회신 확인. Eoul 측 서명 보정 검증·원장 release·중복 방지 기능 미구현 상태다. 따라서 두 시스템 간 실제 정산 보정 및 Claude Desktop 최종 왕복은 INCOMPLETE. 후보 75d9952 및 PR #29(draft)로 원격 복구 지점을 확보했다. 운영 변경 승인과 Eoul 계약 구현 후 통합 검증한다.
- MCP 공개 조회 도구의 JSON-RPC 모의 경로를 기존 document/generic 두 프로필에서 추가 검증 2 PASS 및 Ruff PASS. 실제 보정 조회 통합은 운영 적용 전이므로 미검증.

### 2026-12-22 — 서명 보정 운영 적용 확정

- 담당 어울(Codex). 신산님 승인으로 보정 후보 d28fbfb 재검증 완료: 전체 pytest 731 PASS/6 SKIP/0 FAIL, Ruff PASS, 지정 mypy 91 PASS, Control web typecheck/build PASS. PR #29 main 병합 0666bdc76c67f644a7fe40b9c379391c1bc89e33, candidate와 merged-main Git tree 동일. Windows main/원격 동기화 및 보정 branch/worktree 정리 완료.
- sinsan-server shared-db의 media_bridge DB만 적용 전 pg_dump custom 백업(197554 bytes), pg_restore 목록 구문 검사 PASS. 백업 경로 backups/media_bridge-pre-0020-20261222T032519Z.dump. 기존 Control/Data 이미지 및 compose overlay 복귀 자료 보존.
- Compose 렌더링 구성 대조에서 Control 및 Data image 두 항목만 변경. Control 정상 startup migration으로 schema 0020_vision_hold_corrections 적용 후 빈 보정 테이블 확인, Data도 0666bdc 교체 완료. Control/Data healthy, 실제 revision label 동일. 운영 snapshot 12 document, 모델 80초, NPM Gateway 115초, 비인증 Gateway 401, Control 200 확인. OpenAI Vision 등록·호출 0건.
- 신산님이 확인한 공급자 청구액 0을 근거로 기존 두 signed Vision HOLD에 운영자 서명 보정 함수로 각 19,815µ$를 적용했다. correction_id 4ce5be5aaba14857b6cc93fae155a302 및 7798e0e1a00e47d5861ee18d97254943, 합계 39,630µ$. 기존 원본 서명 및 envelope digest 불변, 사용량 UNKNOWN 유지, allocation RELEASED·retained 0·provider_billed 0·calculated None, 기존 OCR 지출 불변, RESERVE/HOLD/RELEASE 전표, 중복 실행 시 동일 보정 반환 확인. 보정 2건만 발행. 원장 직접 SQL 수정 및 공급자 호출 없음. 발행 후 보정 테이블 downgrade 금지.
- Eoul-Gateway 담당이 Claude Code임을 신산님이 직접 정정했고 전달은 신산님이 맡으셨다. 보정 계약과 Eoul에서 할 원본 영수증 검증·별도 전표·중복 방지·두 건 release·이미지 왕복 1회 및 감사 검증 요청, 보정 발행 완료 식별자와 운영 SHA를 신산님에게 전달했다. 기존 Codex Eoul 세션에는 신산님의 대기 지시를 확인했고 추가 지시하지 않았다. Media Bridge 운영 반영 PASS, Eoul 운영 보정 및 실제 Claude Desktop 이미지 왕복/정산/감사는 담당 결과 회신 전 UNVERIFIED/INCOMPLETE.

### 2026-12-22 — WSL QA 및 일시 검증 자원 정리

- 신산님 지시에 따라 WSL-server(SINSAN)의 기존 3개 QA 산출물(media-bridge-document-4c96848-qa, media-bridge-document-a061799-qa, media-bridge-vision-1450444-qa), 이번 U08·U12의 /tmp 전용 mypy·pytest·venv 3개를 삭제했다. 디렉터리 합계 약 540 MiB. Git metadata 및 활성 mount/process 부재 확인. 격리 PostgreSQL 컨테이너 mb-u08-u12-resume-pg 및 전용 익명 volume 제거 확인. Windows 전송 임시 tar 2개 삭제.
- 정리 후 WSL QA 디렉터리 0개, 이번 테스트 임시 디렉터리 0개, 기존 배포 소스 및 Eoul relay active, sinsan-server 운영 Control/Data healthy. 운영 DB와 복구 백업 보존. 향후 검증 종료 시 생성한 일시 실행 자원 및 QA 산출물 제거 여부까지 확인한다.

### 2026-12-22 — sinsan-server Media Bridge 이전 이미지·배포 산출물 정리

- 담당 어울(Codex). 신산님 지시로 sinsan-server Media Bridge 17개 이미지 및 배포 디렉터리 조사. origin/main에 포함된 이전 revision, 정확한 image ID/동일 저장소 digest 별칭, 전체 running/stopped container 참조 부재를 확인하여 구버전 이미지 13개 삭제했다. 현재 Control/Data 0666bdc와 직전 복구 이미지(Control 3b00750, Data 9f4de3f) 총 4개 보존. 보정 이후 schema 0020에서 과거 Control을 직접 재시작하는 복구는 호환성 검토 필요하며 발행된 보정 테이블 downgrade 금지.
- 미참조 후보 디렉터리 6개, 전송 tar 5개, 현재/복귀/회계 디렉터리 내부 재현 가능한 소스·빌드 항목 50개 및 /tmp 빌드 로그 2개 삭제. 현재 Compose overlay와 직전 overlay, 기존 rollback 구성, 운영 Data에서 직접 참조하는 u12-candidate-3b00750/accounting(키 원문 미열람), 이전 DB 백업 및 최신 schema 적용 전 백업 보존. 배포 경로의 임시 tar/build.log 0개. 디스크 사용량 표시 68G→65G, 여유 29G→33G(반올림).
- 정리 후 두 Compose의 이미지 해석, Control/Data healthy, snapshot 12 document, schema 0020 및 서명 보정 2건, timeout 80/115초, Control 200 및 비인증 Gateway 401 재확인. 최신 DB 백업 pg_restore 목록 검증 PASS. 운영 변경·재시작·공급자 호출 0건. 타 프로젝트 이미지/볼륨 제외.

### 2026-12-22 — ysna-server 이전 Media Bridge 산출물 정리

- 담당 어울(Codex). 신산님 지시로 ysna-server(ubuntu)에 남은 구배포 확인. Media Bridge 명명 Docker 이미지 및 컨테이너 0개, 별도 배포 체크아웃 없음. 설치형 런타임 구버전 runtime-bfb6dc7, runtime-69f7f84, runtime-32d5b91, runtime-556f538 4개 및 이전 QA의 test.png 삭제. 현재 런처/설정/서비스/프로세스/mount 참조 부재와 credential·지속 데이터 부재를 확인했다. 설치 디렉터리 457M→108M(약 349MiB 정리); 설치형 package 0.1.13 및 검증된 runtime, 설정, 자산, Secret 보존.
- media-bridge_secret_runtime(36K, 기존 서명·공급자·DB Secret) 및 media-bridge_snapshots(8K, 이전 서명 snapshot) 볼륨은 복구 자료로 보존했다. proxy 이전 설정, Codex 대화/세션, Eoul 관련 구성 및 solar-error-analyzer의 dirty worktree는 각각 복구 또는 별도 작업 자료로 보존했다. 기존 설치형 실행 및 relay는 비활성 상태 확인. ysna shared-db/NPM running, sinsan 운영 Data/Control healthy 재확인. 운영 배포·재기동·DB·원장 변경 없음.

### 2026-12-22 — ysna-server 미사용 설치형 런타임 및 잔존 볼륨 제거

- 담당 어울(Codex). 신산님이 ysna-server에서 Media Bridge 미사용 확정 및 필요성 확인 후 전량 삭제 지시. 설치 서비스 enabled=false, Eoul relay inactive/disabled, 관련 실행·포트·컨테이너/mount 참조 0, local assets 파일 0, shared-db 내 media_bridge 이름의 DB 없음 확인. 과거 ysna active snapshot 3의 ID가 이관된 sinsan 운영 DB에 동일하게 존재함을 확인. sinsan Control/Data 0666bdc healthy, snapshot 12 및 보정 schema 0020/2건 독립 운영 상태 확인.
- npm 전역 설치 @cyhuh/media-bridge 0.1.13 제거, 런처 및 ~/.media-bridge 설치 디렉터리(108M, 비활성 설정·Secret 포함) 제거, 미사용 Docker 볼륨 media-bridge_secret_runtime 및 media-bridge_snapshots 삭제. 재검사 결과 설치 경로·이름 관련 Docker 이미지/컨테이너/볼륨 0개. Eoul 소유 비활성 relay 및 타 프로젝트 구성·이력 보존. Secret 원문·해시 값 미출력.
- ysna shared-db/NPM running, sinsan Control/Data healthy, 역사 snapshot 3 및 보정 2건 보존, 공개 Control 200/비인증 Gateway 401 확인. 운영 DB/설정·재시작·공급자 호출 0건.

### 2026-12-22 — WSL-server 설치형 런타임·Docker 복구 의존성 확인

- 담당 어울(Codex). 신산님 지시로 WSL-server(SINSAN, daon)의 설치형 runtime 및 Secret·Docker 볼륨 필요성 조사. 현재 설치형 Media Bridge 실행 프로세스가 127.0.0.1:8642에서 응답 200, 활성 Eoul relay의 172.17.0.1:8642가 해당 설치형 runtime으로 연결되고 200 응답하는 것을 확인. service.json의 enabled=false와 별개로 실제 프로세스가 존재한다. 현재 설치형 패키지 0.1.13, 설정, Secret 및 직전 runtime.previous(79M) 보존.
- 신산님이 기존 WSL 배포형 주소 http://172.27.253.53:18642 를 사용한다고 정정했다. 기존 기록상 Docker Control의 18642→8081 매핑이며 현재 포트 리스너·Media Bridge 컨테이너·이미지가 없어 HTTP 연결 불가 상태다. WSL의 과거 Docker snapshot 1은 sinsan 운영 DB에서 동일 ID 부재 확인. 따라서 WSL 별도 DB 볼륨(64M, PG18), snapshot 및 assets 볼륨, 과거 checkout 2ddfafaa와 .env·Secret 6개를 18642 복구 의존성으로 보존한다. 복구 필요 상태는 사용자에게 보고했으며 재배포나 DB migration은 이번 정리 범위에서 수행하지 않았다.
- 미사용이고 활성 실행·mount·설정 참조가 없는 2026-09-06의 오래된 설치형 백업 runtime/bin.backup-before-0.1.15(108M)를 삭제했다. 설치 디렉터리 295M→187M. 삭제 후 8642 및 relay HTTP 200, relay active, 3개 별도 Docker 볼륨 보존 확인. 키 원문·해시 값 출력 및 운영 재시작/DB 변경 0건.

### 2026-12-22 — WSL 배포형 Media Bridge 18642 폐기

- 담당 어울(Codex). 신산님이 18642 복구를 취소한 뒤 해당 배포형이 필요 없다고 확정했다. 이전 복구 보존 판정을 최신 직접 지시에 따라 변경한다. WSL-server(SINSAN, daon)의 미사용 checkout 2ddfafaa는 clean이며 원격 보존 tag archive/gateway-private-http-diagnostics-20261027로 소스 이력 확보. 실제 컨테이너·mount·실행·서비스 참조 부재 확인.
- 기존 배포 경로 /home/daon/deploy/media-bridge(20M, .env와 과거 Secret 6개 포함) 및 Docker 볼륨 media-bridge_assets, media-bridge_database(64M, 별도 PG18), media-bridge_snapshots(8K)를 삭제했다. 배포형 고유 데이터는 폐기 대상이며 sinsan DB를 변경하지 않았다. 삭제 후 WSL Media Bridge 관련 Docker 이미지/컨테이너/볼륨 0개 확인. 설치형 8642 및 해당 Secret과 직전 복귀 런타임은 계속 사용되므로 보존했다. 설치형 127.0.0.1:8642 및 relay 172.17.0.1:8642 HTTP 200, relay active 확인. 신규 모델 호출·서비스 재시작·타 프로젝트 변경 없음.

### 2026-12-22 — Vision HOLD 보정 두 건 Eoul 전달 및 적용 회신

- 재개 요약: 담당 어울(Claude Code). 보정 두 건의 Eoul 적용은 Eoul 담당 회신 기준 완료. 다음 작업은 Claude Desktop 합성 이미지 왕복 1회(Document Parse → Solar)와 정산·감사 검수이며, 새 tenant 자격 발급은 신산님 별도 승인 대상이다. 등록된 Eoul ticket 공개키와 짝이 맞는 서명키 확보 및 새 tenant 예산도 필요하다.
- 기존 tenant 자격 재발급은 하지 않았다. Gateway tenant가 `client-<selector>`로 정해지고 발급 API가 selector를 받지 않아 새 자격은 새 tenant가 된다. 또한 /mcp/v2는 mcp:invoke와 accounting:invoke가 모두 필요하며 조회 전용 scope는 없다.
- 신산님 승인으로 서명 envelope 파일 전달 방식을 사용했다. 운영 DB 읽기 전용 트랜잭션으로 영수증 2건·보정 2건을 추출하고 receipt_digest, tenant·receipt·request·allocation·attempt 바인딩, 보류액=해제액 19,815µ$, provider_billed 0을 확인했다. daon-server `/home/ubuntu/deploy/eoul-gateway/final-candidate-b62e452a/u12-correction-input/`에 JSON 2개를 전달(폴더 700, 파일 600)하고 송수신 SHA-256 일치를 확인했다. 비밀키·자격은 전달하지 않았다.
- Eoul 담당 회신: daon의 기존 Bridge 공개키로 서명 4개 검증 PASS, 배포본 b62e452a로 별도 RELEASE 2건 합계 39,630µ$ 기록(2026-12-22 06:22:38Z), 원본 HOLD 영수증 불변, 감사 조회 보류 0·해제 19,815µ$·OCR 5,000µ$ 유지. Media Bridge 측에서 Eoul 원장을 독립 대조하지 않았고, Eoul 콘솔 화면은 열어 확인하지 않았다고 회신받았다.
- Media Bridge 코드·운영 설정·DB 변경, 재시작, 공급자 호출 0건. 전달 파일은 daon에 남아 있다.
- 검증 근거: 추가 직전 WORK_STATUS 147572 bytes, SHA256 AAE9F805FF8D7F17E6D38047D27D7747E507055999A8A3B6B4D1805B0C3E48B3. main afa938c, 운영 Control/Data 0666bdc healthy.

### 2026-12-22 — U08·U12 이미지 왕복 및 공동 정산 1회 대조

- 재개 요약: 담당 어울(Claude Code). 시험용 Eoul 키로 보낸 Messages 이미지 1회의 변환·정산은 양측 대조 PASS. 실제 Claude Desktop 화면에서의 이미지 왕복은 미검증이다. 다음 작업은 상시 사용 설정(예산 한도, 단가 기간·실제 가격 확인, Eoul Solar vision 증거 갱신 방식) 결정과 Desktop 화면 검수이며, 예산·단가 변경은 신산님 승인 대상이다.
- 신산님 승인 및 수행: 신산님이 관리 화면에서 접근 키 eoul-u12-image-20261222(selector fGz19V6WBQ9dosxf, mcp:invoke+accounting:invoke, 자동 만료 없음)를 발급하고 snapshot 13(07:07:18Z)을 발행했다. 12와의 차이는 data_plane_auth뿐이다. 이미 폐기된 옛 키 3개는 신산님이 목록에서 삭제했다. 운영 DB에 tenant client-fGz19V6WBQ9dosxf 예산 5,000µ$ 1행과 Document Parse 단가 eoul-u12-image-20261222-ocr(1페이지 5,000µ$, 2026-12-23 07:06:06Z 만료) 1행을 추가했다. 단가는 이전 QA 값이며 Upstage 현재 가격은 미확인이다.
- Bridge 직접 대조(07:30:15Z~07:30:17Z): OCR attempt 2→3(CONFIRMED_SUCCESS), VISION 2 유지, Upstage document-digitization HTTP 200 1건, MCP 호출 4건 모두 200. 영수증 PREPARED, policy 13, calculated 5,000·retained 0, request_digest cde3a6f6. 영수증 envelope SHA-256 5273ac48이 Eoul 보관값과 일치. tenant 예산 spent 5,000·held 0.
- Eoul 회신(독립 대조 아님): 감사 bb7e2e31, HTTP 200 정상 종료, SETTLED, Bridge 5,000µ$·Solar 207µ$, 응답에 이미지 문구 포함(숫자 1개는 미확인). 별도로 Solar vision 증거 갱신에 유료 호출 1회 사용, 만료 2026-12-23 07:13:22Z. 시험용 Eoul 키 폐기.
- 현재 제약: 신산님 결정으로 Eoul 기본 정책(generation 256)에 이 자격의 mediaBridge 연결이 고정됐으므로 접근 키를 폐기하지 않는다. 예산이 모두 소진돼 추가 이미지 변환은 견적 단계에서 거절된다. 예산은 누적 한도이며 자동 초기화되지 않는다.
- Control/Data 0666bdc healthy, 코드·이미지 변경 및 재시작 0건.
- 검증 근거: 추가 직전 WORK_STATUS 149597 bytes, SHA256 74DE2EB404BB3D0DCE4ADCBE7C54646C0DB0F1799F55AD92649215895A34EBC8.

### 2026-12-22 — 이미지 변환 예산 무제한 및 연속 단가 적용

- 재개 요약: 담당 어울(Claude Code). 신산님 결정: 예산은 정할 수 있으나 기본값은 무제한이며 금액과 기한 모두 미지정이 default다. 운영 데이터는 사실상 무제한으로 적용했다. 다음 작업은 이 기본값의 코드·schema 반영 여부 결정(신산님 승인 대상)이다.
- 운영 DB 적용(신산님 지시, 단일 트랜잭션): tenant client-fGz19V6WBQ9dosxf limit_micros 5,000 → 9,007,199,254,740,991. Document Parse 단가 2행 추가: 2026-12-23 07:06:06Z~2027-02-16 00:00Z 1페이지 5,000µ$, 이후 1페이지 10,000µ$(valid_until 9999-01-01). 기존 행과 겹침 없음 확인. 적용 후 새 이미지 변환 호출로는 검증하지 않았다.
- 현재 제약: schema의 limit_micros와 valid_until이 NOT NULL이라 '미지정'을 표현할 수 없어 큰 값과 먼 날짜로 대신했다. 예산 행이나 유효 단가가 없는 tenant는 공동 정산 견적이 거절되므로 무제한 default는 아직 코드에 반영되지 않았다(accounted_v2.py quote/_claim, provider_accounting.py start).
- 가격 근거: https://www.upstage.ai/pricing/api 표준 1페이지 0.01달러(부가세 10% 별도). 2026-11-16~2027-02-16 0.005 표시는 설명이 없어 할인으로 추정했으며 실제 청구서 대조는 미수행.
- Eoul 회신 제한(코드 확인, 실제 시험 아님): 앞 메시지에 이미지가 남은 대화는 거절되고, Solar vision 증거는 24시간마다 수동 갱신이 필요하다. 견적 거절이나 증거 만료는 텍스트 요청에 영향이 없다. 실제 Claude Desktop 화면 검수는 미검증.
- 복구: 한도는 limit_micros를 원하는 값으로 갱신하면 되고, 추가한 단가는 version upstage-document-parse-standard-to-20270216 / upstage-document-parse-standard-from-20270216으로 식별한다.
- 검증 근거: 추가 직전 WORK_STATUS 151928 bytes, SHA256 47EE91F625909C9BFAAE1BB482FED2906BD39880C915352CCE87894FFCA77B97.

### 2026-12-22 — 예산·단가 무제한 기본값 코드 반영 (미커밋·미배포)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시로 금액·기한 미지정을 무제한으로 처리하도록 구현하고 시험을 마쳤다. 작업 branch claude/budget-default-unlimited(기준 afa938c), 아직 커밋하지 않았다. 다음 작업은 PR·병합과 운영 배포(신산님 승인 대상)다.
- 변경: migration 0021_unlimited_budget_default로 bridge_tenant_budgets.limit_micros와 bridge_price_rules.valid_until을 NULL 허용으로 바꿨다. NULL은 각각 무제한과 종료일 없음이다. 한도를 정한 tenant의 초과 거절과 blocked 거절은 유지한다.
- 새 연결: 예산 행이 없는 tenant도 견적을 받으며, 첫 유효 서명 ticket 접수 때 ticket의 organization/project에 묶인 무제한 행을 자동 등록한다. 이후 다른 organization/project의 ticket은 거절한다. 견적만으로는 등록하지 않는다. 단가 행은 비용 기록에 필요하므로 여전히 필수다.
- 검증: 구현 전 14 FAIL 확인 후 구현. 전체 pytest 742 PASS/6 SKIP/0 FAIL(WSL Python 3.12, 격리 PostgreSQL 16), Ruff PASS, 지정 mypy 91 PASS. SKIP은 packaging E2E 4건과 PowerShell 미설치 2건이다. 운영 DB 앱 역할의 INSERT 권한은 읽기 조회로 확인했다.
- 배포 주의: 운영 schema는 0020이며 배포 때 백업 후 0021 적용이 필요하다. 이전 Control 이미지는 0020을 요구하므로 되돌리려면 schema downgrade가 필요하고, NULL 값이 있으면 downgrade가 중단되므로 먼저 명시 값을 넣어야 한다. 운영의 기존 큰 한도 값과 9999년 종료일은 새 코드에서도 그대로 동작한다.
- 검증 근거: 추가 직전 WORK_STATUS 153989 bytes, SHA256 C931BE51D261ADF246BE84BA8F76570F85576EBBDF3F55FE7B932CB6D4310C2C.

### 2026-12-22 — 무제한 기본값 main 병합 및 운영 배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 PR #37을 main 773a7a3으로 병합하고 sinsan-server Control/Data를 교체했다. 남은 작업은 실제 Claude Desktop 화면의 이미지 검수와 Eoul의 이미지 대화 이력 거절·Solar vision 증거 갱신 수정(Eoul 담당)이다.
- 배포: 병합 main 소스로 이미지 0.1.0-sinsan-773a7a3을 빌드(Control a531830c26a1, Data 12a1e5397606). Compose 렌더링 차이는 두 image 항목뿐. Control startup migration으로 schema 0021_unlimited_budget_default 적용 후 Data 교체. 두 서비스 healthy, 재시작 0, revision label 773a7a3.
- 데이터 보존: 배포 전후 예산 3행·단가 9행의 내용 해시와 attempt 5·접수 3·보정 2건 일치, 진행 중 attempt 0.
- 외부 확인: Control 200, Gateway 비인증 /mcp/v2 및 /v1/responses 401, 모델 80초, Gateway proxy 115초. 배포 후 유료 공급자 호출은 하지 않아 실제 이미지 변환과 새 tenant 자동 등록은 운영에서 미검증이다.
- 백업: backups/media_bridge-pre-0021-20261222T083730Z.dump, 208,395 bytes, SHA256 b5aad9c5e3ce6be10cc4436fa9a0eec49062979b403fea68bf8709dd914278b3, pg_restore 목록 검사 PASS.
- 복귀: 새 Control 이미지로 schema를 0020으로 downgrade한 뒤 기존 hold-correction-candidate-d28fbfb/compose.u12-accounting.yaml(이미지 0666bdc)로 Control/Data를 기동한다. limit_micros나 valid_until이 NULL인 행이 있으면 먼저 명시 값을 넣어야 한다. 현재 overlay는 unlimited-budget-773a7a3/compose.u12-accounting.yaml이다.
- 발견 사항(이번 변경과 무관, 미수정): Control 주소의 정의되지 않은 경로에 POST하면 정적 파일 처리의 405가 처리되지 않아 500을 반환한다. 해당 코드 media_bridge_control/static.py는 이번에 변경하지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 155864 bytes, SHA256 0F2BED04548AA3CBAC0D74A73BC0FA22B819048D614E68D3F641A77955ABE6F1.

### 2026-12-22 — interop v2 이미지 형식·장수·크기 제한 해제 (미배포)

- 재개 요약: 담당 어울(Claude Code). 신산님 "제한 해제 진행" 지시로 구현과 시험을 마쳤다. 작업 branch claude/lift-image-input-limits(기준 4798012). 다음 작업은 PR·병합과 운영 배포(신산님 승인 대상)이며 DB schema 변경은 없다.
- 입력: PNG 1장·2 MiB → PNG·JPEG·WebP·GIF(첫 장면을 PNG로 변환), 이미지당 32 MiB, 요청 본문 48 MiB, 1억 화소. 요청의 max_asset_bytes와 max_assets가 더 작으면 그 값을 따른다. 같은 상한을 /mcp, /assets, /v1/responses에도 적용했다. 설치형 media_bridge_local은 변경하지 않았다.
- 여러 장: 메시지의 U+FFFC 개수가 이미지 수와 같으면 이전 메시지까지 제자리에 변환 글자를 넣고, 다르면 마지막 user 메시지 뒤에 붙인다. 모든 이미지를 먼저 검사한 뒤 순서대로 변환하며 하나라도 실패하면 전체를 중단한다. 그 전에 끝난 변환의 비용은 정산에 남는다.
- 공동 정산: 이미지가 2장 이상일 때만 binding에 asset_count를 추가하고 asset_digest는 이미지 SHA-256 목록의 digest다. 견적·attempt는 이미지마다 반복하며 견적 순서대로 한 번씩만 쓴다. 1장의 binding은 기존과 같다.
- 계약: schema_digest ed8833c9 → 65c14b1d. Eoul 소스(6cbbc63f)는 협상 때 받은 값을 쓰는 것을 읽어 확인했다. Eoul은 현재 PNG 1장·2 MiB만 보내며 확장 사용 여부는 미정이다.
- 유지되는 제한: 글자가 없는 이미지는 실패, PDF·음성·영상은 이 경로에서 변환하지 않음, ticket 60초 안에 각 변환을 시작해야 함.
- 근거: Upstage 공식 문서 https://console.upstage.ai/docs/capabilities/parse/input-requirements 기준 동기 API는 JPEG·PNG·WebP 지원, 100MB, 2억 화소. GIF는 목록에 없다.
- 검증: 구현 전 10 FAIL 확인 후 구현. 전체 pytest 754 PASS/6 SKIP/0 FAIL, Ruff PASS, mypy 91 PASS. 31 MiB 이미지 1장 처리 시 메모리 최대 511MB(시험 클라이언트 포함, 시작 108MB). 실제 Upstage 호출은 하지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 157919 bytes, SHA256 34EDD981152AC97B91C4C915D3505D727D27B5ADF2D480F5CD76E35A73712506.

### 2026-12-22 — interop v2 이미지 제한 해제 운영 배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 PR #39를 main 929a786으로 병합하고 sinsan-server Control/Data를 교체했다(완료 09:07:20Z). 남은 작업은 Eoul을 거친 실제 이미지 변환·정산 대조와 Claude Desktop 화면 검수이며, Eoul이 새 범위를 보낼지는 신산님 결정이다.
- 배포: 병합 main 소스로 이미지 0.1.0-sinsan-929a786을 빌드(Control c19b0f15bc86, Data 06f30b456f6e). Compose 차이는 두 image 항목뿐이고 schema는 0021 그대로다. 두 서비스 healthy, 재시작 0, revision label 929a786.
- 데이터 보존: 배포 전후 예산 3행·단가 9행 해시, attempt 5·접수 3·보정 2건 일치, 진행 중 attempt 0. DB 변경이 없어 새 백업은 만들지 않았다.
- 외부 확인: Control 200, Gateway 비인증 401. 47 MB 요청이 프록시를 통과해 Gateway의 401을 받았다(413 아님). 운영 컨테이너에서 PNG·JPEG·WebP·GIF 판독과 schema_digest 65c14b1d를 확인했다. 인증된 요청과 유료 공급자 호출은 하지 않아 실제 변환과 여러 장 정산은 운영에서 미검증이다.
- 복귀: compose.sinsan.yaml과 unlimited-budget-773a7a3/compose.u12-accounting.yaml(이미지 773a7a3)로 Control/Data를 기동한다. schema 변경은 필요 없다. 현재 overlay는 image-limits-929a786/compose.u12-accounting.yaml이다.
- 검증 근거: 추가 직전 WORK_STATUS 160245 bytes, SHA256 0B74FA0033DA25938C5686A510D298AF3DDCB38919808CB290C4A9242C7FD65B.

### 2026-12-22 — 관리 화면 405 응답 수정 배포, 사진·음성 변환 제안

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 PR #41을 main 0f93870으로 병합하고 Control만 교체했다(확인 10:33:48Z). 다음 작업은 Eoul 4단계의 2장 시험 binding 대조(우선)이며, 사진·음성 변환은 신산님 결정 대기다.
- 수정: 화면 주소에 POST·PUT·PATCH·DELETE·OPTIONS를 보내면 500이 나던 문제를 405(Allow: GET, HEAD, no-store)로 고쳤다. 원인은 정적 파일 처리기의 405 예외를 응답으로 바꾸는 계층이 없던 것이다.
- 검증: 수정 전 15 FAIL 확인. 전체 pytest 769 PASS/6 SKIP, Ruff PASS, mypy 91 PASS. 첫 전체 실행은 PC 과부하 중 별도 프로세스 시험 2건이 실패했고 부하를 낮춘 재실행에서 통과했다.
- 배포: Control 이미지 0.1.0-sinsan-0f93870(d6b31373fa9b), Compose 차이는 Control image 한 항목. Data는 929a786 그대로이며 재시작하지 않았다. schema 0021, 예산·단가 해시와 정산 건수 전후 동일. 외부에서 다섯 요청 방식 405, 화면·스크립트 200, 관리 API 비인증 401, Gateway 비인증 401 확인.
- 복귀: compose.sinsan.yaml과 image-limits-929a786/compose.u12-accounting.yaml로 Control을 기동한다. 현재 overlay는 control-405-0f93870/compose.u12-accounting.yaml이다.
- 미수정 발견: /console-static/ 아래 없는 파일의 404에도 1년 저장 헤더가 붙는다(코드 확인).
- 제안서: docs/superpowers/specs/2026-12-22-photo-audio-conversion-proposal.md. 결정 대기 항목은 이미지의 해외 업체 전송 허용, 사진 설명 실행 방식, 음성 구현 시기다.
- 검증 근거: 추가 직전 WORK_STATUS 161831 bytes, SHA256 78B193640233CF5007EA3510D4B4A8D5E207B9BD3D6AEC58BB8785F92A33D3B3.

### 2026-12-22 — 글자 없는 사진 설명 구현, 배포 전

- 재개 요약: 담당 어울(Claude Code). 신산님이 이미지의 해외 업체(OpenAI) 전송을 허용해 모든 이미지에 글자 읽기와 사진 설명을 함께 실행하도록 구현했다. branch claude/photo-description에 커밋 전 상태로 있으며 병합·배포는 신산님 승인 대기다. Eoul 4단계 시험 binding이 오면 그 대조가 우선이다.
- 구현: 글자 없음은 사진 설명으로 이어지고 둘 다 없을 때만 실패한다. 사진 설명이 없는 경로는 전과 같이 실패하고 외부로 보내지 않는다. 2048픽셀·8 MiB 초과 이미지는 줄여 보낸다. OpenAI 요청에 store=false, gpt-6-luna에 reasoning_effort=none을 넣는다. openai-vision 기본 모델을 gpt-6-luna로 바꿨다. DB 구조와 외부 계약은 변경하지 않았다.
- 검증: 구현 전 단위·Gateway 시험 7 FAIL 확인. 여러 장 정산 시험은 구현 전 실패를 따로 확인하지 않았다. 전체 780 PASS/6 SKIP, Ruff PASS, mypy 91 PASS. 전체 실행 때 다른 작업으로 PC가 과부하여서 별도 프로세스 시험 2건이 10초 준비 제한을 넘겨 실패했고, 부하가 내려간 뒤 그 2건을 포함한 두 파일만 재실행해 통과했다.
- 미검증: 실제 OpenAI 호출, 설명 품질과 시간, 실제 비용, 글자 없는 사진에 대한 Upstage의 실제 응답.
- 배포 뒤 켜는 순서: openai-vision 공급자와 키 등록(키는 신산님이 관리 화면에서 입력), 단가 등록, 경로에 추가, 처리 지역 표시 KR을 Eoul과 함께 정리, 실제 사진 확인. 공급자와 경로를 등록하기 전에는 코드를 배포해도 이미지가 OpenAI로 가지 않는다.
- 검증 근거: 추가 직전 WORK_STATUS 163675 bytes, SHA256 480AD549072AD26336EBAC4B8D21973D67375416B5B6201381DE312A961CD08F. 상세는 docs/superpowers/specs/2026-12-22-photo-audio-conversion-proposal.md §10.

### 2026-12-22 — 사진 설명 코드 배포, 공급자 등록 전

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 PR #43을 main 8dbbfb9로 병합하고 Control과 Data를 교체했다(확인 11:00:38Z). 운영에 사진 설명 공급자가 없어 이미지는 아직 OpenAI로 가지 않는다. 다음은 신산님의 openai-vision 공급자·키 등록이며, Eoul 4단계 시험 binding이 오면 그 대조가 우선이다.
- 배포: 이미지 0.1.0-sinsan-8dbbfb9(Control 5a7203665368, Data 48a2bcfeb588). Compose 차이는 두 image 항목뿐이다. schema 0021, 예산·단가 해시, 정산 건수, 공급자 수 전후 동일. 두 서비스 healthy, 화면 200, 비인증 401, 최근 오류 로그 0.
- 이미지 안 확인(네트워크 차단): 4000x3000 사진이 2048x1536으로 줄고 store=false, reasoning_effort=none이 들어간다. v2 schema_digest 65c14b1d…는 바뀌지 않았다.
- 복귀: compose.sinsan.yaml과 control-405-0f93870/compose.u12-accounting.yaml로 두 서비스를 기동한다. 현재 overlay는 photo-description-8dbbfb9/compose.u12-accounting.yaml이다.
- 미검증: 배포 후 실제 변환 요청, 실제 OpenAI 호출과 품질·시간·비용.
- 다음 순서: 공급자·키 등록(신산님), 단가와 경로 설정안 승인·적용, 처리 지역 표시 KR을 Eoul과 함께 정리, 실제 사진 확인. 경로 적용 뒤에는 Eoul 견적이 이미지마다 [OCR, VISION] 두 단계가 되므로 적용 시점을 Eoul과 맞춘다.
- 검증 근거: 추가 직전 WORK_STATUS 165659 bytes, SHA256 CBD36061D11C1981029FB21355A7DE0A507AF1157446FD54860D2FBA29E7110D.

### 2026-12-22 — 사진 설명 공급자를 Anthropic으로 변경, 배포 전

- 재개 요약: 담당 어울(Claude Code). 신산님이 관리 화면의 사진 설명 공급자를 anthropic-vision으로 바꿔, Gateway가 Anthropic Messages API로 사진을 설명하도록 구현했다. branch claude/anthropic-vision에 커밋 전 상태이며 병합·배포는 승인 대기다. Eoul 4단계 시험 binding이 오면 그 대조가 우선이다.
- 운영 등록 확인(읽기 전용): anthropic-vision이 키와 함께 저장돼 있으나 모델이 종료된 claude-3-5-sonnet이다. 배포 전에 claude-haiku-5-5로 바꿔야 한다. 변환 경로는 글자 읽기만 연결된 상태 그대로다.
- 구현: Anthropic 요청·사용량·거절 처리, 카탈로그 기본 모델 변경, 이미지 축소 기준 7 MiB, 시작 때 연결한 공급자와 경로가 다르면 이미지를 보내지 않는 확인, 공급자의 회사나 주소가 바뀌면 재시작 전까지 키를 보내지 않는 확인. DB 구조와 외부 계약은 변경하지 않았다.
- 검증: 구현 전에는 새 시험 파일이 해당 기능이 없어 불러오기부터 실패했다. 전체 798 PASS/6 SKIP, Ruff PASS, mypy 91 PASS.
- 미검증: 실제 Anthropic 호출, 키의 유효성과 잔액, 설명 품질·시간·비용.
- 다음 순서: 모델 변경(신산님), 병합·배포 승인, 단가와 경로 설정안 승인·적용, 처리 지역 표시 KR을 Eoul과 함께 정리, 실제 사진 확인.
- 검증 근거: 추가 직전 WORK_STATUS 167310 bytes, SHA256 F55CEB7E32D111C77103E208EF8EE5B5834AB75D50A8E8FAC8324BE9203BCA9A. 상세는 docs/superpowers/specs/2026-12-22-photo-audio-conversion-proposal.md §11.

### 2026-12-22 — Anthropic 사진 설명 연결 배포 완료

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 PR #45를 병합(main bc407da)하고 Control·Data를 0.1.0-sinsan-bc407da로 교체했다. 사진 설명은 아직 켜지지 않았다. 변환 경로가 글자 읽기만 연결된 상태이기 때문이다. Eoul 4단계 시험 binding이 오면 그 대조가 우선이다.
- 배포: 2026-12-22T11:27:23Z. 이미지 Control de19df76f2d8, Data 78a258fd284d. 바뀐 설정은 이미지 태그 두 줄뿐이다. DB 구조와 데이터는 변경하지 않았다.
- 확인: 두 서비스 healthy, 교체 전후 DB 상태 동일, 진행 중 요청 0건, 오류 로그 0건, 로그인 화면 200. 이미지 안에서 외부 연결 없이 Anthropic 요청 형식과 4000x3000 사진의 2048x1536 축소를 확인했다. schema_digest는 그대로다.
- 미검증: 실제 Anthropic 호출, 키의 유효성과 잔액, 설명 품질·시간·비용.
- 다음 순서: (1) 신산님이 관리 화면에서 anthropic-vision 기준 모델을 claude-3-5-sonnet에서 claude-haiku-5-5로 변경. Gateway는 시작할 때 모델을 읽으므로 변경 후 Data 재시작이 필요하다. (2) 단가와 변환 경로 설정안 승인·적용. (3) 처리 지역 표시 KR을 Eoul과 함께 정리. (4) 실제 사진 확인.
- 복귀: compose.sinsan.yaml과 photo-description-8dbbfb9/compose.u12-accounting.yaml로 두 서비스를 다시 올린다. 이전 이미지 0.1.0-sinsan-8dbbfb9는 서버에 남아 있다.
- 검증 근거: 추가 직전 WORK_STATUS 169036 bytes, SHA256 501548E60605B614A363D3DCF420BE03F38CFC3F5C8E4FC087AB4E0BCFF07D05. 현재 설정 anthropic-vision-bc407da/compose.u12-accounting.yaml.

### 2026-12-22 — Anthropic 사진 설명 준비 작업 완료 (아직 켜지 않음)

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 시험 호출, 단가 등록, Data 재시작을 마쳤다. 변환 경로는 글자 읽기만 연결된 상태라 Eoul 이미지는 Anthropic으로 가지 않는다. Eoul 4단계 시험 binding이 오면 그 대조가 우선이다.
- 시험 호출: 저장된 키로 합성 그림 1장을 보내 성공했다. claude-haiku-5-5, 1.9초, 입력 1,493/출력 261토큰(약 0.0003달러). 설명 내용도 그림과 맞았다. Gateway 정산 밖의 직접 호출이라 정산 기록에는 없다.
- 단가: version anthropic-claude-haiku-5-5-standard, 100만 토큰당 입력 0.10/출력 0.50달러, 이미지 1장당 최대 10,000/1,024토큰, 종료일 없음. 1장 예약액 1,512µ$. 기존 단가 9행, 예산, 경로, attempt 5건은 전후 동일.
- 재시작: 2026-12-22T11:32:39Z, Data만. healthy, 오류 로그 0, AnthropicVisionBackend와 claude-haiku-5-5를 읽었고 분석 profile은 document다.
- 미검증: 실제 사진의 품질·시간, Gateway를 거친 사진 설명과 정산.
- 다음 순서: Eoul 4단계 시험 후 처리 지역 표시 KR→GLOBAL을 양쪽 동시에 변경, 신산님이 Solar Vision에 anthropic-vision을 추가(글자 읽기가 첫 번째)하고 발행, 실제 사진 확인. 각 운영 변경은 승인 후 진행한다.
- 복구: 단가는 위 version의 2행으로 식별한다.
- 검증 근거: 추가 직전 WORK_STATUS 170774 bytes, SHA256 60CB6F3E50ACDF70F765EE653C88F38026E8F71AAEBA5753F4FACFCCC4039DDD.
- Eoul 협의: 신산님 지시로 처리 지역 표시 KR→GLOBAL 동시 변경, 이미지마다 [OCR, VISION] 견적(1장 예약 상한 6,512µ$) 수용 여부, 4단계 시험 값의 예상 시점을 묻는 요청을 전달했다. 회신 대기 중이며 양쪽 설정은 바꾸지 않았다.

### 2026-12-22 — 사진 메타데이터 제거 배포 완료

- 재개 요약: 담당 어울(Claude Code). 신산님 승인으로 PR #48을 병합(main 9433fe4)하고 Data를 0.1.0-sinsan-9433fe4로 교체했다. 사진 설명은 아직 켜지 않았다. Eoul 4단계 시험 binding이 오면 그 대조가 우선이다.
- 변경: 사진 설명 공급자에 보내는 모든 이미지를 픽셀에서 다시 만들어 GPS·EXIF·XMP·주석 등을 제거한다. 긴 변 2048px 이하는 크기를 유지하고 방향은 픽셀에 적용한다. 읽을 수 없는 이미지는 원본을 보내지 않고 invalid_image로 실패한다. 글자 읽기(Upstage)에는 원본이 그대로 간다.
- 검증: 구현 전 새 시험 22건 실패를 확인했다. 전체 824 PASS/6 SKIP, Ruff PASS, mypy 91 PASS. 배포 이미지에서 외부 연결 없이 두 공급자 × JPEG·PNG·WebP × 작은/큰 크기 12건 모두 전송 직전 위치 정보 제거와 방향 유지를 확인했다.
- 배포: 2026-12-22T12:25:31Z, Data 이미지 16b3ae18f4f6. 바뀐 설정은 Data 이미지 태그뿐이며 Control은 0.1.0-sinsan-bc407da 그대로다. healthy, 전후 DB 상태 동일, 오류 로그 0건.
- Eoul 회신: 처리 지역은 정책 값 media.dataRegion이며 라우팅 스냅샷 재발행으로 바꿀 수 있다. 1장 [OCR, VISION] 견적은 지금도 받고, 2장 반복 단계는 4단계 변경에 포함된다. 시험 값은 4단계 구현 중 보낼 예정이며, 처리 지역 변경과 사진 설명 켜기는 4단계 대조 후 신산님 승인으로 정하는 데 동의했다.
- 미검증: 실제 사진의 설명 품질, Gateway를 거친 사진 설명과 정산.
- 복귀: compose.sinsan.yaml과 anthropic-vision-bc407da/compose.u12-accounting.yaml로 Data를 다시 올린다.
- 검증 근거: 추가 직전 WORK_STATUS 172693 bytes, SHA256 A7098D60EC19144543B29F94AA08356A27DB23E1395B646B36918204E3F24E00. 상세는 docs/superpowers/specs/2026-12-22-photo-audio-conversion-proposal.md §12.

### 2026-12-22 — 글자 읽기(Upstage) 이미지 메타데이터 제거, 배포 전

- 재개 요약: 담당 어울(Claude Code). 신산님 요청으로 Upstage에 보내는 이미지에서도 GPS·EXIF 등을 제거했다. branch claude/strip-ocr-metadata에 커밋 전 상태이며 병합·배포는 승인 대기다. 대상은 Data와 Control 둘 다다(관리 화면의 시험 기능이 Upstage로 직접 보내기 때문).
- 변경: 크기를 줄이지 않고 방향을 픽셀에 적용한다. PDF는 그대로 보낸다. 읽을 수 없는 이미지는 보내지 않고 실패로 처리한다.
- 배포된 9433fe4의 문제 수정: WebP 무손실 저장이 느려 2048x1536 약 8.5초, 4000x3000 약 35초가 걸렸다. 빠른 설정으로 각각 약 0.4초, 1.2초가 됐고 픽셀은 같다. 사진 설명이 꺼져 있어 실제 요청에는 영향이 없었다.
- 검증: 구현 전 새 시험 7건 실패를 확인했다. 834 PASS/6 SKIP(DB 묶음 198, 나머지 636), Ruff PASS, mypy 91 PASS. 첫 전체 실행은 PC 과부하(load 23)에서 준비 시간 초과·연결 끊김과 시험 그림 1건의 경계값 문제로 실패했고, 그림을 고친 뒤 나머지 묶음을 다시 실행해 통과했다.
- Eoul 4단계 2장 바인딩 시험 값: 배포본으로 계산해 9개 필드와 전체 해시가 모두 일치했고 회신했다. 실제 2장 왕복은 Eoul 배포 후 신산님 승인으로 진행한다.
- 미검증: 메타데이터를 제거한 이미지로 실제 Upstage 호출.
- 다음 순서: 병합·배포 승인, Eoul 배포 후 실제 2장 왕복, 처리 지역 변경과 사진 설명 켜기.
- 검증 근거: 추가 직전 WORK_STATUS 174709 bytes, SHA256 2D278D0FCF65564F8807FB5D2E63ACE32DA64FECFDE5A521F284306F97BA07B4. 상세는 docs/superpowers/specs/2026-12-22-photo-audio-conversion-proposal.md §12.

### 2026-12-22 — 글자 읽기(Upstage) 이미지 메타데이터 제거 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #50을 병합(main 929d18b)하고 Data와 Control을 2026-12-22T14:16:52Z에 배포했다. WebP 처리 지연 수정도 포함한다.
- 배포본: media-bridge-data:0.1.0-sinsan-929d18b(9f6acaf46a6a), media-bridge-control:0.1.0-sinsan-929d18b(73edd430fe94). overlay는 서버 ocr-metadata-929d18b/compose.u12-accounting.yaml이다. 복귀는 photo-metadata-9433fe4/compose.u12-accounting.yaml(Data 9433fe4, Control bc407da)이며 이전 이미지는 보존했다.
- 검증: 새 이미지 안 오프라인 확인 12조합(Data·Control, JPEG·PNG·WebP, 작은·큰 크기) 모두 위치 정보 제거, 4000x3000 WebP 0.4초. 두 컨테이너 healthy, 오류 로그 0, 배포 전후 DB 상태 동일, 로그인 200, 인증 없는 관리 API와 Gateway 401.
- 실제 Upstage 확인: 배포된 코드로 합성 JPEG 1장(방향 6, 가짜 위치 정보)을 1회 호출했다. 1.5초에 성공했고, 보낸 파일은 1200x800으로 바로 서 있으며 위치 정보와 EXIF가 없었다. 글자 4줄을 모두 읽었고 차이는 곱셈 기호 x가 ×로 읽힌 한 곳이다. 회계를 거치지 않는 직접 호출이라 사용량 기록에는 남지 않는다(1쪽, 약 0.005달러).
- 미검증: 제거 전 원본과의 인식 결과 비교, 실제 사진의 인식 품질, 고객 요청 경로 전체를 통한 새 배포본 호출.
- 다음 순서: Eoul 4단계 배포 후 실제 이미지 2장 왕복, 처리 지역 변경과 사진 설명 켜기. 각각 신산님 승인이 필요하다.
- 검증 근거: 추가 직전 WORK_STATUS 176568 bytes, SHA256 71303119E8E26B63D3CAF126899DBD9102530D3A82E231AB66B0F096B5A154DB.

### 2026-12-22 — 관리 화면 정적 파일 404 캐시 수정, 배포 전

- 재개 요약: 담당 어울(Claude Code). 신산님 요청으로 /console-static/ 아래 없는 파일의 404에 1년 캐시가 붙던 문제를 고쳤다. branch claude/static-404-cache에 커밋 전 상태이며 병합·배포는 승인 대기다. 대상은 Control이다.
- 원인: 캐시 값을 응답 결과가 아니라 주소 앞부분만 보고 정했다. 확장자 없는 주소(/console-static/missing)는 첫 화면 HTML이 200과 1년 캐시로 나갔고 운영에서도 확인했다.
- 변경: 실제로 있는 정적 파일의 응답(200·206·304)에만 1년 캐시를 붙이고 나머지는 no-store다.
- 검증: 구현 전 새 시험 5건 실패를 확인했다. 전체 841 PASS/6 SKIP, Ruff PASS, mypy 91 PASS.
- 다음 순서: 병합·배포 승인. 이미 브라우저에 저장된 잘못된 응답은 이 수정으로 지워지지 않는다.
- 검증 근거: 추가 직전 WORK_STATUS 178390 bytes, SHA256 AE57A6B96A41ABF449911888E9F1FC17D1F9D8639834CF85B907F4FAB6DDFB76.

### 2026-12-22 — 관리 화면 정적 파일 404 캐시 수정 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #52를 병합(main cdd5fd2)하고 Control만 2026-12-22T14:56:30Z에 배포했다. Data는 929d18b 그대로이며 재시작하지 않았다.
- 배포본: media-bridge-control:0.1.0-sinsan-cdd5fd2(7cafb94b846e). overlay는 서버 static-cache-cdd5fd2/compose.u12-accounting.yaml이다. 복귀는 ocr-metadata-929d18b/compose.u12-accounting.yaml이며 이전 이미지는 보존했다.
- 검증: healthy, 오류 로그 0, 배포 전후 DB 상태 동일. 공개 주소에서 실제 JS·CSS는 1년 캐시, 없는 파일(404)과 확장자 없는 주소는 no-store, 로그인 200, 인증 없는 관리 API 401을 확인했다.
- 다음 순서: Eoul 4단계 배포 후 실제 이미지 2장 왕복, 처리 지역 변경과 사진 설명 켜기. 각각 신산님 승인이 필요하다.
- 검증 근거: 추가 직전 WORK_STATUS 179475 bytes, SHA256 D6AC896660CF5316F94B0A7CF3B3EBFC85D8A614F4C1A94BC580EAFECACD0F82.

### 2026-12-23 — Eoul 4·5단계 함께 배포, 이미지 한도 8장 합의

- 재개 요약: 담당 어울(Claude Code). 문서만 추가했고 코드와 운영은 바꾸지 않았다. 다음 할 일은 Eoul 배포 후 실제 이미지 2장 왕복 시험이며 신산님 승인이 필요하다.
- 배포 합의: Eoul은 MM-01 4단계(이미지 변환 연결)와 5단계(관리 화면의 입력 유형 표시·수정)를 함께 배포한다. 배포 시각은 미정이고, 6단계 전체 시험과 신산님의 main 병합·운영 배포 승인이 먼저 필요하다.
- 이미지 한도 합의: 신산님이 8장으로 정했다. Eoul이 4·5단계 배포 때 정책 maxAssetCount를 8로 함께 바꾸며, 정책 발행은 그때 신산님 승인을 받는다. 이전 대화의 이미지도 개수에 포함된다. Eoul이 이 값을 transformation_policy.max_assets로 그대로 보낸다고 코드 근거로 회신했으므로 Media Bridge 변경은 필요 없다(계약 상한 64, 생략 시 4).
- Eoul 진행 상태: 원격 codex/eoul-mm-01-input-routing의 최신 커밋이 15496d70(5단계, 2026-12-23 00:43 KST)이고 바로 앞이 6449946a(4단계)임을 확인했다. 원격 main은 6cbbc63f이며 두 단계 모두 병합되지 않았다. 6단계는 검사 중이다(신산님 전달, 원격에는 아직 6단계 커밋 없음).
- 미검증: Eoul 운영 정책의 현재 값(기록상 maxAssetCount 1, 변환 제한 60초, maxAssetBytes 기록 없음), 8장이 60초 안에 끝나는지, 실제 요청으로 한도 8이 전달되는지.
- 다음 순서: Eoul 배포와 한도 8 확인, 2장 왕복과 8장 시간 측정, 처리 지역 변경과 사진 설명 켜기. 각각 신산님 승인이 필요하다.
- 검증 근거: 추가 직전 WORK_STATUS 180573 bytes, SHA256 B9C4E4E5C826181A92D0F530708104A5DF10C41B8E97C4492E76A9ADE41FF122.

### 2026-12-23 — Eoul 배포 확인, 이미지 8장 변환과 묶음 정산 시험

- 재개 요약: 담당 어울(Claude Code). 문서만 추가했고 Media Bridge 코드와 배포본은 바꾸지 않았다. 남은 핵심은 운영에서 Eoul을 거치는 8장 묶음 왕복이며 아직 미실행이다.
- Eoul 상태: main 66867dfe(#248)가 2026-12-23 16:34 KST에 배포됐고, 이미지 한도 8장·5 MiB는 정책 세대 266부터 적용됐다. 요청 전체 한도는 32 MiB다. 신산님 지시로 시험용 키 bridge-roundtrip-test를 기본 정책 리비전 236으로 발행해 활성 세대가 271이 됐고, 세대 270과의 설정 차이는 이 키 추가뿐임을 DB 읽기 조회로 확인했다.
- 실제 변환: 운영 테스트 랩에서 합성 이미지 8장(PNG 4, JPEG 4, 각 13~35 KB)을 한 장씩 보냈다. 숫자 8개를 모두 맞게 읽었고 답변도 일치했다. 변환과 답변을 합쳐 첫 장 4.0초, 나머지 2.0~2.2초(합계 약 19초)이며 originalMediaForwarded는 모두 false다. 변환 비용은 단가 기준 약 0.04달러이고 답변 비용은 별도이며 실제 청구액은 확인하지 않았다.
- 묶음 정산(로컬): 임시 PostgreSQL 16과 가짜 Upstage로 정책 8장·5 MiB를 넣어 2장, 8장, 약 2.7 MB JPEG 8장, 9장을 시험해 4 PASS. 8장 이하는 장수만큼 SETTLED이고 남은 예약 0, 9장은 FAILED이며 변환 0건·청구 0이다. 첫 실행에서 8장이 실패한 것은 시험 요청의 기본 한도(4장·1 MB) 때문이었고 제품 결함이 아니다. 임시 DB는 삭제했다.
- 기존 시험: 이미지 입력·MCP v2 관련 4개 파일 49 PASS. 전체 시험은 코드 변경이 없어 실행하지 않았다.
- 코드 확인: Eoul 66867dfe는 정책의 maxAssetCount·maxAssetBytes를 transformation_policy의 max_assets·max_asset_bytes로 보낸다. Bridge는 여러 장을 한 장씩 차례로 변환한다.
- 미검증: 운영 Eoul → Bridge → 답변의 여러 장 묶음 왕복, 양쪽 비용 기록 일치, 큰 사진 8장의 실제 변환이 60초 안에 끝나는지, 실제 사진의 인식 품질. 테스트 랩은 한 번에 1장(2 MiB)만 받고 Data 서비스의 회계 경로를 거치지 않으므로 이 항목들의 증거가 아니다.
- 다음 순서: 위 묶음 왕복(접근 키 입력이 필요하다), 끝나면 시험용 키 폐기, 처리 지역 변경과 사진 설명 켜기. 지역 변경과 사진 설명 켜기는 각각 신산님 승인이 필요하다.
- 검증 근거: 추가 직전 WORK_STATUS 182437 bytes, SHA256 9F3D50BF668A2514EA97DD516D209E995F20146D5C13FBDDC2662D1932F26BD4. 시험 파일은 Git에 넣지 않은 test-results/bridge-roundtrip에 있다.

### 2026-12-23 — 사진 설명 켜기 준비 (운영 변경 없음)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시로 사진 설명을 켜기 위한 준비를 했다. 운영은 바꾸지 않았다. branch claude/test-lab-provider-order에 테스트 랩 수정이 커밋 전 상태로 있으며 병합·배포와 아래 적용은 신산님 승인 대기다.
- 운영 확인(읽기 전용): anthropic-vision은 활성, 키 있음, claude-haiku-5-5. 단가는 종료일 없음. 경로 Solar Vision은 글자 읽기만 연결. 처리 지역은 Bridge와 Eoul 세대 271 모두 KR.
- 로컬 시험(임시 PostgreSQL, 가짜 공급자, 운영 단가): 지역이 양쪽 GLOBAL이면 글자 없는 이미지 8장, 글자 있는 이미지 8장, 2.7 MB JPEG 8장이 모두 PREPARED, 이미지마다 OCR·VISION 정산, 남은 예약 0. 예약 상한은 장당 6,512µ$. 지역이 한쪽만 바뀌면 FAILED이고 공급자 호출과 청구는 0이다. 따라서 양쪽을 바꾸는 사이에는 이미지 요청이 실패한다.
- 발견과 수정: 관리 화면은 공급자를 이름순으로 저장해 anthropic-vision이 첫 번째가 되고, 테스트 랩은 첫 번째 공급자를 Upstage 방식으로 호출해 실패하게 된다. 글자 읽기 공급자가 있으면 순서와 무관하게 쓰도록 고쳤다. Gateway 변환 경로는 순서와 무관해 영향이 없다. 테스트 랩은 사진 설명을 시험하지 않는다.
- 시험: 새 시험은 수정 전 1건 실패, 수정 후 통과. 전체 837 PASS, 7 SKIP, 6 FAIL. 실패 5건은 이 PC의 Windows 환경(os.O_DIRECTORY 없음, PowerShell 출력 문자) 때문이며 변경 전 코드에서도 실패한다. 나머지 1건(test_vision_metadata)은 간헐 실패로, Exif·XMP·위치 표식 검사는 통과하고 'GPS' 세 글자 검사에서만 걸렸다. 압축된 픽셀에 우연히 나온 것으로 판단하나 해당 파일을 잡아 확인하지는 못했다.
- 적용 순서(각각 승인 후): (1) 테스트 랩 수정 병합, Control 배포. (2) Eoul이 정책 media.dataRegion을 GLOBAL로 발행하고 곧바로 Bridge Data를 MEDIA_BRIDGE_V2_REGION=GLOBAL로 재생성. (3) Solar Vision에 anthropic-vision을 추가하고 설정 발행. (4) 실제 사진으로 품질·시간·비용 확인.
- 복구: Solar Vision에서 anthropic-vision을 빼고 발행하면 사진 전송이 멈춘다. 지역은 양쪽을 KR로 되돌린다. Bridge의 현재 설정은 compose.sinsan.yaml과 static-cache-cdd5fd2/compose.u12-accounting.yaml이다.
- 미검증: 운영에서 Gateway를 거친 사진 설명, 실제 사진의 품질·시간·비용, 운영 8장 묶음 왕복.
- 검증 근거: 추가 직전 WORK_STATUS 185150 bytes, SHA256 AF3835EC8DFB18D6AA949D1E3DE7CBDA014D6C32C3124B4159E178F57B16F2D0.

### 2026-12-23 — 테스트 랩 공급자 순서 수정 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #56을 병합(main 70a56aa)하고 Control만 2026-12-23T12:06:44Z에 교체했다. Data는 929d18b 그대로이며 재시작하지 않았다. 사진 설명은 아직 켜지 않았다.
- 배포본: media-bridge-control:0.1.0-sinsan-70a56aa(e27d6e6df4ad). overlay는 서버 test-lab-order-70a56aa/compose.u12-accounting.yaml이다. 복귀는 static-cache-cdd5fd2/compose.u12-accounting.yaml이며 이전 이미지는 보존했다.
- 검증: healthy, 재시작 0, 오류 로그 0. 이미지 안에 수정 코드가 있음을 확인했다. 전후 설정 차이는 Control 이미지뿐이고 공급자·경로·단가·예산·설정 버전 13은 동일하다. 공개 주소에서 로그인 200, 인증 없는 관리 API 401, 없는 파일 404.
- 미검증: 배포 후 테스트 랩 실제 호출은 하지 않았다. 경로에 글자 읽기만 있는 지금은 동작이 전과 같다.
- 다음 순서: 앞 항목의 적용 순서 (2)부터. 처리 지역을 Eoul과 함께 GLOBAL로 변경, 경로에 anthropic-vision 추가·발행, 실제 사진 확인. 각각 신산님 승인이 필요하다.
- 검증 근거: 추가 직전 WORK_STATUS 187956 bytes, SHA256 378B4B437EB42CA11520DEAD483D1F9873E2A27F533B8F3257C1907CEC58A3E7.

### 2026-12-23 — 처리 지역을 Eoul과 함께 GLOBAL로 변경

- 재개 요약: 담당 어울(Claude Code). 처리 지역을 Eoul과 Bridge 모두 KR에서 GLOBAL로 바꿨다. Bridge 재시작은 신산님이 이 세션에서 승인했고("재시작 승인"), Eoul 발행은 Eoul 세션이 신산님께 승인받았다고 알려 왔다. 사진 설명은 아직 켜지 않아 사진은 Anthropic으로 가지 않는다.
- Eoul: 세대 273을 2026-12-23T13:54:44Z에 발행했다(Eoul 전달). 활성 값이 GLOBAL임을 읽기로 확인했다. 장수·크기·시간 한도는 그대로라고 Eoul이 알렸다. 근거 자동 갱신 때문에 세대는 앞으로도 저절로 올라갈 수 있다.
- Bridge: GLOBAL 발행을 확인한 뒤 Data만 재생성했다(시작 13:54:55Z, healthy 확인 13:55:02Z). 이미지는 929d18b 그대로이고 바뀐 설정은 MEDIA_BRIDGE_V2_REGION 하나다. 두 값이 다르거나 재시작 중이던 시간은 약 18초다.
- 배포본: overlay는 서버 region-global-70a56aa/compose.u12-accounting.yaml이다. 복귀는 test-lab-order-70a56aa/compose.u12-accounting.yaml(KR)이며 Eoul도 dataRegion을 KR로 다시 발행해야 한다.
- 검증: healthy, 재시작 0, 오류 로그 0. 공급자·경로·단가·예산·설정 버전 13·변환 기록 5건은 전과 같다.
- 견적 형태 합의: Eoul은 이미지마다 같은 [OCR, VISION] 묶음이 반복되는 견적을 받는다. Bridge는 한 묶음을 계산해 장수만큼 복제하므로 맞는다(코드 확인).
- 미검증: GLOBAL로 바꾼 뒤 실제 이미지 요청 왕복. Eoul의 3장 이상 VISION 견적 시험과 실제 VISION 왕복도 아직 없다.
- 다음 순서: 신산님 승인 후 Solar Vision에 anthropic-vision 추가·발행, 실제 사진 확인, 운영 8장 묶음 왕복, 시험용 키 폐기.
- 검증 근거: 추가 직전 WORK_STATUS 189359 bytes, SHA256 ADF3310305F445398891A1F46DB742F2E32D3DB2AC6F1812ECCA9DF76CC43AA9.

### 2026-12-23 — 사진 설명 켜기 (설정 버전 14)

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("사진 설명 켜기")으로 관리 화면에서 Solar Vision 경로에 anthropic-vision을 추가하고 2026-12-23T14:13:52Z에 설정 버전 14로 발행했다. 이때부터 Bridge로 변환하는 이미지는 글자 읽기와 별도로 Anthropic에도 전송된다(메타데이터 제거 후).
- 발행 전 비교: 버전 13과 달라진 것은 anthropic-vision 공급자 등록과 Solar Vision 경로뿐이었다. 키·정책·모델 변경은 섞이지 않았다.
- 적용 확인: Data가 남긴 이벤트의 버전이 13에서 14로 바뀌었다. 같은 설정 파일로 계산한 분석 방식은 generic(글자 읽기와 사진 설명)이다. 두 컨테이너 healthy, Control 오류 로그 0.
- 테스트 랩: 합성 이미지 1장을 전체 파이프라인으로 시험해 2.5초, 숫자 일치. 공급자 순서가 Anthropic 먼저로 저장된 상태에서 통과했으므로 PR #56 수정이 운영에서 동작함을 확인했다. 이 시험은 글자 읽기만 거친다.
- 영향: 견적이 이미지마다 [OCR, VISION], 예약 상한 장당 6,512µ$가 된다. 사진 설명이 실패하면 그 이미지 요청 전체가 실패한다. Eoul에 전후로 알렸다.
- 복구: 스냅샷 화면에서 버전 13으로 rollback하면 사진 전송이 멈춘다. 이후 다시 발행하기 전에 Solar Vision에서 anthropic-vision도 빼야 한다.
- 미검증: 켠 뒤 Gateway를 거친 실제 사진 설명과 정산(변환 기록은 여전히 5건), 실제 사진의 품질·시간·비용, 8장 묶음 왕복.
- 다음 순서: 실제 사진 품질·시간 확인, 운영 이미지 요청 왕복 확인, 시험용 키 폐기.
- 검증 근거: 추가 직전 WORK_STATUS 191335 bytes, SHA256 F34A1DB11FF90A2515D64EC316B60DCBC4C03024B42E3274AB009FF3B9446BA9.

### 2026-12-23 — 운영 이미지 왕복 시험 통과 (1장·2장·8장)

- 재개 요약: 담당 어울(Claude Code). Eoul 세션이 신산님 승인을 받았다고 알리고 운영에서 이미지 1장, 2장, 8장을 한 번씩 보냈다. 3건 모두 성공했고 비용이 양쪽 기록에서 일치했다. Bridge 운영은 바꾸지 않았다.
- 첫 시도(23:22 KST)는 Eoul이 변환 전에 거절해 Bridge에 오지 않았다. 당시 Eoul 활성 모델 가운데 변환 조건을 만족하는 것이 없었다. Eoul이 Upstage 직접 연결 solar-pro4·solar-pro-4의 이미지 입력을 "불가"로 발행한 뒤 다시 시험했다(활성 세대 279, Eoul 전달).
- 결과(시작 KST, Eoul 전체 시간, 비용, 예약): 1장 23:50:38, 6.3초, 5,212µ$, 6,512µ$ / 2장 23:50:46, 7.5초, 10,427µ$, 13,024µ$ / 8장 23:50:56, 27.3초, 41,731µ$, 52,096µ$. 합계 57,370µ$.
- Bridge 대조(읽기 전용): 세 건 모두 PREPARED, 비용·예약이 Eoul 값과 같고 남은 예약 0. 공급자 호출 5건에서 27건으로 늘었고 새 22건은 OCR 11, VISION 11, 모두 성공. 8장은 한 장씩 차례로 처리되어 약 26초였다.
- 답변 정확도(Eoul 전달): 숫자 11/11, 색·도형 10/11. 틀린 1건은 답변 본문이 없어 표현 차이인지 오답인지 모른다.
- 직접 경로 확인(코드와 로컬 시험): /v1/chat/completions와 /v1/responses도 이미지를 받지만 글자만 읽고 사진 설명은 하지 않는다. 540f335에서 정한 기본 profile error_screenshot 때문이다. 글자 없는 사진은 recognition_insufficient, 이전 대화의 이미지는 unsafe_history_media로 거절한다. 사진 설명을 넣을지는 신산님 결정 대기다.
- 미검증: 실제로 촬영한 사진의 품질·시간·비용, 스트리밍 응답의 이미지 왕복, 운영 직접 경로의 이미지 요청.
- 다음 순서: 직접 경로의 사진 설명 여부 결정, 실제 촬영 사진 확인, 쓸 일이 없어진 시험용 키 bridge-roundtrip-test 폐기.
- 검증 근거: 추가 직전 WORK_STATUS 193244 bytes, SHA256 DD7F28735DA9B169736776D7449C176C9BE985BB3A88C0190CBB585D8140C0CC.

### 2026-12-24 — 직접 보낸 이미지에 사진 설명 추가 (병합·배포 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시("사진 설명 추가")로 /v1/chat/completions와 /v1/responses의 이미지도 글자 읽기와 사진 설명을 모두 거치게 했다. branch claude/direct-image-description에 커밋 전 상태이며 운영은 바꾸지 않았다. 병합과 배포는 신산님 승인 대기다.
- 변경: media_bridge/openai_responses.py에서 이미지 요청의 기본 profile을 error_screenshot에서 generic으로 바꿨다(한 줄). PDF가 들어 있는 요청은 전과 같이 글자만 읽는다. 경로에 사진 설명 공급자가 없으면 전과 같이 글자만 읽는다. DB·설정 변경은 없다.
- 달라지는 동작: 글자 없는 사진도 처리한다. 사진 설명이 실패하면 요청 전체를 vision_failed로 거절한다. 직접 보낸 이미지가 메타데이터 제거 후 Anthropic으로도 전송되며, 이 경로에는 데이터 지역 대조가 없다. 이전 대화의 이미지는 여전히 unsafe_history_media로 거절한다.
- 시험: 새 시험과 바뀐 시험은 수정 전 4건 실패, 수정 후 통과. 사진 설명이 없어야 한다고 확인하던 기존 시험 3건은 새 동작에 맞췄다. 전체 842 PASS, 7 SKIP, 4 FAIL. 3건은 Windows에 os.O_DIRECTORY가 없어 변경 전에도 실패한다. 1건은 아래 GPS 시험이다. Ruff, mypy 통과.
- 비용 기록 시험(임시 PostgreSQL, 가짜 공급자, 직접 요청): 글자 없는 사진 2장과 글자 있는 이미지 8장 모두 200, 이미지마다 OCR·VISION 성공 기록, 남은 예약 0. 사진 설명 공급자가 없는 경로는 OCR만 기록했다.
- GPS 시험 원인 확인: test_vision_metadata의 PNG-size1-anthropic 실패는 위치 정보가 아니다. 실패한 JPEG 208171 bytes에서 GPS 세 글자는 압축 픽셀 구간(769~208169)의 87090번째에 우연히 나왔고 머리 부분에는 JFIF와 색상 정보만 있었다. 시험은 아직 고치지 않았다.
- 미검증: 운영에서 직접 보낸 이미지의 왕복, 장수가 많을 때 프록시 대기 한도 115초 안에 끝나는지.
- 다음 순서: 승인 후 병합, Data 교체, 직접 이미지 왕복 확인. Eoul도 이미지를 이 경로로 보내는 수정을 시험 중이므로 배포 전후로 서로 알린다.
- 검증 근거: 추가 직전 WORK_STATUS 195409 bytes, SHA256 433490B159DCA2320EE254320129D8EC5E13279BBE6A64E00C0FE56D615BA4C5.

### 2026-12-24 — 직접 보낸 이미지의 사진 설명 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #58을 병합(main 8fea500)하고 Data만 2026-12-23T16:30:11Z(01:30 KST)에 교체했다. 16:30:19Z에 healthy를 확인했다. Control은 70a56aa 그대로이며 재시작하지 않았다.
- 배포본: media-bridge-data:0.1.0-sinsan-8fea500(5d79c163ee39). overlay는 서버 direct-image-8fea500/compose.u12-accounting.yaml이다. 복귀는 region-global-70a56aa/compose.u12-accounting.yaml(Data 929d18b)이며 이전 이미지는 보존했다.
- 교체 전 비교: 설정 차이는 Data 이미지 이름 한 줄뿐이다. 이미지 안에서 달라진 코드는 openai_responses.py와, Data가 쓰지 않는 Control 파일 2개(static.py, test_lab.py)다. 설치된 라이브러리 버전은 같다. 진행 중인 요청이 없는 것을 확인하고 교체했다.
- 검증: 재시작 0, 오류 로그 0. 공급자·경로·단가·예산·설정 버전 14·변환 기록 27건은 전과 같다. 운영 컨테이너의 코드가 직접 보낸 이미지를 generic(글자 읽기와 사진 설명)으로 판정한다. 키 없는 /v1/chat/completions는 401이다.
- 미검증: 운영 직접 경로의 실제 이미지 왕복(responses:invoke 권한이 있는 키가 필요해 하지 않음), 스트리밍 응답, 실제 촬영 사진, 장수가 많을 때 115초 한도, 배포 후 prepare 경로의 실제 왕복.
- 다음 순서: Eoul이 이미지를 직접 경로로 보내는 수정을 배포하고 시험하면 Bridge 기록과 대조한다. 시험용 키 bridge-roundtrip-test 폐기와 GPS 시험 수정은 신산님 결정 대기다.
- 검증 근거: 추가 직전 WORK_STATUS 197929 bytes, SHA256 C69ECB079438D5595089015CB0DF9CAA1C0FBBBF72522C41D8D79AC9540BEC24.

### 2026-12-24 — 직접 이미지 경로의 외부 전송·지역 정책 검증과 차단 (병합·배포 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시로 직접 경로(/v1/chat/completions, /v1/responses)가 지역·외부 전송 정책을 우회하는지 검증했다. 우회가 확인되어 Bridge에 차단을 구현했다. 커밋·병합·배포는 하지 않았다.
- 발견: 지역·보안 등급 대조는 prepare에만 있었다. 배포본 8fea500의 직접 경로는 Bridge 지역이 KR이어도 이미지를 Upstage와 Anthropic으로 보낸다. 수정 전 코드에서 차단돼야 할 24경우(12정책 x 2경로, 비스트리밍)가 모두 외부 호출로 이어졌다. Eoul도 직접 경로에서는 allowedEgress만 판정하고 지역·등급은 보지 않는다고 회신했다.
- 수정: 이미지·PDF가 있는 직접 요청은 X-Media-Bridge-Region과 X-Media-Bridge-Security-Grade를 각각 한 번씩 보내야 한다. 지역이 Bridge와 같고 등급이 Bridge 이하일 때만 처리한다. 아니면 OCR·VISION·모델 호출 전에 403 media_policy_denied로 거절한다. 헤더가 없거나 하나만 있거나 중복이어도 거절한다. 글자만 있는 요청은 그대로다. 판정 코드는 media_bridge/media_policy.py이며 prepare와 함께 쓴다.
- 테스트 랩: Control이 같은 환경변수(MEDIA_BRIDGE_V2_REGION, MEDIA_BRIDGE_V2_SECURITY_GRADE)를 읽어 헤더로 보낸다. 현재 운영 Control에는 두 값이 없으므로 배포 때 함께 넣어야 하고, 넣지 않으면 테스트 랩의 이미지 실행이 거절된다.
- 검증(가짜 공급자): GLOBAL 허용은 두 경로, 스트리밍 여부, PUBLIC·INTERNAL에서 모두 200이며 OCR·VISION·모델을 호출했다. KR 제한, 양쪽 지역 불일치(두 방향), 등급 초과, 헤더 누락·중복, Bridge 미설정은 스트리밍 포함 48경우 모두 403이고 외부 호출 0건이다. PDF 2경우도 같다. 전체 시험은 903 PASS, 7 SKIP, 3 FAIL(Windows에 os.O_DIRECTORY가 없어 나는 기존 실패)이다. Ruff 통과, mypy는 같은 O_DIRECTORY 1건만 남았다.
- GPS 시험 수정: test_vision_metadata의 그림 잡음을 고정해 압축 데이터의 우연한 일치로 실패하지 않게 했다. 실제 위치 정보가 있는 파일에도 나타나지 않는 GPS 글자 검사는 뺐다. 원본 유출과 위치 블록만 남는 유출을 일부러 만들면 각각 15건 모두 실패하는 것을 확인했다.
- 남은 범위: 외부 전송 금지(allowedEgress)는 Bridge로 전달되지 않아 Eoul 판정이 유일한 차단이다. Eoul 회신(로컬 시험, Eoul도 병합·배포 전): Bridge 호출 수는 GLOBAL·INTERNAL 허용이 1건, KR·CONFIDENTIAL·RESTRICTED·egress 금지·media-bridge 불허·image_to_text 불허가 각각 0건이다. 이 수치는 Eoul이 보고한 것이며 여기서 다시 실행하지 않았다. 두 프로그램을 이은 시험은 아직 없다. /v1/prepare와 MCP v1(/mcp)도 지역을 대조하지 않으며 이번에 고치지 않았다. 운영에서의 확인은 하지 않았다.
- 다음 순서: 승인 후 병합하고 Data와 Control을 함께 배포한 뒤 Eoul에 알린다. Eoul은 그전까지 직접 이미지 경로를 켜지 않는다.
- 검증 근거: 추가 직전 WORK_STATUS 199784 bytes, SHA256 928633DD46ECB7763C418E50E45ACDAD4360825E2AF378DC52C04C217FAB5D84.

### 2026-12-24 — 직접 이미지 경로의 정책 차단 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #60을 병합(main 77b95ba)하고 Data와 Control을 2026-12-23T17:46:19Z(02:46 KST)에 교체했다. 17:46:30Z에 둘 다 healthy였다.
- 배포본: media-bridge-data와 media-bridge-control 모두 0.1.0-sinsan-77b95ba. overlay는 서버 policy-77b95ba/compose.u12-accounting.yaml이며 Control에 MEDIA_BRIDGE_V2_REGION=GLOBAL, MEDIA_BRIDGE_V2_SECURITY_GRADE=INTERNAL을 추가했다. 지역이나 등급을 바꿀 때는 Data와 Control을 함께 바꾼다.
- 복귀: direct-image-8fea500/compose.u12-accounting.yaml(Data 8fea500, Control 70a56aa). 복귀하면 직접 경로의 정책 차단도 사라지므로, Eoul이 직접 이미지 경로를 켠 뒤라면 그 경로부터 끈다.
- 교체 과정: 처음에는 글자 요청 묶음(분당 약 13건)이 이어지고 있어 교체하지 않았다. 10초 동안 연결이 없는 것을 확인한 뒤 교체했다. 앞단 프록시의 최근 기록에 50x 응답은 없다.
- 검증: 이전 이미지와 비교해 예상한 코드 파일과 설정만 달랐다. 재시작 0, 오류 로그 0. 공급자·경로·단가·예산·설정 버전 14·변환 기록 27건은 전과 같다. 운영 컨테이너의 판정은 GLOBAL+INTERNAL, GLOBAL+PUBLIC 허용, KR·CONFIDENTIAL·RESTRICTED·헤더 없음·지역 중복 거절이다. 키 없는 /v1/chat/completions와 /mcp/v2는 401이다.
- 미검증: 운영에서 키로 이미지를 보내 403 또는 정상 처리를 받는 것, 교체 후 글자 요청과 prepare의 실제 성공, 테스트 랩 이미지 실행, Eoul과 이은 시험.
- 다음 순서: Eoul이 승인받아 배포한 뒤 글자 요청, prepare 이미지, 직접 경로 이미지(일반·스트리밍)를 시험하면 Bridge 기록과 대조한다. /v1/prepare와 MCP v1의 지역 대조는 신산님 결정 대기다.
- 검증 근거: 추가 직전 WORK_STATUS 203199 bytes, SHA256 C1D02AE4E425403D2FDCA4D7D809A7EC453EA8B703004FCFF03E4AA9D26A701C.

### 2026-12-24 — Eoul 왕복 시험 대조와 직접 이미지 비용 정산

- 재개 요약: 담당 어울(Claude Code). Eoul 운영(653dce01)과 이은 왕복 시험 4건을 Bridge 기록과 대조했고, 직접 이미지 비용이 정산되지 않던 것을 고쳤다. 코드는 claude/direct-image-accounting 브랜치에 있으며 커밋·병합·배포 전이다.
- 왕복 시험(2026-12-23T22:33:23Z~22:33:39Z): 변환 1장, 글 1건, 직접 이미지 1장, 직접 스트리밍 1건 모두 200. 외부 호출은 OCR 3, VISION 3, 답변 모델 3이며 Eoul 보고와 같다. 거절 0, 재시작 0. 변환 1장은 5,224 micros로 정산됐다. 스트리밍 요청에 Eoul이 일반 JSON으로 답한 것은 Eoul 쪽 응답 처리 문제라고 Eoul이 보고했다.
- 원인: 직접 요청은 sisnan 키(client-xeRxvwXZBfQnRGsI)로 들어오는데 이 키의 예산 행이 없었다. 예산 행이 없으면 호출 기록만 남기고 금액을 계산하지 않았다. 직접 경로 자체가 정산을 못 하는 것은 아니며, 예산 행이 있으면 한도도 적용된다.
- 변경: 단가가 있으면 표 없는 요청도 한도 없는 예산 행을 자동으로 만들고 비용을 기록한다. 한도도 표도 없는 요청은 기록만 하며, 단가가 없거나 사용량이 불명확하거나 단가표의 최대 사용량을 넘어도 요청을 막지 않는다. 한도나 차단을 정한 키와 Eoul 정산 표를 쓰는 요청의 거절 규칙은 그대로다. 자동으로 만든 예산 행은 첫 Eoul 표가 올 때 그 조직·프로젝트에 묶인다. DB 구조 변경은 없다.
- 영향 범위: 표 없는 이미지 변환 전체(/v1 직접 이미지, /v1/prepare, MCP)에 적용된다. 글자만 있는 요청은 정산 대상이 아니다. 이전 직접 이미지 2건의 금액은 소급하지 않는다. Eoul에 주는 서명 영수증은 직접 경로에 여전히 없다.
- 검증(임시 PostgreSQL, 가짜 공급자): 새 시험 13건 중 8건이 수정 전 실패, 수정 후 모두 통과. 전체 916 PASS, 7 SKIP, 3 FAIL(Windows os.O_DIRECTORY, 기존과 같음). Ruff 통과, mypy는 같은 O_DIRECTORY 1건.
- 미검증: 운영에서 직접 이미지가 실제로 정산되는 것.
- 다음 순서: 승인 후 병합하고 Data를 배포한다.
- 검증 근거: 추가 직전 WORK_STATUS 205306 bytes, SHA256 A231D3AA7A8119A44FF0E06ADA738DD202DC34D4FE8E8916450C3333710DD002.

### 2026-12-24 — 직접 이미지 비용 정산 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #62를 병합(main bd24777)하고 Data만 2026-12-23T22:55:06Z(07:55 KST)에 교체했다. 22:55:14Z에 healthy였다.
- 배포본: media-bridge-data 0.1.0-sinsan-bd24777, media-bridge-control 0.1.0-sinsan-77b95ba(변경 없음). overlay는 서버 accounting-bd24777/compose.u12-accounting.yaml이다.
- 복귀: policy-77b95ba/compose.u12-accounting.yaml(Data와 Control 모두 77b95ba). DB 구조 변경이 없어 되돌려도 자료는 남는다. 자동으로 만든 예산 행이 남으면 이전 코드도 그 키의 비용을 계산하며, 단가가 없거나 사용량이 불명확한 요청은 거절한다. 조직·프로젝트가 빈 예산 행에 Eoul 표가 오면 이전 코드는 거절한다.
- 검증: 이전 이미지와 코드 파일 2개(accounted_v2.py, provider_accounting.py)와 설치 정보만 달랐다. 10초 동안 연결이 없는 것을 확인한 뒤 교체했다. 재시작 0, 오류 로그 0. 공급자·경로·단가·예산·설정 버전 14·변환 기록 33건은 전과 같다. 글자 읽기와 사진 설명의 단가가 모두 유효하다. 키 없는 요청은 401이다.
- 미검증: 교체 후 운영 요청의 실제 성공과 직접 이미지의 실제 정산. 교체 직후라 아직 요청이 없었다.
- 다음 순서: 다음 직접 이미지가 들어오면 client-xeRxvwXZBfQnRGsI의 예산 행과 SETTLED 기록을 확인한다.
- 검증 근거: 추가 직전 WORK_STATUS 207742 bytes, SHA256 0FBA01E1B66CEC7C59A44B2C942E0FC1335CFB682CD967D03C94BBF699FAEE1A.

### 2026-12-24 — 직접 이미지 정산 확인과 prepare·MCP 정책 차단

- 재개 요약: 담당 어울(Claude Code). 운영에서 직접 이미지 2건의 정산을 확인했다. 이어서 /v1/prepare와 MCP v1(/mcp)이 지역·등급을 대조하지 않던 빈틈을 고쳤다. 코드는 claude/prepare-mcp-media-policy 브랜치에 있으며 커밋·병합·배포 전이다.
- 정산 확인(운영 Data bd24777): Eoul이 신산님 승인으로 보낸 2건이 모두 200이다. 일반(2026-12-24T00:55:33Z)은 5,221 micros, 스트리밍(00:55:38Z)은 5,209 micros다. OCR 2건과 VISION 2건이 모두 SETTLED이고 사용량×단가와 같다. client-xeRxvwXZBfQnRGsI의 예산 행은 한도 없이 자동으로 생겼고 사용액 10,430, 보류 0이다. 오류 로그 0, 재시작 0. Eoul의 스트리밍 응답도 text/event-stream으로 정상이라고 Eoul이 알려 왔다.
- 변경: 이미지·PDF가 있는 /v1/prepare와 /mcp 도구 3개(prepare_for_model, extract_image_context, analyze_error_image)도 직접 경로와 같은 두 헤더를 요구한다. 맞지 않으면 외부 호출 전에 media_policy_denied로 거절한다(prepare는 403, MCP는 도구 결과의 error). 글자만 있으면 그대로다. 테스트 랩은 prepare에도 헤더를 보내고, Adapter 클라이언트에는 media_region과 media_security_grade 설정을 추가했다.
- 영향: 남아 있는 운영 프록시 기록에 /v1/prepare와 /mcp 호출은 0건이다. Eoul이 쓰는 /mcp/v2와 직접 경로의 동작은 그대로다. 개인용 프로그램(media_bridge_local)은 별도 코드이며 고치지 않았다.
- 배포할 때: Data와 Control을 함께 교체한다. Data만 바꾸면 테스트 랩의 이미지 미리보기가 거절된다.
- 검증(가짜 공급자): 새 정책 시험 67건 중 거절 64건이 수정 전 실패했고 수정 후 모두 통과했다. 수정 전에는 이미지 24경우가 실제로 외부 호출까지 갔고, 수정 후 거절 64경우의 외부 호출은 0건이다. 분석 도구 16경우와 PDF는 시험 환경에서 다른 이유로도 막히므로 거절 코드로만 확인했다. 전체 986 PASS, 7 SKIP, 3 FAIL(Windows os.O_DIRECTORY, 기존과 같음). Ruff 통과, mypy는 같은 O_DIRECTORY 1건.
- 미검증: 운영에서의 거절과 테스트 랩 이미지 미리보기.
- 다음 순서: 승인 후 병합하고 Data와 Control을 배포한다.
- 검증 근거: 추가 직전 WORK_STATUS 209424 bytes, SHA256 78D3D1A0D5FA3A1846D36EF5A2D06CC333574B4905C971EA0858CDDD367064DE.

### 2026-12-24 — prepare·MCP 정책 차단 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #64를 병합(main a588501)하고 Data와 Control을 2026-12-24T01:22:50Z(10:22 KST)에 함께 교체했다. 01:23:09Z에 둘 다 healthy였다.
- 배포본: media-bridge-data와 media-bridge-control 모두 0.1.0-sinsan-a588501. overlay는 서버 prepare-policy-a588501/compose.u12-accounting.yaml이다.
- 복귀: accounting-bd24777/compose.u12-accounting.yaml(Data bd24777, Control 77b95ba)로 두 서비스를 함께 되돌린다. DB 구조 변경은 없다.
- 교체 과정: 글자 요청 묶음이 이어지고 있어 약 7분 기다렸고, 10초 동안 연결이 없는 것을 확인한 뒤 교체했다. 교체 직전 약 8분의 글자 요청 111건은 모두 200이고 교체 전후 50x는 없다.
- 검증: 이전 이미지와 예상한 코드 파일과 설치 정보만 달랐다. 재시작 0, 오류 로그 0. DB 버전·공급자·경로·단가·예산·설정 버전·호출 기록 수는 전과 같다. 운영 컨테이너의 판정은 GLOBAL+INTERNAL 이미지와 글자만 있는 요청은 허용, KR·CONFIDENTIAL·헤더 없음·지역 중복은 media_policy_denied다. Control이 보내는 헤더도 GLOBAL·INTERNAL이다. 키 없는 /v1/prepare, /mcp, /mcp/v2, /v1/chat/completions는 401이다.
- 미검증: 교체 후 키로 보낸 요청의 실제 성공(교체 직후라 아직 없음), 키로 이미지를 보내 받는 실제 거절, 테스트 랩의 이미지 미리보기.
- 검증 근거: 추가 직전 WORK_STATUS 211978 bytes, SHA256 285E6BA9F111287F6F47E98B2FC600F975BA4A9CFC19EA13289065CCDF5EF762.

### 2026-12-24 — 이전 대화 이미지 제한 해제(병합·배포 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 요청("이전 대화 이미지 제한 해제 진행")으로 /v1/chat/completions와 /v1/responses가 이전 대화의 이미지·PDF도 처리하게 고쳤다. 로컬 브랜치 claude/history-images에만 있고 운영은 a588501 그대로다.
- 변경: 이전 user 메시지의 이미지·PDF를 있던 자리에서 텍스트로 바꾸고 나머지 대화는 그대로 모델에 보낸다. 지역·등급 헤더 대조는 이전 대화 이미지에도 적용한다. 대화 전체에서 32개까지다.
- 함께 고친 문제: 새 이미지를 보내면 앞선 글자 대화가 모델에 전달되지 않고 빠졌다(도구 호출이 있는 대화는 예외). 이제 유지한다.
- 계속 거절: user가 아닌 메시지나 도구 결과에 든 이미지, previous_response_id와 함께 보낸 이전 대화 이미지는 unsafe_history_media다. 이전 이미지 하나라도 변환하지 못하면 요청 전체를 거절한다.
- 영향: 결과를 저장하지 않으므로 이전 이미지도 요청마다 다시 변환한다. 최근 운영 이미지 2건은 장당 약 5,200 micros였다. 이미지를 차례로 처리하므로 대화에 이미지가 많으면 프록시 대기 115초를 넘을 수 있다. 개인용 프로그램(media_bridge_local)은 고치지 않았다.
- 검증(가짜 공급자): 새 시험 15건 중 13건이 수정 전 실패했고 수정 후 모두 통과했다. 나중에 PDF 시험 1건을 더했다. 정책 거절 6경우의 외부 호출은 0건이다. 전체 1002 PASS(PDF 시험은 따로 실행), 7 SKIP, 3 FAIL(Windows os.O_DIRECTORY, 기존과 같음). Ruff, mypy 통과.
- 미검증: 운영에서 이전 대화 이미지가 있는 실제 요청, 이미지가 많은 대화의 처리 시간.
- 다음 순서: 승인 후 병합하고 Data를 배포한다. Eoul이 이전 대화 이미지를 직접 경로로 보내는지는 확인하지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 213681 bytes, SHA256 785E321559218379BC7568C6C6D141093DD91E765BF3FAEFD27F8054B7F611C8.

### 2026-12-24 — 이전 대화 이미지 제한 해제 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #66을 병합(main ee2f133)하고 Data를 2026-12-24T04:06:46Z(13:06 KST)에 교체했다. 04:06:54Z에 healthy였다. Control은 a588501 그대로다.
- 배포본: media-bridge-data 0.1.0-sinsan-ee2f133. overlay는 서버 history-images-ee2f133/compose.u12-accounting.yaml이다.
- 복귀: prepare-policy-a588501/compose.u12-accounting.yaml로 Data만 되돌린다. DB 구조 변경은 없다. 되돌리면 이전 대화 이미지는 다시 거절된다.
- 교체 과정: 글자 요청 묶음이 이어져 첫 시도는 8분 뒤 교체 없이 끝냈다. 두 번째 시도에서 약 5분 반 기다려 10초 동안 연결이 없는 것을 확인하고 교체했다. 03:52Z부터 교체까지 글자 요청 144건은 모두 200이다.
- 검증: 이전 이미지와 openai_responses.py, transaction.py, 설치 정보만 달랐고 설정 차이는 이미지 태그 한 줄이다. 재시작 0, 오류 로그 0. DB 버전·공급자·경로·단가·예산·설정 버전·호출 기록 수는 전과 같다. 운영 컨테이너 안에서 외부 호출 없이 이전 user 이미지는 받고 모델 답변 속 이미지는 unsafe_history_media로 거절하는 것을 확인했다. 키 없는 /v1/responses, /v1/chat/completions, /mcp/v2는 401이다.
- 미검증: 교체 후 키로 보낸 요청의 실제 성공(교체 직후라 아직 없음), 이전 대화 이미지가 있는 실제 요청, 이미지가 많은 대화의 처리 시간.
- 검증 근거: 추가 직전 WORK_STATUS 215846 bytes, SHA256 7652EF1694F01742E6DF777D4C6566F9C64A6136A05D0F8D401C190420D933C9.

### 2026-12-24 — 이미지 동시 변환(병합·배포 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 요청("동시 변환 진행")으로 한 요청의 이미지·PDF를 4개까지 동시에 변환하게 고쳤다. 로컬 브랜치 claude/parallel-images에만 있다. 운영은 Data ee2f133, Control a588501 그대로다.
- 이유: 한 장씩 처리하면 장당 약 3.2초(운영 평균 OCR 1.29초, VISION 1.88초)라 32장에 약 100초가 걸려 프록시 대기 115초를 넘을 수 있었다.
- 변경: 직접 경로(/v1/chat/completions, /v1/responses), /v1/prepare, /mcp에 적용된다. 결과는 원래 순서대로 넣는다. 하나가 실패하면 새 호출을 시작하지 않고 이미 보낸 호출은 끝까지 기다려 정산한다.
- 그대로 둔 것: /mcp/v2(Eoul 사용)는 견적 순서대로 정산해야 하므로 한 장씩 처리한다. PDF 한 개의 쪽들도 차례로 변환한다. 개인용 프로그램(media_bridge_local)은 고치지 않았다.
- 보호: 큰 이미지를 푸는 작업은 프로세스 전체에서 2개까지만 한다. 9,500만 화소 이미지는 1개일 때 약 0.8GB, 4개를 함께 풀면 약 2.3GB를 썼다. PDF 렌더러(PDFium)는 동시 사용을 지원하지 않아 하나씩만 실행한다.
- 영향: 금액 한도를 정한 고객은 동시에 예약하는 금액이 늘어 한도 직전에서 조금 일찍 거절될 수 있다. 기본값인 무제한에는 영향이 없다. Upstage와 Anthropic의 분당 호출 한도는 확인하지 않았다.
- 검증(가짜 공급자): 새 시험 8건 중 동시 실행 시험 6건은 수정 전 실패했고 수정 후 모두 통과했다. 12장을 동시에 변환한 요청은 호출 24건이 모두 SETTLED, 남은 예약 0이다. 운영 평균 시간을 1/10로 줄인 모의 측정에서 32장은 환산 112초에서 31초가 됐다.
- 전체 시험: 1009 PASS, 7 SKIP, 4 FAIL. 3건은 Windows os.O_DIRECTORY(기존과 같음)이고, 1건(tests/personal/test_web_process.py)은 부하 중 시작 시간 초과로 따로 3회 실행해 모두 통과했다. Ruff 통과, mypy는 같은 O_DIRECTORY 1건.
- 미검증: 실제 공급자로 동시에 변환하는 것과 그때의 시간.
- 다음 순서: 승인 후 커밋·병합하고 Data를 배포한다.
- 검증 근거: 추가 직전 WORK_STATUS 217591 bytes, SHA256 B03BEE61F4400010F75E10E170B979AC5E6BC5D27BA688DEF5EA9A27835ADA4C.

### 2026-12-24 — 이미지 동시 변환 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #68을 병합(main 49a482f)하고 Data를 2026-12-24T11:34:19Z(20:34 KST)에 교체했다. 11:34:27Z에 healthy였다. Control은 a588501 그대로다.
- 배포본: media-bridge-data 0.1.0-sinsan-49a482f. overlay는 서버 parallel-images-49a482f/compose.u12-accounting.yaml이다.
- 복귀: history-images-ee2f133/compose.u12-accounting.yaml로 Data만 되돌린다. DB 구조 변경은 없다. 되돌리면 이미지를 다시 한 장씩 변환한다.
- 교체 과정: 10초 동안 연결이 없는 것을 확인하고 교체했다. 교체 뒤 확인한 게이트웨이 최근 요청 400건에 50x는 없다.
- 검증: 이전 이미지와 acquisition.py, backends.py, gate.py, pdf_pipeline.py, transaction.py, 설치 정보만 달랐고 설정 차이는 이미지 태그 한 줄이다. 재시작 0, 오류 로그 0. DB 버전·공급자·경로·단가·예산·설정 버전·호출 기록 수(37)는 전과 같다. 운영 컨테이너에서 동시 변환 4개, 큰 이미지 2개 제한 값을 읽어 확인했다. 키 없는 /v1/chat/completions, /v1/responses, /v1/prepare, /mcp/v2는 401이다.
- 미검증: 교체 후 키로 보낸 요청의 실제 성공(교체 직후라 아직 없음), 실제 공급자로 동시에 변환하는 것과 그 시간, Upstage와 Anthropic의 분당 호출 한도.
- 검증 근거: 추가 직전 WORK_STATUS 220023 bytes, SHA256 7751938442E78290C5E0321A2313F2756701CEA3A4BCBEA5CE71AE2A16BBA414.

### 2026-12-24 — 동시 변환 취소·시간 초과 보완과 Eoul 경로 지연 확인(병합·배포 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시로 PR #68의 취소·시간 초과 동작을 확인하고 결함을 고쳤다. 로컬 브랜치 claude/stop-abandoned-conversions에만 있고 운영은 Data 49a482f, Control a588501 그대로다.
- 판정: 이미지 지연 문제는 해결됐다고 보지 않는다. 32장 모의 측정(112초에서 31초)은 직접 경로의 정상 처리만 본 것이다. PR #68은 /mcp/v2에 적용되지 않으며, 실제 Claude Desktop 이미지 요청의 지연은 아직 측정하지 못했다.
- 찾은 결함(운영 49a482f에 있음): 직접 경로와 /v1/prepare, /mcp에서 이미지 9장을 변환하는 중 연결을 끊으면 이미 보낸 4건에서 멈추지 않고 18건을 모두 보냈다. 서버 안에서 변환 작업이 취소되면 보낸 호출이 끊겨 정산되지 않고 임시 파일도 지우지 않았다.
- 고친 내용: 연결이 끊기면 새 공급자 호출과 모델 요청을 보내지 않는다. 이미 보낸 호출은 끝까지 기다려 정산하고 임시 파일을 지운다.
- 검증(실제 서버 프로세스와 소켓, 임시 PostgreSQL 16, 가짜 공급자): 네 경로에서 OCR 중과 사진 설명 중에 각각 끊어 8건 PASS. 보낸 호출은 모두 SETTLED, 남은 예약 0, 임시 파일 0, 모델 요청 0. 공급자 시간 초과 1건은 HOLD로 남고 같이 보낸 3건은 SETTLED, 새 호출 0. 내부 취소 1건 PASS.
- 전체 시험: 1020 PASS, 7 SKIP, 3 FAIL(Windows os.O_DIRECTORY, 기존과 같음). Ruff, mypy 통과.
- /mcp/v2 동작(임시 시험, 8장): 2장째에서 연결을 끊어도 8장을 모두 변환하고 전액 정산했으며 임시 파일은 0이다. 결과는 요청한 쪽에 전달되지 않는다. 이번에 고치지 않았다.
- /mcp/v2 지연(운영 기록 5건, 모두 시험용 키, 이미지 18~29 KB): 티켓 접수부터 모델 요청 시작까지 OCR만 1장 2.10초, OCR과 사진 설명 1장 4.42초와 4.44초, 2장 6.21초, 8장 26.13초. 모델 구간은 0.41~1.09초다. 8장은 공급자 호출 합계 25.76초가 거의 전부다. 두 서버 시계 차이는 보정하지 않았다.
- Eoul 담당 회신(2026-12-24): 실제 Claude Desktop에서 온 이미지 변환 기록은 없다. 견적과 변환을 합친 제한은 60초이고, 넘으면 연결을 끊고 재시도하지 않으며 예약은 다음 정산 요청 때까지 보류된다. 이미지를 받는 모델을 고르면 Bridge 변환을 거치지 않거나 Bridge의 /v1/chat/completions로 간다.
- 미검증: 실제 Claude Desktop 이미지 요청의 전체 시간, 큰 사진 8장이 60초 안에 끝나는지, 실제 공급자로 하는 동시 변환. 이 PC의 Claude Desktop은 지금 Eoul이 아닌 일반 모드라 측정하려면 모드를 바꾸고 앱을 다시 시작해야 한다. 컨테이너가 강제로 종료되면 진행 중이던 호출은 정산되지 않는다.
- 다음 순서: 승인 후 병합하고 Data를 배포한다. 이어서 Claude Desktop 실측과 /mcp/v2 지연 개선을 정한다.
- 검증 근거: 추가 직전 WORK_STATUS 221624 bytes, SHA256 0FA5829E2C7D1BBD7A7036BC40AC9FDA089FA275ACE70865F5E17ACD86985780.

PMO-REVIEW MB-CANCEL-1 design {"basis": "29f4b5dc41ffda38a1988746adc64139eb3b23e7f4722360353a615436d06a86", "reviewer": "어울(Claude Code, Project Main)", "checks": {"goal": ["PASS", "DESIGN §4.3", "요청자가 떠난 뒤 비용이 늘지 않고 보낸 호출은 정산되며 임시 파일이 남지 않는 것을 결과로 정함"], "actions": ["PASS", "DESIGN §4.3 표", "요청자 조작은 연결 끊기 하나뿐이고 나머지 두 상황은 자동 처리"], "automation": ["PASS", "DESIGN §4.3 표 네 번째 열", "중단, 정산, 삭제를 모두 제품이 하며 별도 취소 요청을 요구하지 않음"], "defaults": ["N/A", "DESIGN §4.3", "새 설정이나 한도를 만들지 않음. 항상 적용되는 동작"], "access": ["PASS", "DESIGN §4.3, §5 API 키·tenant", "기존 인증과 지역 정책을 그대로 쓰며 권한을 추가하지 않음"], "recovery": ["PASS", "DESIGN §4.3 표 다섯 번째 열", "재요청, HOLD 대조, 강제 종료 한계를 적음"], "ui": ["N/A", "DESIGN §4.3", "화면이 없는 호출 경로 동작이라 시안 대상이 아님"]}}

PMO-REVIEW MB-CANCEL-1 plan {"basis": "59727c1bf92a00c8d5110e68959a3e3ec93c4f22df7a3cdeada8a277e342f7bc", "reviewer": "어울(Claude Code, Project Main)", "checks": {"coverage": ["PASS", "WORK_PLAN MB-CANCEL-1", "설계의 세 상황이 각각 시험으로 이어짐"], "dependencies": ["PASS", "WORK_STATUS 이미지 동시 변환 병합·배포", "PR #68이 main과 운영에 반영됨. 해당 업무에는 PMO-REVIEW 기록이 없고 당시 배포 검증 기록으로 대조함"], "acceptance": ["PASS", "WORK_PLAN MB-CANCEL-1 GREEN", "새 호출 0, SETTLED, 예약 0, 파일 0으로 수치 기준을 둠"], "tests": ["PASS", "WORK_PLAN MB-CANCEL-1 RED·시험", "수정 전 실패하는 시험과 시간 초과, 내부 취소 시험을 포함"], "readiness": ["PASS", "2026-12-24 신산님 지시와 병합·배포 승인", "취소 동작 확인 지시와 이번 수정의 병합·배포 승인을 받음. 설계·계획 항목은 구현 뒤에 보완해 사후 검수함"]}}

PMO-REVIEW MB-CANCEL-1 implementation {"basis": "5974dfc5fafe68072e539d7d350d1d7c2c625bceec01410b718f3d1207df0a15", "reviewer": "어울(Claude Code, Project Main)", "checks": {"flow": ["PASS", "app.py _noticing_disconnect, gate.py extract_contexts", "실제 소켓 끊김이 감지되어 변환 중단까지 이어지는 것을 네 경로 시험으로 확인"], "controls": ["PASS", "test_abandoned_conversions.py", "연결을 끊는 것만으로 동작하고 다른 조작이 없음"], "defaults": ["N/A", "git diff 49a482f", "이번 변경에 설정값 추가 없음"], "hardcoding": ["PASS", "git diff 49a482f", "이번 변경에 새 한도 없음. 적용 경로 목록은 API 계약. 동시 4개 상수는 PR #68에서 들어온 값으로 설정화 여부를 별도 결정 대상으로 남김"], "access": ["PASS", "app.py DataPlaneAuthMiddleware", "인증과 요청 제한을 통과한 뒤에만 감지가 시작되고 정책 시험이 그대로 통과"], "login": ["N/A", "git diff 49a482f", "로그인 기능을 건드리지 않음"], "core": ["PASS", "test_abandoned_conversions.py 9건, test_parallel_images.py 8건", "수정 전에는 9장의 18건을 모두 보냈고 수정 후 보낸 건에서 멈춤. 공급자는 가짜이며 실제 공급자 호출은 범위 밖"]}}

PMO-REVIEW MB-CANCEL-1 integration {"basis": "b47a676346b3fb0f1c8c3f85c6db255a4bec27b79442507795c815b38092a81b", "reviewer": "어울(Claude Code, Project Main)", "checks": {"outcome": ["PASS", "test_abandoned_conversions.py, 운영 프록시 설정 조회", "끊긴 뒤 새 호출과 모델 요청 0건. 운영 프록시는 proxy_ignore_client_abort off라 끊김을 전달함. 운영에서 실제로 끊어 보는 시험은 하지 않음"], "usability": ["PASS", "test_abandoned_conversions.py", "일반 호출 키와 기본 설정으로 시험했고 호출자가 바꿀 것이 없음"], "recovery": ["PASS", "시간 초과 시험, 내부 취소 시험", "시간 초과는 해당 건만 HOLD, 나머지는 정산되고 오류 코드가 전달됨"], "persistence": ["PASS", "임시 PostgreSQL의 정산 표 재조회", "서버 종료 뒤 다시 읽어 SETTLED와 남은 예약 0을 확인"], "regression": ["PASS", "WORK_STATUS 전체 시험 기록", "1020 PASS, 7 SKIP. 실패 3건은 이전부터 있던 Windows os.O_DIRECTORY 문제로 새 실패 없음"]}}

### 2026-12-24 — 동시 변환 취소·시간 초과 보완 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #70을 병합(main 7cd521e)하고 Data를 2026-12-24T12:45:10Z(21:45 KST)에 교체했다. 12:45:17Z에 healthy였다. Control은 a588501 그대로다.
- 배포본: media-bridge-data 0.1.0-sinsan-7cd521e. overlay는 서버 stop-abandoned-7cd521e/compose.u12-accounting.yaml이다.
- 복귀: parallel-images-49a482f/compose.u12-accounting.yaml로 Data만 되돌린다. DB 구조 변경은 없다. 되돌리면 연결이 끊긴 뒤에도 남은 이미지를 모두 변환하는 결함이 돌아온다.
- 병합 전 검수: 새 PMO 검수 절차에 따라 MB-CANCEL-1의 설계·계획·구현·통합 판정을 기록하고 merge 검사 PASS를 확인했다. 설계·계획 항목은 구현 뒤에 보완한 사후 검수다. 작업 폴더의 미추적 .serena/ 때문에 검사가 막혀 같은 커밋의 깨끗한 복제본에서 검사했다.
- 검증: 이전 이미지와 gate.py, app.py, 설치 정보만 달랐고 설정 차이는 이미지 태그 한 줄이다. 재시작 0, 오류 로그 0. DB 버전·공급자·경로·단가·예산·설정 버전·호출 기록 수(37)는 전과 같다. 배포 이미지를 네트워크 없이 따로 띄워 9장 변환 중 연결 끊김과 내부 취소를 시험했고, 둘 다 보낸 4건만 끝나고 새 호출 0, 임시 파일 0이었다. 키 없는 다섯 경로는 401이고 교체 뒤 키로 보낸 글자 요청 2건은 200이다.
- 미검증: 운영에서 실제로 연결을 끊은 이미지 요청, 실제 공급자로 하는 동시 변환, 실제 Claude Desktop 이미지 지연.
- 남은 문제: /mcp/v2는 한 장씩 처리하고 연결이 끊겨도 끝까지 변환해 정산한다. 동시 변환 수 4는 설정이 아닌 코드 상수다. 지연 문제는 해결로 판정하지 않는다.
- 검증 근거: 추가 직전 WORK_STATUS 229358 bytes, SHA256 CA9C6A05DB4213D618C6E71364E00F8B9DC3BAA448310E3481B3C316BEA59310.

PMO-REVIEW MB-V2-PARALLEL-1 design {"basis": "0fd211e7ee51af6a7959875e84cd994366decc2080141a70d800151e3ffbfbd4", "reviewer": "어울(Claude Code, Project Main)", "checks": {"goal": ["PASS", "DESIGN §4.4", "Eoul 경로의 여러 장 처리 시간을 줄이고 떠난 요청의 비용을 멈추는 것을 결과로 정함"], "actions": ["PASS", "DESIGN §4.4 표", "견적 승인과 연결 끊기만 요청자에게 남고 동시 수 변경은 선택 사항"], "automation": ["PASS", "DESIGN §4.4 표 네 번째 열", "순서 맞춤, 중단, 정산, 영수증 발행을 제품이 처리"], "defaults": ["PASS", "DESIGN §4.4 세 번째 행", "설정이 없어도 4로 동작하고 근거와 한계, 1~16 범위를 적음"], "access": ["PASS", "DESIGN §4.4, accounted_v2.py _claim", "서명 견적·표와 권한 검사를 그대로 쓰고 견적 단계는 한 번만 사용"], "recovery": ["PASS", "DESIGN §4.4 표 다섯 번째 열", "영수증 조회, 새 키 재요청, HOLD, 429 대응을 적음"], "ui": ["N/A", "DESIGN §4.4", "화면이 없는 호출 경로"]}}

PMO-REVIEW MB-V2-PARALLEL-1 plan {"basis": "5095a06a38bc69e981e605f792bf0cc25235e973e82ecabbc6d2a61913447de4", "reviewer": "어울(Claude Code, Project Main)", "checks": {"coverage": ["PASS", "WORK_PLAN MB-V2-PARALLEL-1", "설계의 세 상황이 각각 시험으로 이어짐"], "dependencies": ["PASS", "WORK_STATUS PMO-REVIEW MB-CANCEL-1", "선행 업무가 complete·merge 판정과 운영 배포까지 끝남"], "acceptance": ["PASS", "WORK_PLAN MB-V2-PARALLEL-1 GREEN", "호출 수, 정산 상태, 예약, 파일, 영수증 자리를 수치로 정함"], "tests": ["PASS", "WORK_PLAN MB-V2-PARALLEL-1 RED·시험", "순차 처리, 중단 안 됨, 자리 어긋남, 설정 없음을 먼저 실패로 확인"], "readiness": ["PASS", "2026-12-24 신산님 개선 진행 지시", "지연·취소·동시 수 설정을 함께 고치는 제안에 승인을 받음. 병합과 배포는 따로 승인받음"]}}

### 2026-12-24 — MB-V2-PARALLEL-1: `/mcp/v2` 동시 변환과 취소(병합·배포 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시("개선 진행")로 브랜치 claude/accounted-parallel-images에서 구현하고 시험했다. 커밋·PR·병합·배포는 하지 않았다. 다음은 신산님 승인 뒤 커밋, 구현·통합 검수 기록, PR, 병합, Data 배포다.
- 변경: 여러 장을 한 번에 넘겨 기본 4장씩 동시에 변환한다. 호출마다 견적의 자기 이미지·단계 자리를 한 번만 쓴다. 연결이 끊기면 새 호출을 멈추고 보낸 호출을 정산한 뒤 영수증을 바로 만든다. 요청 작업이 서버 안에서 취소돼도 영수증을 끝까지 만든다. 동시 변환 수는 MEDIA_BRIDGE_PARALLEL_MEDIA(기본 4, 1~16)로 바꾼다.
- 계약: 견적·표·영수증 형식은 그대로다. Eoul은 영수증의 n번째 호출이 견적의 n번째 단계인지 검사하므로, 보내지 않은 앞 단계를 금액 0의 RELEASED로 적는다. Eoul 코드는 바꾸지 않았다.
- 검증: 수정 전 새 시험 14건이 실패했다. 그중 2건(함께 기다리는 요청자, 서버 안 취소)은 시험 자체의 오류도 있어 구현과 함께 고쳤으므로 수정 전 실패 근거로는 12건만 쓴다. 수정 후 전체 1033 PASS, 7 SKIP, 3 FAIL이며 실패 3건은 이전부터 있던 Windows os.O_DIRECTORY 문제다. Ruff와 mypy 오류 0. 8장 모의 비교(OCR 2.0초, 설명 1.27초로 고정)는 순차 29.31초, 동시 4장 9.0초였다.
- 미검증: 실제 공급자의 동시 처리와 분당 한도, 실제 Claude Desktop 지연, 60초 안 완료. 모의 결과로 지연 해결을 판정하지 않는다. 영수증 자리 검사는 eoul-gateway b1bae66e의 규칙을 시험에 옮겨 확인했고 Eoul 실제 코드로 실행한 것은 아니다.
- 동작 변화: 견적 없는 prepare_for_model은 요청자가 모두 떠나면 멈추므로, 끊긴 뒤 같은 키로 결과를 받아 가던 동작은 변환이 이미 끝난 경우에만 된다.
- 검증 근거: 추가 직전 WORK_STATUS 233412 bytes, SHA256 1D4E1C06FE66491DF95C20D6450A7E3129ED2A7116CF5843B19CF108FD7B65BF.

### 2026-12-24 — MB-V2-PARALLEL-1 병합·배포

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·배포 진행")으로 PR #72를 병합(main cc236b8)하고 Data를 2026-12-24T13:44:05Z(22:44 KST)에 교체했다. 13:44:14Z에 healthy였다. Control은 a588501 그대로다.
- 배포본: media-bridge-data 0.1.0-sinsan-cc236b8. overlay는 서버 accounted-parallel-cc236b8/compose.u12-accounting.yaml이다. MEDIA_BRIDGE_PARALLEL_MEDIA는 넣지 않아 기본값 4로 동작한다.
- 복귀: stop-abandoned-7cd521e/compose.u12-accounting.yaml로 Data만 되돌린다. DB 구조 변경은 없다. 되돌리면 /mcp/v2가 다시 한 장씩 변환하고 연결이 끊겨도 끝까지 변환한다.
- 교체 중 실패: 13:44:09Z에 글자 요청 4건이 502로 실패했다. 10초 동안 연결이 없는 것을 확인하고 교체했지만 새 프로그램이 접속을 받기까지 약 4초 사이에 요청이 들어왔다. 새 코드의 오류는 아니다. Data가 한 개뿐인 지금 방식으로는 교체 때 다시 생길 수 있다.
- 검증: 이전 이미지와 바뀐 코드 7개 파일, 설치 정보만 달랐고 설정 차이는 이미지 태그 한 줄이다. 재시작 0, 오류 로그 0. DB 버전·공급자·경로·단가·예산·설정 버전·호출 기록 수(37)는 전과 같다. 배포 이미지를 네트워크 없이 따로 띄워 8장이 4장씩 순서대로 처리되고, 연결이 끊긴 뒤에는 보낸 4건 외에 새 호출이 없음을 확인했다. 이 확인은 교체를 기다리는 동안 했다. 키 없는 다섯 경로는 401이고 교체 뒤 실제 글자 요청 4건은 200이다.
- 검수: PMO 검수 지침이 신산님 명시 호출 전용으로 바뀌어 MB-V2-PARALLEL-1의 구현·통합 판정은 기록하지 않았다. 위 항목의 "구현·통합 검수 기록" 예정은 취소한다. 설계·계획 판정은 바뀌기 전에 남긴 것이다.
- 미검증: 운영의 /mcp/v2 이미지 요청, 실제 공급자의 동시 처리와 분당 한도, Claude Desktop 실제 지연. 지연 문제는 해결로 판정하지 않는다.
- 검증 근거: 추가 직전 WORK_STATUS 235611 bytes, SHA256 50633067B691AEEF55AE09926703B65E58BF6A369E1FB204E9FB543E264BCEBC.

### 2026-12-25 — 운영 /mcp/v2 이미지 지연 실측 (1장·2장·8장·큰 사진 8장)

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("시험 진행", "유료 호출 승인해")으로 Eoul 세션이 01:15 KST에 4건을 한 번씩 보냈고 모두 성공했다. Bridge Data는 cc236b8, Eoul은 d198f4fb다. 다음은 Claude Desktop 실제 경로 측정이며 신산님 결정 대기다.
- 결과(Eoul 전체 시간 / 견적 뒤 변환 요청에서 응답까지 / 12월 23일 전체 시간): 1장 6.66초 / 4.25초 / 6.3초. 2장 5.04초 / 3.73초 / 7.5초. 8장 10.20초 / 8.01초 / 27.3초. 큰 사진 8장(4032x3024, 장당 약 1.9MB, 본문 19.2 MiB) 14.71초 / 11.88초 / 이전 값 없음.
- Bridge 대조(읽기 전용): 공급자 호출 38건 모두 HTTP 200, CONFIRMED_SUCCESS, SETTLED. 동시 호출은 가장 많을 때 1, 2, 4, 4건이었다. 8장은 호출 시간 합계 26.84초를 7.93초에, 큰 사진 8장은 41.12초를 11.05초에 끝냈다. 순서 번호는 견적과 같다. 비용은 5,226 / 10,430 / 41,745 / 44,178 µ$(합계 101,579)로 Eoul 값과 같고 남은 예약은 0이다. 재시작 0, 오류 로그 0, 남은 임시 파일 0.
- 판정: /mcp/v2의 이미지 8장 지연은 개선됐고 이번 시험에서는 60초 안에 끝났다. 분당 한도 거절(429)은 없었다. 건마다 한 번만 재서 편차는 모른다.
- 정확도(Eoul 전달): 숫자 19/19, 색·도형까지 18/19. 8장의 마지막 이미지에서 갈색 사각형을 빨간 사각형으로 답했다. Bridge는 설명 원문을 저장하지 않아 어느 단계에서 바뀌었는지 확인할 수 없다.
- 조건 차이: 1·2·8장은 12월 23일과 같은 코드로 다시 만든 이미지다. 임시 시험용 키는 Eoul이 발급하고 바로 폐기했다. bridge-roundtrip-test는 허용 모델이 uss/solar-pro4뿐이고 이 모델은 이제 이미지를 직접 받아 /mcp/v2를 타지 않으므로 이 시험에 쓸 수 없다.
- 미검증: Claude Desktop 실제 이미지 요청. claude-mb-pro4가 uss/solar-pro4로 이어지면 /mcp/v2가 아닌 직접 경로를 타므로 이번 값을 Desktop 시간으로 볼 수 없다. 여러 요청이 동시에 올 때와 32장 직접 경로의 실제 시간도 재지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 237863 bytes, SHA256 58F89E002D84CFBEB30A0B2B87CB99A56B68E0F55ADE34F42BC43BE1DD0C3EF3.

### 2026-12-25 — Data 교체 중 요청 끊김 개선(병합·운영 적용 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시("1번부터 차례대로 진행해")의 2번 작업이다. 브랜치 claude/data-replace-without-gap에 deploy/scripts/replace-data.sh와 사용법을 추가했다. 커밋·병합·운영 적용은 하지 않았다. 다음은 승인 뒤 운영 Data를 같은 버전으로 한 번 교체해 확인하는 것이다. 1번(Claude Desktop 두 모델의 이미지 경로)은 Eoul 회신으로 확인했다.
- 원인: 2026-12-24 교체 때 새 프로그램이 접속을 받기까지 약 4초 동안 프록시가 갈 곳이 없어 4건이 502로 실패했다.
- 방법: 새 버전을 임시로 하나 더 띄워 같은 이름으로 요청을 받게 하고, 그동안 기존 컨테이너를 교체한 뒤 임시 컨테이너를 지운다. 프록시 설정과 제품 코드는 바꾸지 않는다.
- 시험에서 찾아 고친 것: 임시 컨테이너를 지운 뒤 사라진 주소를 기다리는 요청이 90초 걸려, 주소를 잠시 맡는 컨테이너를 추가했다. 멈추는 순간 접속만 되고 처리 전이던 요청이 끊겨 1,018건 중 1건이 502였고, 멈추기 전에 iptables로 새 접속만 거절하게 했다(멈춤 6회 반복에서 거절 없음 502 1건, 거절 있음 6,282건 모두 200). 설정이 같으면 교체되지 않아 항상 교체하게 했다.
- 로컬 최종 시험(WSL Docker, nginx와 가짜 uvicorn 서버, 짧은 요청과 20초짜리 긴 요청, 교체 전부터 끝난 뒤까지): 기존 방식은 502가 134건이었다. 최종 스크립트는 1,280건 모두 200이고, PC 부하가 높은 상태에서 짧은 요청의 최대 시간은 7.13초였다. 정상으로 뜨지 않는 버전을 넣으면 기존 컨테이너를 그대로 두고 멈춘다.
- 1번 확인(Eoul 정책 298세대와 코드 d198f4fb, 읽기만): claude-eoul-4는 solar-pro4이고 이미지를 /mcp/v2로 변환한다(8장, 장당 5 MiB, 변환 60초). claude-mb-pro4는 uss/solar-pro4이고 Bridge /v1/chat/completions로 이미지를 직접 보낸다(시도당 60초). 두 모델 모두 대화에 남은 이미지를 매 요청 다시 보내며, claude-eoul-4는 매번 다시 변환하고 비용도 다시 든다. claude-eoul-4는 대화에 도구 호출이나 결과가 있으면 이미지를 400 MEDIA_UNSUPPORTED로 거절한다. Desktop 화면에서는 두 모델 모두 이미지를 시험한 적이 없다.
- 미검증: 운영 서버와 실제 Nginx Proxy Manager에서의 교체, 실제 Data 이미지로 하는 교체, 큰 본문을 보내던 요청의 재시도.
- 검증 근거: 추가 직전 WORK_STATUS 240268 bytes, SHA256 A7AC6ADEAAF989414FCCD61AD754F60E7D0CB232FE11057E96C56C6EDABDE372.

### 2026-12-25 — Data 교체 스크립트 병합·운영 확인

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("병합·운영 확인")으로 PR #75를 main에 병합하고(4f23955), 운영 Data를 같은 버전(cc236b8)으로 한 번 교체했다. 다음은 3번 Claude Desktop 이미지 실측이며, 시험 창 실행과 유료 호출은 신산님 승인 대기다.
- 교체: 2026-12-24T17:16:33Z 시작, 17:17:37Z 끝(64초). 서버의 /home/ubuntu/deploy/media-bridge/replace-data.sh는 main의 파일과 SHA256이 같다.
- 결과: 교체 전부터 끝난 뒤까지 공개 주소로 보낸 키 없는 요청 721건이 모두 예상한 401이고 502와 접속 실패는 0건이었다. 최대 응답 시간은 1.11초다. 프록시가 다른 주소로 다시 보낸 요청은 51건이고 모두 정상 처리됐다. 지난 교체에서는 약 4초 동안 4건이 502였다.
- 교체 뒤: healthy, 재시작 0, 오류 로그 0, 임시 컨테이너와 접속 거절 규칙 없음. DB 상태와 공급자 호출 75건은 교체 전과 같다. Control은 건드리지 않았다.
- 미검증: 교체하는 동안 실제 사용자 요청이 없어, 처리 중인 실제 변환 요청이 끝까지 가는 것은 로컬 시험(20초 요청)으로만 확인했다.
- 앞으로 Data 배포는 이 스크립트로 한다. 되돌릴 때도 이전 compose 파일로 같은 스크립트를 실행한다.
- 검증 근거: 추가 직전 WORK_STATUS 243050 bytes, SHA256 FE3371FE449B15E25EFDB76A03EB8EF43A376C33DECBCA4BDB56A9E628559508.

### 2026-12-25 — Claude Desktop 요청 형식(Messages API)의 이미지 지연 실측

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("시험 진행", "Eoul에 요청")으로 Eoul 세션이 03:27~03:28 KST에 공개 주소 /v1/messages(스트리밍)로 5건을 보냈고 모두 성공했다. claude-eoul-4 2장·8장은 예상한 경로를 타지 않아 보내지 않았다. 다음은 신산님이 정하실 시험용 키 bridge-roundtrip-test 폐기 여부다.
- 정정: 위 "Data 교체 중 요청 끊김 개선" 항목에 claude-eoul-4가 이미지를 /mcp/v2로 변환한다고 적은 것은 틀렸다. Eoul 정정에 따르면 지정한 모델이 이미지를 못 받으면 그 키로 쓸 수 있는 이미지 가능 모델로 먼저 보내고, 그런 모델이 없을 때만 변환한다. 도구 대화를 400으로 거절하는 것도 변환 경로에서만이다. 제한 없는 키라면 Anthropic 모델이 첫 후보라 Bridge를 거치지 않는다고 하며, 이는 Eoul이 설정과 코드로만 확인했다.
- 결과(전체 시간, 실제 처리는 모두 uss/solar-pro4와 Bridge /v1/chat/completions 직접 경로): claude-eoul-4 1장 4.29초. claude-mb-pro4 1장 3.45초, 2장 5.63초, 8장 9.49초. 도구 대화와 이미지 1장(claude-eoul-4) 4.41초이고 거절되지 않았다. 숫자 12/12, 색·도형까지 11/12(8장의 갈색 사각형을 빨강으로 답함, 지난 /mcp/v2 시험과 같은 이미지). 도구 대화는 채점하지 않았다.
- Bridge 대조: 공급자 호출 26건(이미지 13장의 OCR과 사진 설명) 모두 HTTP 200, SETTLED, 보류 0. 변환 구간은 3.61, 2.95, 4.15, 8.35, 3.03초(시험 순서대로)이고 8장의 동시 호출은 최대 4건이었다. 8장은 호출 시간 합계 29.22초를 8.35초에 끝냈다. 변환 비용은 5,211 / 5,236 / 10,472 / 41,767 / 5,227 µ$(합계 67,913)다. Eoul 모델 정산 추정은 합계 3,903 µ$다.
- 첫 글자와 전체 시간이 거의 같은 점: Bridge 코드는 공급자의 답을 받는 대로 넘기고, 운영 프록시는 이 응답을 압축하지 않아 모으는 곳을 찾지 못했다. 답이 매우 짧은 시험이라 그렇게 보였을 가능성이 있으나 긴 답으로 확인하지 않았다.
- 못 한 것: Claude Desktop 화면 시험. Claude는 자기 앱 창을 조작할 수 없어 별도 시험 창을 띄운 뒤 요청 없이 닫았다. 신산님이 Desktop에서 실제로 쓰는 키와 그 키의 claude-eoul-4 이미지 경로, 건별 편차, Desktop 자체의 표시 시간도 확인하지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 244603 bytes, SHA256 E74EE25CA66C34074917654B348159D077392369AEE1544AA40F86C9E2672536.

### 2026-12-25 — 색 오답 원인 확인, 긴 답 스트리밍과 글자 없는 사진 수정(운영 적용 전)

- 재개 요약: 담당 어울(Claude Code). 신산님 지시(색 오답 원인, 긴 답 스트리밍)로 원인을 확인하고, 스트리밍 응답에 X-Accel-Buffering: no를 넣는 수정을 브랜치 claude/stream-without-buffering에 만들었다. 신산님 승인("함께 진행")으로 글자 없는 사진 실패도 고쳤다. 다음은 main 병합, 운영 Data 교체, Eoul과 긴 답 1건·사진 1건 확인이다.
- 색 오답: 문제의 이미지(SHA-256 abee26eb…, 시험 때와 같음)의 사각형은 RGB (165, 42, 42)로 눈으로 보면 어두운 빨강이다. claude-mb-pro4에게 Bridge가 준 설명을 옮겨 적게 하니 "deep brick-red or crimson"이었다. 설명은 실제 색과 맞고, 지난 "red square"는 이 설명을 따른 답으로 보인다. 시험 정답인 갈색(CSS 이름 brown)이 애매했다. Bridge 품질 결함으로 보지 않는다. 같은 이미지를 지난 질문으로 다시 물으니 "2648 black square"였다. 그 요청의 설명은 보지 못해 어느 단계의 오류인지 확정하지 못했다.
- 테스트 랩은 글자만 읽고 사진 설명을 하지 않아 이 확인에 쓸 수 없었다(1건 호출, 답 "2648, black circle").
- 긴 답: 운영에서 조금씩 나오지 않고 몰려서 나온다. Eoul이 자기 앞단 프록시를 거치지 않고 잰 claude-mb-pro4 긴 답(2,667자, 9.6초)은 536조각이 7번에 도착했고 간격은 약 1.1~1.5초, 묶음은 78조각으로 일정했다. 프록시(nginx)가 HTTPS 버퍼 16KB를 채울 때마다 내보내는 모양과 맞는다. Eoul 앞단에도 같은 문제가 있어 Eoul이 따로 고친다.
- 수정: media_bridge_gateway/app.py의 스트리밍 응답 두 곳(/v1/chat/completions, /v1/responses)에 머리글만 추가했다. 답의 내용, 일반 응답, URL, 권한, DB는 그대로다. 새 시험 tests/gateway/integration/test_streaming_headers.py는 수정 전 2건 실패, 수정 후 3건 통과했다.
- 전체 테스트(두 수정 포함, Windows): 1,042 통과, 7 건너뜀, 4 실패. 3건과 mypy 오류 1건은 Windows에 없는 os.O_DIRECTORY 때문이며 이번에 바꾸지 않은 Control 코드다. 나머지 1건(test_parallel_images의 취소 시험)은 가짜 OCR이 0.035초 만에 끝나는 시간 경쟁이다. 수정 전 main에서도 9회 중 2회, 수정 뒤 9회 중 1회 실패했다. 시험은 바꾸지 않았다. ruff 통과.
- 앞선 로컬 시험의 한계: HTTPS 없는 nginx에서는 조각이 바로 지나가 문제가 재현되지 않았다. HTTPS로 다시 재는 시험은 임시 인증서 파일이 보안 훅에 막혀 하지 않았다.
- 새로 찾은 결함(수정): 글자가 없는 사진은 모든 경로에서 변환이 실패한다. 실제 사진 7건이 모두 ocr_failed(400)였다. OCR 업체가 200을 돌려주고 5,000 µ$가 정산된 뒤 사진 설명 전에 멈춘다. media_bridge/backends.py가 빈 결과를 invalid_response로 처리하는 것이 원인으로 보인다. 업체 응답 본문은 직접 보지 못했다. 이제 요청한 형식 content.markdown이 비어 있는 문자열이면 "글자 없음"으로 보고 사진 설명으로 넘어간다. 항목이 없거나 문자열이 아니면 전처럼 invalid_response다. 새 시험 7건 중 2건이 수정 전 실패했고 모두 통과했다.
- Bridge 대조(08:35~08:39 KST): 공급자 호출 17건(OCR 12, 사진 설명 5) 모두 HTTP 200, SETTLED, 보류 0, 합계 61,098 µ$. 이 중 35,000 µ$는 실패한 사진 7건이다. Eoul이 일부러 끊은 변환 1건도 정산됐다.
- 미검증: 머리글을 넣은 뒤 운영에서 조각이 바로 도착하는지, 사진 결함의 업체 응답 형식.
- 검증 근거: 추가 직전 WORK_STATUS 247307 bytes, SHA256 A659065CC3A287A0479D6B04A1E9C9AB8B5832F45D8EBB130130A3E19460BA0B.

### 2026-12-25 — 스트리밍 머리글과 글자 없는 사진 수정 운영 적용

- 재개 요약: 담당 어울(Claude Code). 신산님 승인("함께 진행")으로 PR #77을 main에 병합(fa373a6)하고 운영 Data를 교체했다. Eoul의 운영 재측정에서 두 문제가 모두 풀린 것을 확인했다. 이 작업에 남은 일은 없다.
- 배포: 2026-12-25 09:41:46~09:42:52 KST, replace-data.sh로 교체했다. Data 0.1.0-sinsan-fa373a6, Control 0.1.0-sinsan-a588501(변경 없음). 설정은 stream-photo-fa373a6/compose.u12-accounting.yaml이며 이전 설정과 이미지 이름만 다르다.
- 확인: 이미지 안 두 파일의 SHA256이 병합본과 같다. DB 구조, 공급자, 라우팅, 스냅샷, 단가, 예산 값은 교체 전후가 같다. 컨테이너 정상, 오류 기록 0건, 키 없는 요청 401.
- 복귀: accounted-parallel-cc236b8/compose.u12-accounting.yaml로 replace-data.sh를 실행한다. DB 변경은 없다.
- 긴 답(Eoul 측정, claude-mb-pro4, Eoul 앞단을 거치지 않음, 10:32:59 KST): 조각 574개가 571개의 서로 다른 시각에 도착했다. 첫 글자 530ms, 가장 큰 간격 150ms, 전체 15,648ms. 수정 전에는 536조각이 7번에 몰렸고 간격은 약 1.1~1.5초였다.
- 글자 없는 사진(Eoul 측정): 직접 경로 건물 1건(5,772ms), 변환 경로 건물 1건(7,423ms)과 꽃 1건(5,787ms)이 모두 200이고, 건물 답은 Eoul이 사진과 대조해 맞다고 했다. 꽃의 답은 주황색 달리아다. 수정 전에는 7건이 모두 실패했다.
- Bridge 대조: 사진 3건의 공급자 호출 6건(OCR 3, 사진 설명 3)이 모두 HTTP 200, SETTLED, 보류 0, 합계 15,657 µ$다. 오류 기록 0건.
- 미검증: 꽃 답의 정확도는 Eoul이 대조했다고 적지 않았다. "2648 black square" 답 1건은 설명이 저장되지 않아 어느 단계의 오류인지 확정할 수 없다.
- 검증 근거: 추가 직전 WORK_STATUS 251241 bytes, SHA256 45E2766225A84006CBDA9AB06E849E972F5852000448E02967C5F05D28CF07AE.

### 2026-12-25 — 가끔 실패하던 취소 시험 수정

- 재개 요약: 담당 어울(Claude Code). 신산님 지시("가끔 실패하는 취소 시험 수정 하자")로 tests/gateway/integration/test_parallel_images.py만 고쳤다. 제품 코드는 바꾸지 않았고 배포할 것도 없다. 시험용 키 bridge-roundtrip-test 폐기는 신산님 승인으로 Eoul에 요청했다. 이 키 이름의 실행 기록은 0건이고, Eoul은 신산님께 직접 확인받은 뒤 폐기한다. 앞 기록에서 미검증이던 꽃 사진의 답은 Eoul이 원본과 대조해 맞다고 확인했다.
- 원인: 가짜 OCR이 0.035~0.05초 만에 끝난다. 이미지 하나의 준비가 그보다 늦으면 취소 전에 첫 호출이 끝나고 다섯 번째 호출이 나간다. 준비를 0.08초 늦춰 재현했다.
- 수정: 취소 시험은 호출 4건의 답을 취소 뒤까지 붙잡아 둔다. 같은 원인으로 흔들리던 실패 시험 2건은 4건이 모두 시작된 뒤에 끝나게 했다. 검사 기준은 그대로다.
- 확인: 파일 전체 8건을 6회 실행해 모두 통과했다. 준비를 0.02, 0.08, 0.3초 늦춰도 고친 3건이 모두 통과했다. 임시 복사본의 제품 코드에 결함 3가지(취소 표시 누락, 보낸 호출 중단, 실패 뒤 계속 보냄)를 하나씩 넣으면 해당 시험이 실패했다. ruff 통과.
- 남은 약점: 순서를 보는 시험 3건은 이미지 준비가 0.08초 늦는 인위적인 조건에서 실패한다. 가짜 OCR이 이미지가 아니라 도착 순서로 번호를 매기기 때문이며 제품 결함의 증거는 아니다. 이번 범위가 아니라 고치지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 253288 bytes, SHA256 53539DF29485BAE99A513B7FF1A68E910ABA7F88F5D09A044DFB613ED9298D14.

### 2026-12-25 — 이미지 순서 시험 3건 보강

- 재개 요약: 담당 어울(Claude Code). 신산님 지시로 앞 항목에 남겼던 약점을 없앴다. tests/gateway/integration/test_parallel_images.py만 고쳤고 제품 코드와 운영은 그대로다. 시험용 키 bridge-roundtrip-test는 신산님 지시로 Eoul이 2026-12-25 11:34:46 KST에 폐기했다(Eoul이 DB에서 확인).
- 원인: 가짜 OCR이 이미지 내용이 아니라 도착 순서로 번호를 매겼고, 4건이 모이기 전에 앞 호출이 끝날 수 있었다.
- 수정: 이미지마다 번호를 색으로 심고 가짜 OCR이 그 색을 읽는다. 모든 호출은 4건이 시작된 뒤에 끝난다. 검사 기준은 그대로다.
- 확인: 이미지 준비를 0.08, 0.3초 늦추면 수정 전에는 3건이 실패했고, 수정 뒤에는 0.02, 0.08, 0.3초에서 파일 전체 8건이 통과했다. 늦추지 않은 실행도 6회 모두 통과했다. 임시 복사본의 제품 코드에 결함 3가지(끝난 순서로 붙임, 동시에 3건, 동시에 6건)를 하나씩 넣으면 순서 시험 3건이 모두 실패했다. ruff 통과.
- 동시 이미지 요청 대조: Eoul이 자기 쪽 수정 뒤 11:35:22 KST에 변환 2건을 동시에 보냈다. 공급자 호출 4건(OCR 2, 사진 설명 2)이 모두 HTTP 200, SETTLED, 보류 0, 합계 10,450 µ$다. 두 변환은 겹쳐 실행됐고 각각 약 4초 걸렸다. 오류 기록 0건.
- 미검증: 동시 요청 2건의 최종 답은 Eoul의 결과를 아직 받지 않았다. 시험 파일 하나만 바뀌어 전체 테스트는 다시 실행하지 않았다.
- 검증 근거: 추가 직전 WORK_STATUS 255101 bytes, SHA256 982863A0C4C95B3A108E6449D8647EADB1F8564DF632F6BCB4CFB637DF823277.

### 2026-12-25 — 현재 상황과 저장소·배포서버 정리

- 재개 요약: 담당 어울(Claude Code). 진행 중인 개발 작업은 없다. 음성 변환은 신산님 지시로 계속 보류한다(제안서 docs/superpowers/specs/2026-12-22-photo-audio-conversion-proposal.md §4). 새 작업은 신산님 지시로 시작한다.
- 운영: Data 0.1.0-sinsan-fa373a6(stream-photo-fa373a6), Control 0.1.0-sinsan-a588501(prepare-policy-a588501). 두 컨테이너 정상, 정리 뒤 최근 30분 오류 기록 0건. Data 주소는 키 없이 401, 관리 화면은 200이다.
- 앞 항목 보완: Eoul이 동시에 보낸 이미지 2건은 200이고 답도 맞았다(3184 빨간 원 6,481ms, 5729 파란 사각형 6,450ms). 앞 항목의 해당 미검증은 해소됐다.
- 저장소: main 이외의 로컬 branch 13개를 삭제했다. 모두 main에 병합된 것을 확인했다. 원격 branch는 병합할 때 자동 삭제돼 main만 있다. 추가 worktree는 없다. 도구 캐시를 지우고 test-results(시험 이미지와 결과 37MB)는 휴지통으로 옮겼다.
- 서버 이미지: Media Bridge 이미지는 29개에서 3개로 줄었다. 남긴 것은 운영 중인 2개와 복귀용 Data cc236b8이다. 일부는 이번 삭제 명령 전에 이미 없었고 지운 주체는 확인하지 못했다. 디스크 사용률은 80%에서 68%가 됐으며 다른 프로젝트의 정리도 섞인 값이다.
- 서버 파일: 쓰지 않는 이전 설정(폴더 19개와 파일 3개)은 backups/old-deploy-configs-20261225.tar.gz로 묶어 대조한 뒤 원본을 지웠다. 운영 설정, 복귀용 accounted-parallel-cc236b8, 회계 키가 연결된 u12-candidate-3b00750, secrets, DB 백업 3개는 남겼다.
- 복귀: 바로 되돌릴 수 있는 것은 Data cc236b8이다. 그보다 이전 버전과 이전 Control은 이미지가 없으므로 해당 커밋에서 다시 빌드하고 위 압축 파일의 설정을 풀어 써야 한다. 이전 항목에 적힌 복귀 명령은 그대로 실행할 수 없다.
- 삭제 완료(2026-12-25, 신산님 승인): 보관된 변경 stash preserve-before-main-fast-forward-2026-09-24(파일 내용은 모두 커밋 이력에 있음)와 서버의 /tmp/mb-login-response(34 bytes, 내용은 열지 않음)를 삭제하고 없어진 것을 확인했다. .serena는 도구 설정이라 남겼다. 이 줄은 2026-12-30에 "남긴 것"에서 고쳤으므로 이후 항목에 적힌 추가 전 크기와 SHA256은 지금 파일과 맞지 않는다.
- 검증 근거: 추가 직전 WORK_STATUS 256863 bytes, SHA256 CC1B2C58AD48E8D9A0663FE0DD5CD9294957B734B9894D9CB64AFD0A3D921456.


### 업무 매뉴얼 개편 — Media Bridge 관리 콘솔과 개인용 설정

- 담당 Codex · 문서 작업 완료. 기준 main 5775465. 업무 예제 하나로 문서 전용 경로 구성, 설정 발행, Control과 Gateway 비교, 감사·비용 확인을 연결했다. 개인용은 설정 저장, 연결 시험, 실제 앱 대조 순서다.
- 변경 파일: README.md, docs/manuals의 업무 매뉴얼·통합 Word·화면 예시 18장, user와 operator의 관련 안내. Word는 총 22쪽이며 화면별 목적, 작업 순서, 주요 항목, 완료 조건과 증상별 색인을 넣었다.
- 검증: 공개 문서·릴리스 문서 테스트 9건 통과. 링크 대상 21개와 그림 18개, Word 내부 링크 83개를 확인했다. PDF 변환 후 절 번호와 시작 쪽, 내부 이동 대상 및 표본 페이지를 확인했다. 처음 변환 시 화면 설명이 다음 쪽으로 넘어간 문제 1건은 여백과 그림 크기를 조정해 해소했다.
- 검증 범위: 로컬 UI에 예제 응답을 사용했다. 운영 설정 변경, 실제 사용자 인증, 공급자 호출과 비용 검수는 수행하지 않았다. 다음에는 메뉴·권한 변경 시 같은 예제로 화면과 절차를 함께 갱신한다.
- 기록 추가 전 WORK_STATUS 기준 259303 bytes, SHA256 394f21a4a0207f4f3888422e59dd1026a2cacfb93c2d7f3ba2583b4cfa14348c.

### 2026-12-25 — 매뉴얼 병합 확인과 저장소 정리

- 담당 Codex. 매뉴얼 PR #82를 main에 병합했다(ff1aa9b). 관리 콘솔과 개인용 설정을 업무 순서로 연결한 22쪽 통합 매뉴얼, 화면 예시 18장과 관련 안내를 반영했다. 사용자용 Word와 PDF를 보관했다.
- 기록 시작 시 원격 main과 로컬 main은 ff1aa9b로 같았다(앞섬 0, 뒤처짐 0). 양쪽에 main 외 작업 브랜치가 없었다. 앞선 정리 기록에 남았던 stash는 이번 조회에서 0건이었다.
- 전달본과 임시 PDF가 같은지 대조한 후 매뉴얼 제작용 화면 사본, 변환 프로필과 검수 이미지 등 임시 자료 4,579,254바이트를 정리했다. 미추적 .serena 설정과 개발 환경은 보존했다.
- 검증은 공개 저장소 문서와 릴리스 문서 테스트 9건 통과, 변경 범위와 공백 검사로 진행했다. 이번 변경은 작업현황 기록에 한정한다. 운영 재배포와 실제 공급자·비용 시험은 수행하지 않았다.
- 다음 조치는 화면 또는 권한이 바뀔 때 예제와 설명을 함께 점검하는 것이다. 기존 음성 변환 보류와 외부 검수의 미확인 항목은 별도로 관리한다.
- 추가 전 WORK_STATUS 260676 bytes, SHA256 25b49091c1575abe75e764e4755aed7926c990cb86ee916e193a5c33430d24f9.

### 2026-12-31 — 거절된 항목 이름 로그 배포와 400·404 원인 확인

- 담당 Claude. `/v1/responses`가 400으로 거절될 때 거절된 항목의 이름만 `gateway_rejected_fields request_id=… model=… fields=…` 한 줄로 남긴다(PR #85, 병합 `ca71a5a`). 값과 요청 본문은 남기지 않으며, 일반적인 이름 형식이 아닌 항목은 `other`로, 이름은 최대 20개까지 적는다. 응답 내용, 거절 기준, DB는 바꾸지 않았다. `/v1/chat/completions`도 같은 처리 과정에서 거절되면 남는다. 깨진 JSON과 그보다 앞 단계의 입력 형식 거절은 이름이 남지 않는다.
- 시험: 새 시험 23건 통과. 전체 1,065건 통과, 7건 건너뜀, 3건 실패. 실패 3건은 Windows에 `os.O_DIRECTORY`가 없어 나는 기존 실패다. 수정 전후 옵션 판정은 123,032개 조합에서 모두 같았다. PR에서 실행된 GitHub 자동 검사는 없었다.
- 배포: 2026-12-31 01:40:38~01:41:42(한국 시간)에 Data만 `0.1.0-sinsan-ca71a5a`로 교체했다. 설정 폴더는 `rejected-fields-ca71a5a`, 설정 차이는 이미지 버전 한 줄이다. 교체 중 키 없는 요청 48건은 모두 401 응답을 받았다. 01:50까지 재시작 0건, 실패 로그 0건, 실제 요청 433건이 200이었다. 호출한 쪽이 끊은 요청(499)이 01:47:37에 4건 있었다. 되돌릴 버전은 `fa373a6`(`stream-photo-fa373a6`)이다.
- 400의 출처: `ysna-server`의 OmniRoute가 접근 키 `sisnan`으로 보낸 요청이다. OmniRoute를 부른 프로그램과 거절된 항목은 아직 모른다. 교체 뒤 01:50까지 400이 없어, 운영 요청으로 새 로그가 남는 것은 미확인이다.
- 인증서 갱신 404의 원인: `ysna-server`의 예전 프록시에 남은 Bridge 인증서 #42, #43이 이미 `sinsan-server`로 옮긴 주소를 매시간 갱신하려다 실패한다. 운영 인증서는 2027-02-14까지 유효하고 같은 프록시의 다른 인증서는 정상 갱신됐다. #42, #43 삭제는 승인 대기이며 프록시는 바꾸지 않았다.
- 정정: 앞서 502 72건을 "형식 오류 또는 걸러짐으로 추정"이라고 보고했으나, 모두 모델 업체의 답이 정해진 형식과 달라서 난 오류(`downstream_invalid_response`)다.
- 다음 조치: 400이 다시 나면 새 로그에서 항목 이름을 확인하고, OmniRoute 설정을 고칠지 Bridge가 받을지 정한다.
- 추가 전 WORK_STATUS 262237 bytes, SHA256 d2bcf75b38c7385d8b1547d9a8d1f841f90908a980e0a8f67c13deb7e9d245e6.

### 2026-12-31 — 예전 프록시의 Bridge 인증서 #42, #43 삭제

- 담당 Claude. 신산님 승인에 따라 `ysna-server` 프록시 관리 화면에서 #42(`media-bridge.sinsan.kr`)와 #43(`media-bridge-gateway.sinsan.kr`)만 18:25(한국 시간)에 삭제했다. 바로 앞 항목의 "삭제는 승인 대기"는 이 항목으로 끝났다. 삭제 전에 두 인증서를 쓰는 사이트가 없고 2026-12-18에 만료된 것을 확인했다.
- 결과: 나머지 인증서 19개는 그대로다. 18:28 자동 갱신에서 #42, #43은 시도되지 않았다. Bridge 운영 주소 두 곳은 `sinsan-server`에서 정상 인증서로 응답했다.
- 남은 파일: 만료된 인증서라 폐기 명령이 거절되어(`Certificate is expired`) 두 인증서의 파일이 프록시 서버에 남아 있다. 쓰는 곳이 없어 그대로 두었다. 파일 내용은 열지 않았다.
- 정정: 앞 항목의 "같은 프록시의 다른 인증서는 정상 갱신됐다"는 일부만 맞다. #13, #14(예전 Bridge 시험 주소), #40(Eoul), #45, #46(dishmoa)도 매시간 갱신에 실패한다. 이 다섯 개는 삭제 승인을 받지 않아 그대로 두었다.
- 다음 조치: #13, #14는 지우려면 사용 여부 확인과 별도 승인이 필요하다. #40, #45, #46은 각 담당이 정한다.
- 추가 전 WORK_STATUS 264790 bytes, SHA256 3990352e1782aaa88f948bd3a4dd9e519d0165fd79324f2d19304417246f17a7.

### 2027-01-01 — `temperature`, `reasoning`, `include` 허용 배포와 복구

- **운영 주의:** main에는 이 변경(PR #88, 병합 `f6db37c`)이 들어 있지만 운영 Data는 이전 버전 `ca71a5a`다. 아래 문제를 고치기 전에는 main을 그대로 배포하지 않는다.
- 담당 Claude. 배경: 앞서 남긴 400 27건 이상이 모두 `uss/solar-pro4`의 세 항목 때문이었다. OmniRoute가 `reasoning_effort`를 `reasoning`으로 바꾸고 `include`를 붙여 `/v1/responses`로 보낸다. 거절된 요청은 OmniRoute가 다른 모델로 넘겼다.
- 변경: `temperature`(0~2)는 Solar에 전달하고 지원이 확인되지 않은 공급자는 호출 전에 400으로 거절한다. `reasoning.effort`(`low`, `medium`, `high`)는 `reasoning_effort`와 같게 처리한다. `reasoning.summary`와 `include`의 `reasoning.encrypted_content`는 받기만 하고 추론 내용은 돌려주지 않는다. DB, 주소, 권한은 바꾸지 않았다.
- 시험: 새 시험 30건 통과. 전체 1,097건 통과, 7건 건너뜀, 3건 실패(Windows에 `os.O_DIRECTORY`가 없어 나는 기존 실패). 정상 값까지 거절해야 통과하던 기존 시험은 잘못된 값으로 바꿨다. 답이 빈 응답은 시험하지 않았다.
- 배포: 2027-01-01 03:40:40~03:41:51(한국 시간)에 Data만 `f6db37c`로 교체했다. 설정 차이는 이미지 버전 한 줄이다.
- 결과: 400은 없어졌으나 해당 요청 4건이 모두 답을 받지 못했다. 04:30, 05:30, 05:31의 3건은 9~10초 뒤 `Provider response is invalid.`로 실패했고, 07:29의 1건은 호출한 쪽이 끊었다(499). 05:30 요청은 다음 모델로 넘어가던 중 25초 만에 끊겼다. 바로 넘어가던 400보다 나쁘고 Solar 요금도 들었을 수 있다.
- 원인(추정): Solar가 출력 한도를 추론에 모두 써서 본문 없이 `length`로 끝났고, Bridge가 빈 답을 오류로 처리했다. 근거는 셋이다. 모의 응답으로 같은 오류가 재현됐고, 실패한 응답의 크기 374 bytes가 시작 이벤트와 오류 이벤트만 있는 경우와 맞으며, OmniRoute가 Solar를 직접 부른 기록에도 2,048토큰을 모두 추론에 쓰고 답이 없는 경우가 4건 있다. Solar의 원래 응답은 저장하지 않아 직접 확인하지 못했다.
- 복구: 17:55:29~17:56:41에 `ca71a5a`(`rejected-fields-ca71a5a`)로 무중단 교체했다. 재시작 0건, 다른 서비스 변화 없음. 400은 다시 발생한다. 새 이미지와 설정 폴더 `accept-options-f6db37c`는 서버에 남겼고, 복구 전 Data 로그도 그 폴더에 있다.
- 다음 조치: 호출 프로그램에서 추론 강도를 `low`로 낮추거나 출력 한도를 2,048보다 늘려야 Solar의 답이 나온다. 호출 프로그램은 `pasu`로 추정하며 확정하지 않았다. 다시 배포하기 전에 Bridge가 출력 한도 소진을 일반 오류와 구분해 알리게 하고, 빈 답 시험을 일반·스트리밍 모두에 추가한다. 수정과 배포는 각각 승인받는다.
- 추가 전 WORK_STATUS 266225 bytes, SHA256 2b68fb3c5f08c76deaa4109c899a40d20e2530ee7646d047543806b8c3819800.

### 2027-01-01 — 출력 한도 소진을 일반 오류와 구분(미배포)

- 담당 Claude. 운영 Data는 `ca71a5a` 그대로이며 이 수정은 배포하지 않았다. 앞 항목의 운영 주의는 그대로 유효하다.
- 변경: 모델이 출력 한도를 다 쓰고 답 없이 끝나면 `downstream_output_limit`("Model used its whole output limit before answering.")으로 알린다. `/v1/responses`와 `/v1/chat/completions`의 일반·스트리밍에 모두 적용한다. 일부라도 답이나 도구 호출이 있으면 기존과 같다. 스트리밍 실패는 요청 번호, 모델 이름, 오류 코드만 로그에 남긴다. DB, 주소, 권한은 바꾸지 않았다.
- 오류로 알리는 이유: 정상 종료(`response.incomplete`)로 답하면 OmniRoute가 빈 답을 정상으로 보고 다른 모델로 넘기지 않는다.
- 새 시험 24건: 수정 전 14건 실패, 수정 후 모두 통과. 독립 검토(기존 동작, 로그·개인정보, 시험 정확성) 결함 0건. 모의 응답만 썼고 Solar는 호출하지 않았다.
- 전체 시험 1차(20:58~21:02): 1,120건 통과, 7건 건너뜀, 4건 실패. 2차(21:45~21:48): 1,121건 통과, 7건 건너뜀, 3건 실패.
- 기존 실패 3건: 1차와 2차 모두 지난번과 이름과 원인이 같다(`media_bridge_control/snapshots.py:193`, Windows에 `os.O_DIRECTORY` 없음). `test_data_plane_uses_last_snapshot_without_control_plane_database`, `test_publish_persists_public_metadata_and_rollback_creates_new_version`, `test_validated_draft_is_required_before_snapshot_publish_and_rollback`.
- 1차의 새 실패 1건: `test_caller_leaving_stops_unsent_calls_and_settles_sent_ones[ocr.test-/v1/prepare]`. 변환 호출 4건이 10초 안에 모두 나가지 않았다. **원인은 확정하지 못했다.** 이 시험 파일이 도는 동안 이번에 동작을 바꾼 줄은 실행되지 않는다. 부하, 새 DB 직후, 디스크 쓰기, 전체 시험과 같은 시작 조건으로 약 50회 반복했으나 재현되지 않았다. 시험용 DB 연결 하나를 일부러 실패시키거나 멈추면 같은 모양으로 실패하므로 순간적인 DB 연결 문제로 추정하지만, 당시 DB 로그가 없어 확인할 수 없다.
- 이 실패에 대한 조치: 통과 기준과 대기 시간은 그대로 두고, 다시 실패하면 나간 호출 수와 DB 예약 결과가 실패 문구에 나오도록 시험 파일만 보강했다. 원인을 없앤 것은 아니다. 신산님이 이 1회 실패를 기록으로 남기고 main에 병합하도록 승인했다. 같은 실패가 다시 나오면 보강한 실패 문구를 바탕으로 원인을 찾는다.
- 남은 한계: 스트리밍 실패는 DB 운영 기록에 여전히 `http_200`으로 남을 것으로 보인다. DB 연결 대기 시간 제한이 없어 연결이 멈추면 최대 130초 기다릴 수 있다. 둘 다 고치지 않았다.
- 다음 조치(각각 승인 필요): 실제 Solar 호출로 추론 강도와 출력 한도 측정, 운영 재배포.
- 추가 전 WORK_STATUS 269395 bytes, SHA256 7a63ef82b1bdffde43486602e37ac0094021ed1db7caffce47ad0bb70ee279e6.

### 2027-01-01 — Solar 추론 강도와 출력량 실제 측정

- 담당 Claude. 신산님 승인("측정 진행")으로 Solar(`solar-pro4`)를 33회 호출했다. main `3ee5761` 이미지를 사용자 요청을 받지 않는 임시 컨테이너로 실행했다. 운영 Data는 `ca71a5a` 그대로이며 재시작하지 않았다. 질문은 모두 합성이고, 답 내용과 키는 기록하지 않았다.
- 비용: 입력 12,432토큰, 출력 57,713토큰, 정가 기준 약 0.073달러. Bridge 정산에는 없다. 실제 청구액은 대조하지 않았다.
- 새 오류 확인: 출력 한도 256토큰, `medium`으로 일반 3회와 스트리밍 3회를 호출했다. 6회 모두 256토큰을 추론에 쓰고 `length`로 끝났으며 `downstream_output_limit`으로 처리됐다. 일반 응답의 본문은 `null`이었다. 지난 운영 실패가 같은 원인이라는 추정과 맞지만, 그 요청 자체를 확인한 것은 아니다.
- 본 측정: 한도 12,288토큰, 스트리밍, 조합마다 3회. 27회 모두 정상 종료했다. 표의 값은 출력 토큰(추론 포함)과 전체 시간의 범위다.

| 질문 | 추론 끔(값을 보내지 않음) | `low` | `medium` |
|---|---|---|---|
| 짧은 설명 | 135~204, 3.8~5.0초 | 756~870, 8.3~16.0초 | 706~823, 5.5~14.0초 |
| 수학 계산 | 468~729, 4.5~6.6초, 정답 3/3 | 3,763~4,729, 27.2~36.7초, 정답 3/3 | 1,258~3,770, 12.5~40.4초, 정답 3/3 |
| 40줄 표 합계 | 55, 0.8~1.2초, 정답 0/3 | 4,149~4,153, 19.7~33.7초, 정답 3/3 | 4,757~6,074, 32.3~44.4초, 정답 3/3 |

- 정정: 2027-01-01 배포와 복구 항목에서 추론 강도를 `low`로 낮추면 답이 나온다고 적었으나 맞지 않다. 2,048토큰을 넘은 호출이 `low`는 9회 중 6회, `medium`은 9회 중 4회였다. 한도가 2,048이면 이 호출들은 답을 내지 못했을 것으로 본다. 추론을 끈 9회는 모두 729토큰 이하였다.
- 시간: 지난번 호출한 쪽이 끊은 25초를 넘은 호출이 `low` 5회, `medium` 4회였다. 추론을 켜면 첫 글자도 추론이 끝난 뒤에야 나온다. 추론을 끄면 첫 글자는 0.6초 안에 나왔다.
- 한계: 조합마다 3회뿐이고 실제 요청 내용이 아니다. 안전한 한도를 보장하지 않는다. 호출 프로그램의 제한 시간과 OmniRoute가 새 오류에서 다른 모델로 넘기는지는 확인하지 않았다.
- 서버에 남은 것: 이미지 `0.1.0-sinsan-3ee5761`, `/tmp/mb-build-3ee5761`, `/tmp/mb-build-3ee5761.before`, `/tmp/mb-measure-3ee5761`. 임시 컨테이너는 없어졌다. 삭제는 승인받지 않았다.
- 다음 조치(각각 승인 필요): 호출 프로그램에서 추론을 끄거나, 추론이 필요하면 출력 한도와 제한 시간을 함께 늘린다(Bridge 밖). 그 뒤 운영 재배포. main을 그대로 배포하지 않는다는 운영 주의는 유지한다.
- 추가 전 WORK_STATUS 272539 bytes, SHA256 0e57496f422b57118d775f6acb73f2b286cf7c387ec270c80ae5211d7f92d953.

### 2027-01-02 — Solar 호출 프로그램 확인과 재배포 연기

- **결정:** 신산님이 2027-01-02 00:09(한국 시간)에 앞서 승인한 Data 재배포를 거두고 미뤘다. 운영 Data는 `ca71a5a` 그대로이고 교체를 시작하지 않았다. 다온 세션이 전한 일정은 2027-01-11 PASU 반영과 함께 다시 정하는 것이다. PASU 설정이 바뀌어도 새 승인 없이 교체하지 않는다. main을 그대로 배포하지 않는다는 운영 주의도 유지한다.
- 담당 Claude. 호출 프로그램: OmniRoute 기록(2026-12-29 이후)의 요청 모양을 두 프로그램의 코드와 대조했다. Solar 요청은 Alpha Lab 487건, PASU 134건, 미확인 1건이다. 그중 현재 Bridge 주소로 온 요청은 PASU 41건, Alpha Lab 39건, 미확인 1건이다. `f6db37c` 배포 때 답을 받지 못한 4건은 모두 PASU 요청이다. 앞 항목들의 "`pasu`로 추정"은 이 확인으로 대신한다.
- 운영 설정(읽기만 함): PASU는 `OMNIROUTE_REASONING_EFFORT=medium`, 출력 한도 2,048토큰, 제한 시간 25초다. Alpha Lab은 `medium`, 출력 한도 없음, 제한 시간 120초다.
- 추론을 끄는 방법: PASU는 위 설정을 빈 값으로 바꾸면 된다. OmniRoute가 고르는 모든 모델에 적용되고 감성 분석의 출력 한도가 512토큰으로 줄어든다. Alpha Lab은 `low`, `medium`, `high`만 받으므로 코드를 고쳐야 한다.
- PASU 상태: 다온 세션이 전한 PASU 세션 보고로는 12월 31일 감성 분석 324건 중 320건이 성공해 `medium`을 유지한다. 이 숫자는 직접 확인하지 않았다.
- OmniRoute 동작: 지난 운영 실패(`Provider response is invalid.`) 3건은 모두 다음 모델로 넘어갔다. 2건은 답을 받았고 1건은 25초 제한으로 끊겼다. 새 오류는 형식이 같아 똑같이 넘어갈 것으로 보지만 확인하지 않았다.
- 현재 영향: Bridge를 거치는 Solar 요청은 `temperature`, `reasoning`, `include` 때문에 계속 400으로 거절되고 OmniRoute가 다른 모델로 넘긴다.
- 준비해 둔 것: 이미지 `0.1.0-sinsan-3ee5761`과 설정 폴더 `output-limit-3ee5761`. 운영 설정과의 차이는 Data 이미지 버전 한 줄이고, 이미지 안의 코드는 `3ee5761`과 같다. 대조용 `/tmp/mb-hash-ca71a5a`, `/tmp/mb-hash-3ee5761`도 남아 있다. 삭제하지 않는다.
- 다시 진행할 때: PASU 설정 적용 확인, 새 승인, 교체 전 Data 로그 저장, Data만 교체, 실제 요청 확인 순서로 한다. 출력 한도 오류가 반복되거나 오류가 늘면 `rejected-fields-ca71a5a`로 되돌린다.
- 추가 전 WORK_STATUS 275550 bytes, SHA256 1ba44bf585eeeb890ed85507e8dc0b1e781a83a06881fba013be78014da2669f.

### 2027-01-02 — 스트리밍 실패 기록과 DB 대기 시간 수정

- 담당 Claude. 신산님이 병합된 작업 브랜치 3개 삭제와 약점 2가지 수정을 지시했다. 브랜치 `claude/stream-status-db-timeout`에서 작업했고 배포하지 않았다. 운영은 `ca71a5a` 그대로다.
- 브랜치 정리: `claude/output-limit-error`, `claude/solar-measurement-record`, `claude/redeploy-postponed-record`를 main 병합 확인 뒤 로컬에서 지웠다. 원격에는 삭제 시점에 이미 없었다.
- **스트리밍 실패가 성공으로 남던 원인:** 서버가 스트리밍 본문을 별도 작업에서 보내므로, 그 안에서 바꾼 상태가 운영 기록을 쓰는 코드에 전달되지 않았다. 실제 서버 시험에서 실패 6건이 모두 `completed`로 기록되는 것을 재현했다.
- 수정: 중간에 실패하면 실제 오류 코드를 기록한다. 호출자가 먼저 끊거나 이름 없는 오류로 끊기면 새 값 `stream_interrupted`를 기록한다. 마지막 이벤트를 보낸 뒤 끊긴 것은 `completed`다. DB 구조는 바뀌지 않는다.
- 로그 변화: `downstream_*` 스트림 실패는 같은 요청 번호로 `gateway_stream_failure`와 `gateway_failure`가 함께 남는다. 건수를 셀 때 한 번만 센다.
- **DB 대기 수정:** 연결 대기 5초(이전 드라이버 기본 130초), 응답 확인 없는 전송 5초, 연결 확인 신호 5초 뒤부터 2초 간격. DB 주소에 같은 이름의 값을 적으면 그 값을 쓴다.
- Linux 실측(임시 DB의 네트워크를 끊음): 연결만 유지하던 중 끊기면 이전 코드는 40초 넘게 대기, 새 코드는 5.1초(1차 10.5초). 쿼리를 받은 뒤 끊기면 이전 40초 넘게, 새 코드 12.3초. 7초 걸리는 정상 쿼리는 끊기지 않았다.
- 시험: 새 시험 13건. 전체 통과 1134건, 건너뜀 7건, 실패 3건이며 실패는 모두 기존의 Windows `os.O_DIRECTORY` 없음이다. 독립 검토의 지적 중 이번 수정이 만든 부작용과 DB 빈틈 하나를 고쳤다.
- **남은 한계(고치지 않음):** DB 프로그램만 멈추고 서버 통신은 살아 있으면 여전히 오래 기다릴 수 있다. 운영 기록 쓰기가 요청 처리와 같은 흐름에서 실행되어 DB가 느리면 다른 요청도 함께 기다린다. 스트리밍이 아닌 채팅 답의 변환 실패(502)는 `completed`로 남는다. `media_bridge_local`에는 같은 스트리밍 기록 문제가 있을 수 있으나 운영에 쓰지 않아 바꾸지 않았다.
- 준비해 둔 이미지 `0.1.0-sinsan-3ee5761`에는 이 수정이 없다. 함께 배포하려면 병합 뒤 이미지를 새로 만들어야 한다.
- 추가 전 WORK_STATUS 278308 bytes, SHA256 58bab8e7badc4f2fe2cc08e08606abd02da0e9c727cd8dc250939531e0e15a33.

### 2027-01-02 — DB가 느리거나 멈출 때 다른 요청이 함께 멈추던 문제 수정

- 담당 Claude. 신산님이 남은 작업을 순서대로 진행하도록 지시했다. 브랜치 `claude/db-stall-isolation`에서 작업했고 배포하지 않았다. 운영은 `ca71a5a` 그대로다. 앞 항목의 "남은 한계" 중 운영 기록 쓰기와 채팅 변환 실패 기록은 이 항목으로 해결했다.
- 브랜치 정리: `claude/stream-status-db-timeout`을 main 병합 확인 뒤 로컬과 원격에서 지웠다.
- **운영 기록 쓰기:** 별도 작업 흐름이 순서대로 쓴다. 1,000건까지 대기하고, 넘치면 버리면서 `gateway_operational_event_dropped`를 남긴다. 종료할 때 최대 5초 동안 마저 쓴다.
- **공급자 키 읽기:** 요청 처리 흐름에서 분리하고 15초로 제한했다. 실패하면 `configuration` 오류로 끝나고 `provider_credential_unavailable`에 오류 종류만 남는다. 전에는 DB 오류가 그대로 올라가 보내지 않은 이미지의 비용 예약이 풀리지 않을 수 있었다.
- **기록 보완:** 스트리밍이 아닌 채팅 답의 변환 실패(502)를 `completed` 대신 `invalid_downstream_response`로 기록한다. 비용 기록 실패는 `provider_accounting_failed`로 요청 번호, 단계, 오류 종류를 남긴다. 본문과 키는 남기지 않는다.
- 실측(임시 DB 프로그램을 멈춤): 운영 기록은 기다리지 않고 넘겨졌고, 키 읽기는 15.0초에 포기했다. 그동안 다른 일이 밀린 시간은 최대 0.04초였다. 멈춤을 풀자 다시 연결됐다.
- 독립 검토: 종료할 때 HTTP 연결 정리가 실패하면 대기 중인 운영 기록이 사라지는 결함을 찾았다. 이번 수정이 만든 결함이라 시험을 추가하고 고쳤다.
- **간헐 실패 시험의 원인:** `test_caller_leaving_stops_unsent_calls_and_settles_sent_ones`가 다시 실패했고, 보강한 실패 문구에 `connection timeout expired`가 남았다. 시험 DB에 5초 안에 연결하지 못한 것이다. 시험이 몰린 상태에서 새 연결이 평소 0.02초에서 최대 3.1초까지 늦어지는 것을 쟀으나 5초를 넘는 순간은 직접 잡지 못했다. PC 과부하로 본다. 처음 1회 실패는 문구가 없어 같은 원인인지 확인할 수 없다. 시험 DB의 기본 주소에만 연결 대기 30초를 적었다. 제품의 5초 제한과 합격 기준은 바꾸지 않았다.
- 시험: 새 시험 24건. 마지막 전체 시험은 통과 1157건, 건너뜀 7건, 실패 4건이다. 3건은 기존의 Windows `os.O_DIRECTORY` 없음이다. 1건은 `tests/personal/test_data_process.py`의 시작 제한 10초 초과로, 제품 코드가 같은 직전 전체 시험에서는 통과했고 PC가 바쁠 때는 수정 전 main에서도 실패했다.
- **남은 한계(고치지 않음):** DB 프로그램만 멈추면 비용 기록 시작과 마감은 시간 제한 없이 기다린다. 그 요청만 멈추고 다른 요청은 계속된다. 이미 보낸 유료 호출의 정산이 빠지거나 겹칠 수 있어 제한을 넣지 않았다. 멈춘 DB를 기다리는 작업은 DB가 답할 때까지 공용 작업 자리를 차지하고, 프로그램 종료도 늦출 수 있다.
- 준비해 둔 이미지 `0.1.0-sinsan-3ee5761`에는 이 수정이 없다. 함께 배포하려면 병합 뒤 이미지를 새로 만들어야 한다.
- 추가 전 WORK_STATUS 281128 bytes, SHA256 bd192bafbf24dad90cb52e119ed15286783a82ce0a58ed26c0c8111698dbecb0.

### 2027-01-02 — 운영 Data 배포 뒤 되돌림, 서버 정리

- 담당 Claude. 신산님이 "지금 서버배포하고 정리해"라고 지시해, main을 그대로 배포하지 않는다는 앞의 운영 주의와 미룸 결정을 이번 배포에 한해 바꿨다. **결과는 되돌림이며 운영 Data는 다시 `ca71a5a`다.** Control `a588501`은 바꾸지 않았다.
- **배포:** 04:20(한국 시간)에 Data를 main `1662b99` 이미지로 교체했다. 이미지 안 코드 76개 파일이 main과 같고 설정 차이는 Data 이미지 한 줄이었다. 교체 76초 동안 확인 요청 36건이 모두 401(키 없는 요청의 정상 응답)이었고 재시작은 없었다.
- **새 버전의 요청 결과(04:20~07:04):** 답변 요청 2,795건 중 2,793건 `completed`, 2건 `downstream_output_limit`. 실패 2건(05:30:43, 05:31:41)은 이 기간에 OmniRoute를 거쳐 온 Solar 요청 전부다. 키 읽기 실패와 운영 기록 버림 로그는 없었다.
- **되돌린 이유:** 실패 2건은 Solar가 출력 한도를 모두 쓰느라 11.7초와 14.6초 걸렸다. 그 뒤 OmniRoute가 다른 모델로 넘겼지만 전체 25초 제한에 걸려 두 요청 모두 답 없이 끝났다(499). 교체 전에는 같은 경로 16건 중 14건이 다른 모델의 답을 받았다. 대부분 Bridge가 0.5초 안에 400으로 거절해 시간이 남았기 때문이다. 다른 모델의 답은 시각으로 이어 본 것이고 표본이 작다.
- **되돌리기:** 신산님 승인으로 07:04에 `ca71a5a`로 교체했다. 64초 걸렸고 확인 요청 30건이 모두 401, 재시작 0, healthy다. 되돌린 뒤 실제 답변 요청은 07:05까지 아직 없어 결과를 확인하지 못했다.
- **운영 주의(다시 적용):** OmniRoute를 거치는 호출의 추론 설정, 출력 한도, 25초 제한이 맞춰지기 전에는 main을 그대로 배포하지 않는다. 다시 배포할 때는 새 승인을 받는다.
- 되돌리면서 운영에서 빠진 것: 스트리밍 실패 기록, DB 대기 제한, 운영 기록 분리, 추론 옵션 허용, 출력 한도 오류 구분. 코드는 main에 있다.
- **서버 정리:** 이미지 `3ee5761`, `f6db37c`, `fa373a6`, `cc236b8`, 폴더 `output-limit-3ee5761`, `/tmp/mb-*`를 지웠다. 디스크 사용은 80%에서 79%가 됐다. 이미지 `1662b99`, `ca71a5a`, Control `a588501`은 남겼다. 배포 폴더 `db-stall-1662b99`에 교체 전과 되돌리기 전 로그가 있다.
- **오래된 인증서(13, 14, 40, 45, 46번):** 모두 만료됐고 쓰는 프록시 사이트가 없음을 읽기만으로 확인했다. 삭제는 승인됐으나 관리 화면 로그인을 기다리며 아직 하지 않았다.
- 추가 전 WORK_STATUS 284674 bytes, SHA256 eae381eb0aafc7484de90fcdb3201d41cd15ae7e5e2da75a59bf07b1df2799fd.

### 2027-01-02 — 재배포 전에 맞출 설정 값 정리

- 담당 Claude. 신산님 지시로 읽기만 해서 정리했다. 시험 요청은 보내지 않았고 다른 프로젝트 설정과 운영은 바꾸지 않았다. 운영 Data는 `ca71a5a`다.
- **되돌린 뒤 확인:** 07:31(한국 시간)에 답변 요청 5건이 모두 `completed`였고 재시작은 없었다. OmniRoute를 거친 Solar 요청은 08:57까지 0건이라 다른 모델이 답하는지는 확인하지 못했다. 첫 요청을 읽기 전용으로 기다리고 있다.

| 프로그램 | 항목 | 현재 값 | 권장 값 |
|---|---|---|---|
| PASU | 추론 설정(`OMNIROUTE_REASONING_EFFORT`) | `medium` | 끔(빈 값) |
| PASU | 출력 한도 | 2,048토큰 | 2,048 유지(코드 수정 필요) |
| PASU | 제한 시간 | 25초 | 25초 유지 |
| Alpha Lab | 추론 설정 | `medium` | 유지 |
| Alpha Lab | 출력 한도 | 없음 | 유지 |
| Alpha Lab | 제한 시간 | 120초 | 유지 |
| Media Bridge | 모델 응답 대기 | 80초 | 유지 |

- PASU가 추론을 써야 하면 `medium`, 출력 한도 8,192토큰, 제한 시간 70초를 권장한다. Alpha Lab 요청 기록에서 추정한 값이라 PASU 요청으로 확인해야 한다.
- **근거(OmniRoute가 Solar를 직접 부른 기록, 2026-12-26 이후):** PASU 모양(`medium`, 한도 2,048)은 HTTP 200인 61건 중 23건이 본문 없는 답이었다. Alpha Lab 모양(`medium`, 한도 없음)은 519건 중 1건이었고 95%가 31.4초 이내, 최대 58.3초, 출력은 최대 16,583토큰이었다.
- **정정:** 앞 항목에서 PASU는 설정을 빈 값으로 바꾸면 된다고 적었으나 충분하지 않다. 그러면 감성 분석의 출력 한도가 512토큰으로 함께 줄어든다. 한도 2,048로 온 요청에서 Claude 답은 중앙값이 538토큰이라 절반 이상이 잘릴 수 있다. 추론을 끄더라도 한도 2,048을 유지하도록 코드도 고쳐야 한다.
- 주의: 추론을 끈 측정은 합성 질문 9회뿐이고 40줄 표 합계는 3회 모두 틀렸다. PASU 답의 품질을 확인해야 한다. 새 버전에서 Alpha Lab 요청이 Bridge를 거쳐 처리된 기록은 없다.
- **보류:** 1월 11일 재배포(PASU 값 반영과 새 승인 필요), 인증서 13·14·40·45·46번 삭제(신산님이 나중에 로그인한 뒤), 음성 변환, Claude Desktop 화면 확인.
- 추가 전 WORK_STATUS 287497 bytes, SHA256 b93b667a71aaa8f821596e2484ec6c632bb16f334482aed25ddc199c1a34577b.

## 2027-01-02 — 제품 정의 수정과 STT 엔진 등록 (MB-STT-1)

- 담당 Claude. 신산님 지시: 제품 정의를 문서에 반영하고, 범용 STT 엔진을 등록하는 기능부터 개발하고, 시험은 ysna 서버의 STT 엔진으로 한다. 브랜치 `claude/stt-engine-registration`, 기준 main a78c51b. 커밋·병합·배포는 하지 않았다.
- **정의:** Media Bridge는 변환 제품이 아니라 글자만 다루는 모델 앞에 엔진을 넣는 틀이다. README, DESIGN §1·§2·§4.5, WORK_PLAN, 업무 매뉴얼(Markdown·Word), 2026-12-22 제안서 §13에 반영했다. 음성 "보류" 기록은 이 항목으로 대체한다.
- **기능:** 관리 화면에서 OpenAI, Groq, Deepgram, ElevenLabs, 사용자 정의(OpenAI 호환) STT 엔진을 등록하고 라우팅에 넣어 테스트 랩에서 음성으로 시험한다. DB 변경은 없다.
- **실제 엔진 시험:** 직접 만든 한국어 합성 음성 10.8초를 ysna 서버 엔진(Whisper base)에 보냈다. 12.4초 만에 HTTP 200으로 글자가 돌아왔고 답변 모델에 전달됐다. 회의 요일·시각·개수·장소는 맞았고 "납품"은 "나쁜"으로 잘못 들었다. 2초 무음은 빈 글자로 돌아왔다.
- **실제와 다른 조건:** 이 엔진은 HTTP만 제공하고 서버 밖에서 접속할 수 없어, 시험에서는 등록 주소(HTTPS)의 호출을 SSH 터널로 돌렸다. Solar는 유료라 모의 답변을 썼다. OpenAI·Groq·Deepgram·ElevenLabs는 공식 문서와 모의 응답으로만 확인했다.
- **검토에서 고친 것:** 목록의 엔진과 방식이 어긋난 등록을 거절한다. 엔진이나 서버 주소를 바꾸면 저장된 키를 지운다(이전 회사 키가 새 주소로 가는 것을 막음). 브라우저가 `video/webm`으로 표시하는 녹음도 음성으로 받는다.
- **시험:** Gateway 473건 통과, 그 밖의 시험 518건 통과·7건 건너뜀, Control은 기존 Windows 실패 3건(`O_DIRECTORY` 없음) 외 통과, 웹 45건 통과. Gateway는 한 번 2건이 실패했다. `test_solar_candidate_time_budget`가 키 읽기 대기 15초를 0.15초로 줄여 시험하는데 PC 사용률이 100%라 넘긴 것으로 보인다. 관련 코드는 바꾸지 않았고 전체를 다시 돌려 통과했다.
- 실행하지 않음: Playwright 브라우저 시험(라벨만 맞춰 고침). 화면은 가짜 자료를 붙인 로컬 서버로 확인했다.
- **남은 결정:** ysna 엔진을 운영에 연결하려면 HTTPS 경로가 필요하다(프록시 변경 승인). 외부 API의 음성 입력과 음성 길이 정산은 다음 단계다.
- 추가 전 WORK_STATUS 290007 bytes, SHA256 58a22fe6794870e1b22b585bf4d0cc25198aa176f4f66a3ddb3f1b39b418cd7c.

## 2027-01-02 — 외부 API의 음성 입력 0·1단계 (MB-STT-2)

- 담당 Claude. 신산님 승인: 설계안 0·1단계 "코드 작성 진행", 이어서 "커밋·병합 진행". 브랜치 `claude/external-audio-design`, 기준 main 421710b. **배포하지 않았다.** 설계는 `docs/superpowers/specs/2027-01-02-external-audio-input-design.md`.
- **기능:** `/v1/chat/completions`와 `/v1/responses`가 음성(WAV·MP3·M4A·OGG·WebM·FLAC)을 받는다. 외부 통신이 막힌 `media-bridge-audio` 컨테이너가 제목·위치 같은 정보를 없앤 뒤, 라우팅에 넣은 STT 엔진이 글자로 바꿔 답변 모델에 넘긴다. 원본 음성은 답변 모델에 보내지 않는다.
- **정산:** 음성 길이를 초 단위로 기록하고 단가가 있으면 금액 한도에 포함한다. DB 0022가 필요하며, STT 기록이 생긴 뒤에는 0021로 내릴 수 없다.
- **독립 검토에서 고친 것:** 도구 인자 이름이 `audio_url`·`input_audio`이면 글자 요청까지 400으로 거절하던 문제, 정리 컨테이너가 붐비면 시간이 남아도 바로 실패하던 문제, 지워진 글자가 만료 때까지 메모리에 남던 문제, 전각 문자로 쓴 가짜 첨부 표시, 쓸 수 없는 글자가 든 키 때문에 예약 금액이 묶이던 문제. 시험을 먼저 추가해 실패를 확인한 뒤 고쳤다.
- **시험:** Python 1,501건 통과, 8건 건너뜀, 기존 Windows 실패 3건(`O_DIRECTORY` 없음). 전체 실행에서는 임시 DB 접속 시간 초과로 5건이 더 실패했고, 해당 파일을 다시 돌려 모두 통과했다. 실제 파일을 푸는 정리 시험은 별도 환경에서 106건 통과, 1건 건너뜀. 웹 47건 통과.
- **실제 엔진 시험:** ysna 엔진과 모의 답변으로 5~136초 합성 음성이 처리됐다. 측정값은 설계서 §12에 있다.
- 확인하지 않음: 운영 서버와 같은 aarch64에서 정리 컨테이너 실행, 사람이 말한 녹음, 포장 전체 시험, 실제 Solar 호출. 배포용 환경 변수 예시 파일은 비밀 파일 보호 훅이 막아 새 설정을 적지 못했다. Compose에 기본값이 있어 동작에는 영향이 없다.
- **남은 결정:** 배포(정리 컨테이너, DB 0022와 Control, Data 순서), ysna 엔진용 HTTPS 경로, 설계 2·3단계.
- 추가 전 WORK_STATUS 292757 bytes, SHA256 8f30e726b860e64a01c07d5257e7aa622e96362de32453f03f45632be8dacc76.
