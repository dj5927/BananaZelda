## BananaZelda Native v0.2.6 — 듀얼 화면 PortMaster 호환 시험판

### 변경 사항
- 기존 BananaOS RG DS / RG DS Plus / Duo Lite의 직접 DRM 방식, 세이브·설정·MSU-1·핫키 유지.
- 다른 Linux 펌웨어에서 PortMaster 표준 `control.txt`, 펌웨어 모듈, `get_controls`, 종료 처리 및 실제 SD 카드 경로 사용.
- ROCKNIX Wayland 듀얼 화면 시험 경로: 상단 RetroArch, 하단 SDL2 컴패니언. KWin 기존 `Bottom` 창 제목 배치 규칙 사용. 펌웨어·KWin 전역 설정 및 DRM 소유권은 변경하지 않습니다.
- 두 화면을 구성한 뒤 SDL2의 디스플레이 인덱스를 지속적으로 확인하고, 예상과 다른 배치가 유지될 때 안전 종료합니다. SDL2는 실제 Wayland 출력이 확정되기 전 위치 기반 값을 돌려줄 수 있으며 RetroArch 창의 실제 출력은 별도 프로세스이므로 확인할 수 없습니다. 따라서 ROCKNIX 실기 화면·터치·패드 검증은 필요합니다.

### 지원 환경
- BananaOS: 기존 RG DS / RG DS Plus / Duo Lite.
- ROCKNIX 등 기타 펌웨어: ARM64 Linux, 활성 Wayland 화면 두 개 (640×480 + 640×480 또는 1920×1080 + 1280×960), Python 3, SDL2/SDL2_ttf, Wayland 지원 64비트 RetroArch, glibc 2.33 이상 및 패드 장치 접근 권한 필요. **시험 지원이며 실기 미검증**.
- 싱글 화면 및 Android는 지원하지 않습니다.

### 설치·업데이트
1. `BananaZeldaNative-0.2.6-ROMFREE.zip`을 SD 카드 `roms/ports/`에 풀고 Ports에서 실행합니다.
2. 최초 실행은 사용자가 보유한 열정페이 일본판 기반 한글패치 ROM(고정 해시 검사 없음)과 깨끗한 미국판 원본 ROM을 준비합니다. 자세한 파일 조건은 [한글 사용법](https://github.com/dj5927/BananaZelda/blob/v0.2.6-native/README_NATIVE_KR.md)을 확인하세요.
3. 기존 설치자는 ROM·세이브·캐시를 삭제하지 말고 새 패키지 파일만 덮어쓰세요. BananaOS 저장 경로는 기존 `/data/zelda-companion-native/` 그대로이며 기타 펌웨어는 `bananazelda-native/userdata/`를 사용합니다. 다른 펌웨어로 옮길 때는 두 경로를 백업하고 별도로 복사하세요.
4. MSU-1 사용은 기존처럼 직접 준비한 PCM 파일을 `bananazelda-native/msu/`에 넣습니다. ROM·변환된 게임 데이터·세이브·음원은 배포에 포함되지 않습니다.

검증: Linux에서 기존 네이티브·MSU·모달 입력 및 신규 Wayland 창/출력 이동 테스트 총 25개 통과. 실제 런처 모의 실행에서 PortMaster 초기화·SD 상대 경로·세이브 보존·안전 종료 확인. 기존 ARM64 코어 바이너리 그대로 유지. 실제 다른 펌웨어 기기의 화면 배치 및 게임 동작은 추가 검증이 필요합니다.
