# RG DS Plus ROCKNIX Wayland 화면 인식 시험

- 기준: BananaZelda v0.2.7-native (공개 패키지 변경 없음).
- ROCKNIX RG DS Plus의 DSI-2 상단 / DSI-1 하단, 각 1024×768 논리 출력 조합을 지원 목록에 추가했다. 기존 RG DS 640×480, Duo 방식 및 Plus 단일 아날로그 수정은 유지한다.
- 원본 근거: https://github.com/ROCKNIX/distribution/commit/675c364 (DSI-1 하단 y=768), https://github.com/ROCKNIX/distribution/blob/20261208/projects/ROCKNIX/packages/hardware/quirks/devices/Anbernic%20RG%20DS/001-device_config (하단 DSI-1).
- 기존 소스에서 동일한 화면 조합이 거부되는 것을 재현했다. 변경 후 가상 SDL 출력 순서/창 배치/터치 중심과 경계 좌표, 잘못된 커넥터/한 화면 거부, 기존 출력 조합 및 단일 스틱 테스트 통과. 일반 PortMaster 런처 검사는 별도 수행한다.
- 실제 ROCKNIX Plus에서 상하단 동시 배치, 터치 후 패드 포커스, 종료/재실행 및 기존 저장 검증이 필요하다. 실제 작동을 보장하거나 공개 릴리즈를 교체하지 않는다.
