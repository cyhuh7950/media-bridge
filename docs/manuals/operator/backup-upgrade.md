# Media Bridge 업데이트·복구

## 업데이트 전

현재 사용 중인 package와 이전 package 파일을 함께 보관합니다. Web 설정값은 local state에 저장됩니다.

```bash
systemctl --user stop media-bridge-web.service media-bridge-data.service
```

## 업데이트

```bash
cd "$HOME/Downloads/media-bridge-0.1.0"
sudo dpkg -i ./media-bridge_0.1.0_amd64.deb
systemctl --user daemon-reload
systemctl --user start media-bridge-web.service media-bridge-data.service
```

Web 화면을 새로 열어 기존 설정을 확인합니다.

## Docker 서버에서 끊김 없이 Data 교체

배포 폴더에서 새 버전의 compose 파일을 지정해 실행한다.

```bash
bash replace-data.sh -f compose.yaml -f <새 버전 폴더>/compose.yaml
```

스크립트는 `deploy/scripts/replace-data.sh`다. 새 버전을 임시로 하나 더 띄워 정상이 된 뒤 같은
이름으로 요청을 받게 하고, 기존 컨테이너를 교체한 다음 임시 컨테이너를 지운다. 처리 중인
요청은 130초까지 기다린다. 이전 버전으로 되돌릴 때도 이전 compose 파일로 똑같이 실행한다.

- 새 버전이 정상으로 뜨지 않으면 기존 컨테이너를 건드리지 않고 멈춘다.
- 교체 도중 실패하면 임시 컨테이너(`...-next`)가 계속 요청을 받는다. 기존 이름의 컨테이너가
  정상이 될 때까지 지우지 않는다.
- 프록시가 요청마다 이름으로 주소를 찾고, 연결이 거절되면 다음 주소로 넘어가야 한다. Nginx
  Proxy Manager의 기본 설정이 그렇다. 프록시 네트워크 이름이 다르면
  `MEDIA_BRIDGE_PROXY_NETWORK`로 지정한다.
- 멈추기 전에 새 접속만 거절하므로 root 또는 비밀번호 없는 sudo와 `nsenter`, `iptables`가 필요하다.
- 교체하는 약 2분 동안 `/assets`로 올려 둔 파일은 다음 요청에서 찾지 못할 수 있다. 다시
  올린다. DB 구조를 바꾸는 배포에는 쓰지 않는다.

## 복구

문제가 생기면 service를 중지하고 이전 package를 다시 설치합니다.

```bash
systemctl --user stop media-bridge-web.service media-bridge-data.service
cd "$HOME/Downloads/media-bridge-0.1.0"
sudo dpkg -i ./media-bridge_0.1.0_amd64.deb
systemctl --user daemon-reload
systemctl --user start media-bridge-web.service media-bridge-data.service
```

복구 후 Web 설정과 `http://127.0.0.1:8766/status`를 확인합니다.
