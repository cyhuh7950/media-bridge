# Media Bridge 개인용 설정 화면

이미 실행 중이라면 `mb gui`를 입력합니다. 처음 사용할 때는 [설치와 기본 설정](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#personal)을 따르세요. 브라우저가 없는 서버에서는 SSH 포트 전달로 로컬 설정 주소를 엽니다.

| 화면 영역 | 사용 목적 | 순서와 확인 결과 |
| --- | --- | --- |
| [Media Bridge](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#personal) | 파일 처리 범위 결정 | 포트와 크기를 점검합니다. 문서 전용이면 OCR을 켜고 Vision 보강을 해제한 뒤 실패 시 전송을 차단합니다. |
| [코딩 에이전트](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#localclient) | 사용하는 앱의 연결 주소 확인 | 연결 대상과 프로토콜을 고르고 **연결 정보 확인**을 눌러 앱에서 쓸 주소를 복사합니다. |
| [Non-Vision LLM](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#localllm) | 텍스트 답변 확인 | API 방식, Endpoint, 모델, 추론 등급과 API Key를 입력하고 아래 엔진까지 저장한 뒤 **LLM 연결 시험**으로 짧은 답을 확인합니다. |
| [Vision / OCR 처리 엔진](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#localocr) | 글자 추출 확인 | 엔진·주소·모델·키를 저장하고 시험 이미지/PDF를 선택합니다. **OCR 연결 시험**으로 추출문을 대조합니다. |
| [전체 흐름 시험](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#localtest) | 첨부부터 답변까지 확인 | 별도 파일란에 같은 파일을 넣고 질문을 작성합니다. **전체 파이프라인 시험**을 눌러 추출문, 원본 전달 여부와 답을 확인합니다. |

**설정 저장** 후 각 키의 저장 상태를 확인하세요. 로컬에서는 키를 일반 설정과 분리해 보관합니다. Windows는 사용자 DPAPI, Linux는 사용자 전용 권한의 파일을 사용합니다. 포트를 바꾼 경우에는 [재시작 절차](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#localocr)를 따릅니다. 연결 시험과 문서 처리는 실제 공급자 사용량이 발생할 수 있습니다.
