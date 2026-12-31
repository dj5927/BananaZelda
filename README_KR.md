# BananaZelda – 신들의 트라이포스 Companion (시험판)

BananaSMZ3의 듀얼 LCD 및 SNES 실행 방식을 활용해 만든 젤다 단독 앱입니다.
Nintendo 혹은 원본 개발자와 무관한 비공식 포크이며, 게임 데이터는 포함하지 않습니다.

## RG DS / RG DS Plus 설치
- Python 3, SDL2/SDL2_ttf, DRM lease shim, RetroArch와 BananaSNES 또는 Snes9x 2010 코어가 있는 BananaOS가 필요합니다. 원본 앱은 0.8.1 이상을 요구합니다. 한국판 0.8.0.54와 실제 두 기종의 기기 검증은 별도로 필요합니다.
- 정품에서 직접 확보한 지원 롬을 SD의 `roms/snes` 폴더에 넣으세요. SFC/SMC 또는 해당 파일이 들어 있는 ZIP을 지원합니다.
- 시험판 ZIP을 `roms/ports`에 풀고 Ports에서 BananaZelda를 실행하세요. 랜덤화, 메트로이드, Wi-Fi 접속이나 추가 게임 선택 없이 바로 젤다를 시작합니다.
- 현재 확인 대상: 일본 1.0과 일본판 기반 Yellow Hair 한글패치(v20171101 / 동일 바이너리 Passion Pay 표기판). 서로 다른 한글패치는 별도 검증 후 등록합니다. 파일명으로 무조건 허용하지 않습니다.
- 여러 지원 롬이 있으면 한글판을 우선하고, 압축/비압축 복제본은 내용 해시로 같은 게임으로 취급합니다.
- 명령행에서 `python3 -m smz3.zelda --rom /path/to/owned.sfc`로 직접 지정할 수 있습니다.

## 기능
- 상단: 변경 없는 원본 ROM을 RetroArch로 실행.
- 하단: 빛/어둠 세계 지도, 현재 던전 방 지도와 위치, 보유 아이템, 상태저장/불러오기/슬롯/일시정지/배속/종료.
- 초기 테스트판의 지도는 현재 방 단위입니다. 전체 던전 층 연결 및 미개봉 보물상자·힌트는 후속 기능입니다.
- F+R1 저장, F+L1 불러오기, F+좌/우 슬롯, F+R2 배속, F+B 일시정지, F+Start 종료.
- `/data/zelda-companion/games/<sha256>/`에 내용별 ROM 로컬 캐시, 저장, 상태저장과 지도 캐시를 분리합니다. 기존 BananaSMZ3 및 일반 SNES 세이브를 자동 이동·덮어쓰기 하지 않습니다.
- ROM, 지도 캐시, 세이브를 GitHub나 ZIP에 포함하지 마세요.

## 빌드 및 테스트
`python3 tools/package_zelda.py` 로 ROM 없는 설치 ZIP을 생성합니다.
`python3 -m unittest discover -s tests -p test_zelda_standalone.py` 를 실행해 로컬 회귀 검증을 합니다.
`python3 -m smz3.zelda --inspect --rom <file>` 는 롬 판별만 수행하고 아무 파일도 쓰지 않습니다.

기존 BananaSMZ3 코드 및 MIT 라이선스는 원작자 studleylemon 및 각 기여자의 출처를 유지합니다. 하단 한글 글꼴은 NanumGothic(SIL OFL 1.1, `smz3/fonts/NanumGothic-OFL.txt`)을 사용합니다.
