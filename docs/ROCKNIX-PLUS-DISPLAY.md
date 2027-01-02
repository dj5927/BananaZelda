# RG DS Plus ROCKNIX Wayland 화면 인식 시험

- 기준: BananaZelda v0.2.7-native (공개 패키지 변경 없음).
- ROCKNIX RG DS Plus의 DSI-2 상단 / DSI-1 하단, 각 1024×768 논리 출력 조합을 지원 목록에 추가했다. 기존 RG DS 640×480, Duo 방식 및 Plus 단일 아날로그 수정은 유지한다.
- 원본 근거: https://github.com/ROCKNIX/distribution/commit/675c364 (DSI-1 하단 y=768), https://github.com/ROCKNIX/distribution/blob/20261208/projects/ROCKNIX/packages/hardware/quirks/devices/Anbernic%20RG%20DS/001-device_config (하단 DSI-1).
- 기존 소스에서 동일한 화면 조합이 거부되는 것을 재현했다. 변경 후 가상 SDL 출력 순서/창 배치/터치 중심과 경계 좌표, 잘못된 커넥터/한 화면 거부, 기존 출력 조합 및 단일 스틱 테스트 통과. 일반 PortMaster 런처 검사는 별도 수행한다.
- 실제 ROCKNIX Plus에서 상하단 동시 배치, 터치 후 패드 포커스, 종료/재실행 및 기존 저장 검증이 필요하다. 실제 작동을 보장하거나 공개 릴리즈를 교체하지 않는다.

## PortMaster 패드 매핑 전달 보완
- stock DB와 달리 커스텀 모듈에서 소문자 매핑 또는 두 변수를 모두 export할 경우 180,000바이트 매핑으로 Python 실행이 E2BIG(종료 126) 실패하는 것을 모의 런처에서 재현했다.
- 기존 작은 매핑 우선순위와 직접 override는 그대로 사용하고 긴 매핑은 SDL 파일 경로로 전달한다. 소문자 export 속성 제거, 기존 PortMaster 파일 재사용 또는 포트 사용자 데이터에 별도 파일을 저장한다. BananaOS 경로 변경 없음.
- short, 180,000바이트 사용자 매핑 및 양쪽 export, 472,286바이트 stock DB, 작은 override, 저장 표시 보존, Wayland 창 인식 회귀 시험 통과. 공개 릴리즈는 교체하지 않는다.