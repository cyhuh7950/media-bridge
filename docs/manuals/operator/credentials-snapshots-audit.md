# Media Bridge 접근 키, 스냅샷과 감사

1. [Provider](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#providers)에 공급자 키를 저장합니다. 콘솔에서 입력한 키는 DB에 암호화해 저장합니다. 원문을 문서에 붙여 넣지 마세요.
2. [접근 키 관리](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#credentials)에서 외부 앱의 용도에 맞게 권한을 정합니다. 발급 직후 한 번 표시되는 키를 비밀 저장소에 보관합니다.
3. [스냅샷](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#snapshots)에서 관리자가 현재 설정을 검증하고 발행합니다. 적용 버전과 생성 시각을 기록합니다.
4. [외부 시험](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#lab)으로 연결을 확인한 후 [감사 및 이벤트](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#audit)에서 발행 시각, 이벤트와 보류 상태를 확인합니다.
5. 키를 잃거나 변경 직후 오류가 생기면 [키 교체 및 버전 복귀 절차](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#change)에 따라 새 권한과 복귀 대상의 차이를 확인합니다.

인증 앱 복구 코드, 관리 세션, 공급자 키와 앱 접근 키는 각 용도에 맞게 분리합니다. 스냅샷 서명 키는 운영 환경의 비밀 관리 절차에 따라 관리합니다.
