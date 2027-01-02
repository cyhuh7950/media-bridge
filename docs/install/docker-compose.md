# Media Bridge Docker Compose 설치

현재 bundle은 격리 환경에서 build·onboarding·restart·backup/restore·동일 schema의 image
rollback까지 검증된 code-ready 산출물이다. 운영 배포와 다른 PC HTTPS는 아직 검증되지 않았다.

## 준비

- Docker Engine과 Compose plugin
- exact image tag/digest 검토
- `deploy/.env.example`을 기반으로 만든 non-secret `.env`
- 최초 배포 시 `deploy/scripts/secret_bootstrap.py`가 생성하는 시스템 Secret 파일
- Control/Data credential digest가 일치하도록 같은 credential pepper 원문을 각 서비스에 별도 mount

Secret 파일을 저장소에 커밋하지 않는다. Provider API 키와 client credential은 운영 화면의 DB 정본을
사용하고 `.env`에 넣지 않는다. 최초 배포 전에 다음 스크립트를 실행한다.

```bash
sudo python3 deploy/scripts/secret_bootstrap.py
```

DB 볼륨이 아직 없을 때만 DB 암호, DB URL, Control/Gateway pepper, snapshot Ed25519 key pair,
receipt secret을 생성한다. 재배포에서는 기존 파일을 검증하고 그대로 보존한다. DB 볼륨이 있는데
Secret 파일이 전부 없거나 일부만 있으면 새 키로 덮어쓰지 않고 중단한다. 이는 DB에 저장된 Provider
credential을 새 pepper로 복호화할 수 없게 되는 사고를 막는다. standalone rootful Compose의 file-backed
Secret은 DB 컨테이너 UID `999`, 애플리케이션 UID `10001`, mode `0400`으로 저장한다.

## 순서

1. `docker compose --env-file <env> -f deploy/compose.yaml config`로 rendering을 검토한다.
2. `media-bridge-db`와 `media-bridge-control`만 기동한다.
3. `deploy/scripts/bootstrap_token.py`로 일회 token을 발급하고 HTTPS Web Console에서 onboarding한다.
4. client credential, exact model capability, fail-closed policy를 만들고 signed snapshot을 발행한다.
5. 첫 snapshot 뒤 `media-bridge-data`를 기동한다. snapshot이 없거나 손상되면 ready가 되지 않는다.

음성을 쓰려면 `media-bridge-audio`도 기동한다. 비밀값과 외부 통신이 없는 컨테이너이며 Data와 Control만 내부망으로 부른다. 이미지는 `deploy/images/audio/Dockerfile`로 만들고 `MEDIA_BRIDGE_AUDIO_IMAGE`로 지정한다. Docker 28 이상이 필요하다(컨테이너가 서버 자체의 포트에도 접속하지 못하게 막는 설정). 기동하지 않아도 글자·이미지·PDF는 처리된다. 처리 상한은 `MEDIA_BRIDGE_AUDIO_MAX_SECONDS`(기본 14,400초), `MEDIA_BRIDGE_AUDIO_WALL_SECONDS`(기본 20초), `MEDIA_BRIDGE_AUDIO_PARALLEL`(기본 2, 최대 4)로 바꾼다. FFmpeg(GPL 구성)가 들어 있어 이 이미지를 외부에 배포하기 전에는 사용 조건을 다시 확인한다.

STT 엔진은 새 Data가 정상인 것을 확인한 뒤 라우팅에 넣고 발행한다. 음성을 모르는 이전 Data에 발행하면 이미지와 PDF 변환이 멈춘다.

DB port는 publish하지 않는다. `deploy/compose.test.yaml`은 격리 시험 전용이며 운영에 사용하지 않는다.

## Gateway Solar 응답 시간 보완 후보 (2026-12-19)

- 기존 배포형 Gateway의 모델 호출 제한을 55초에서 80초로, 해당 공개 Gateway 도메인의 프록시 읽기 제한을 90초에서 115초로 올리는 설정 후보다. Daon2-RAG Worker 제한은 120초다. OCR과 다른 Provider의 기존 HTTP 설정은 유지한다.
- `deploy/compose.gateway-timeout.yaml`은 기존 Compose에 합치는 Data 서비스 전용 overlay다. 현재 사용 중인 이미지 태그를 `MEDIA_BRIDGE_GATEWAY_IMAGE`에 지정하고, 기존 환경에서 `MEDIA_BRIDGE_MODEL_READ_TIMEOUT_SECONDS`가 55로 설정돼 있으면 승인된 적용 시 80으로 명시한다. 별도 지정이 없으면 overlay 기본값은 80이다. Gateway 자체의 환경변수 미지정 기본값은 30초다.
- `deploy/nginx/media-bridge-gateway-timeout.conf`의 지시어는 배포 환경의 Data Gateway Proxy Host의 Advanced 설정에만 적용한다. 기존 Advanced 설정과 location별 override 유무를 확인하고 중복 지시어 없이 통합한다. 관리 콘솔 호스트 또는 NPM 공통 설정에 적용하지 않는다.
- 운영 적용 승인 전에는 로컬 Compose 렌더링과 Nginx 구문 검사를 수행한다. 승인 후 원래 Compose와 해당 Proxy Host Advanced 값을 보존하고 현재 이미지 ID와 설정값을 기록한다. Gateway 설정을 렌더링해 Data 서비스만 대상인지 확인하고, NPM은 설정 검사 후 적용한다. Gateway 컨테이너의 80초 환경값, 해당 호스트의 유효 115초 읽기 제한, health와 인증 동작을 확인한다.
- 복귀 시 원래 Compose 및 Proxy Host Advanced 값을 그대로 복원하고 Gateway Data 서비스만 재시작한다. 기존 55초/90초, health와 인증 동작을 확인한다. 외부 모델 호출 및 원본 약관 시험 A/B는 별도 승인 후 실행한다.

115초와 120초는 각각 프록시 읽기 제한 및 호출 측 제한이다. 실제 요청 전체의 완료를 보장하지 않으며 OCR·대기·전송 등 여유 시간을 포함한 운영 실측이 필요하다.
