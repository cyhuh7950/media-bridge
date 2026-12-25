# Media Bridge 관리 매뉴얼

관리 콘솔의 [초기 설정과 실습](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#login), [화면별 사용법](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#index), [장애 대응](../MEDIA_BRIDGE_OPERATIONS_MANUAL.md#help)을 먼저 확인하세요. 아래 명령은 해당 이름의 사용자 서비스가 설치된 환경에서만 사용합니다. 개인용 시작과 중지는 [npm CLI 사용법](../user/npm-cli.md)을 참고하세요.

## 시작·중지

```bash
systemctl --user enable --now media-bridge-web.service media-bridge-data.service
systemctl --user stop media-bridge-web.service media-bridge-data.service
systemctl --user restart media-bridge-web.service media-bridge-data.service
```

## 상태 확인

```bash
systemctl --user --no-pager status media-bridge-web.service media-bridge-data.service
curl --fail http://127.0.0.1:8765/
curl --fail http://127.0.0.1:8766/status
```

## 로그 확인

```bash
journalctl --user -u media-bridge-web.service -u media-bridge-data.service --since "10 minutes ago" --no-pager
```

설정은 Web 화면에서 변경합니다. key 원문, 화면 원문, 요청 본문을 로그나 문서에 복사하지 않습니다.
