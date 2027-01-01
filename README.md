# BananaZelda Native (젤다 듀얼스크린) v0.2.2

BananaOS에서 **젤다의 전설 신들의 트라이포스**를 상단 네이티브 와이드 화면과 하단 보조 화면으로 즐기는 독립 포트입니다. 3DS 에뮬레이터를 사용하지 않습니다. Nintendo와 무관한 비공식 프로젝트입니다.

## 다운로드

[v0.2.2 공개 시험판 다운로드](https://github.com/dj5927/BananaZelda/releases/tag/v0.2.2-native)에서 `BananaZeldaNative-0.2.2-ROMFREE.zip`을 받으세요. ROM, 변환된 게임 데이터, 세이브는 배포 파일에 포함되지 않습니다.

[네이티브 포트 소스 및 라이선스](https://github.com/dj5927/BananaZelda/tree/fix/native-rgds-display-handoff)

## 지원 기기

- BananaOS 듀오 라이트: 실제 기기에서 기존 Test8 포트 구동 확인.
- RG DS: 0.2.1 실기에서 포트 게임 하단 화면을 끈 상태의 게임 구동 확인. 0.2.2 자동 화면 인계 및 RG DS Plus는 별도 실기 확인 필요.
- BananaOS의 Python 3, SDL2, SDL2_ttf, RetroArch 및 듀얼 화면 환경이 필요합니다. Android나 3DS에서 직접 사용하는 파일이 아닙니다.

## 준비물: 본인 소유 ROM 2개

| 종류 | 정확한 지원 버전 |
|---|---|
| 한글판 (2 MiB) | 일본판 기반 열정페이 한글패치 (동일 데이터 구조의 노란 머리 등 그래픽 패치판도 지원) |
| 미국판 원본 (1 MiB) | The Legend of Zelda: A Link to the Past (USA), 순정 ROM |

**한글판은 고정 해시 제한이 없습니다.** 열정페이의 한글 대사·글꼴·아이템 표·그래픽 구조를 검증합니다. 미국판 원본만 아래 해시로 검증합니다. 해시는 512바이트 복사기 헤더가 없는 ROM 본체 기준이며, 헤더 있는 SMC/SFC도 자동 처리합니다.

- 미국판 원본 SHA-1: `6d4f10a8b10e10dbe624cb23cf03b88bb8252973`
- 미국판 원본 SHA-256: `66871d66be19ad2c34c927d6b14cd8eb6fc3181965b6e517cb361f7316009cfb`

미국판은 네이티브 엔진의 공통 리소스와 타이틀·파일 선택 메뉴에 사용합니다. **게임 한글 대사, 아이템 이름, 링크 및 게임 그래픽은 사용자가 넣은 열정페이 한글판 기준입니다.** 열정페이와 데이터 배치가 다른 한글패치(싸이제로 포함), 지역판 및 호환되지 않는 개조판은 지원하지 않습니다. 열정페이+노란 머리판과 해당 ROM의 별도 그래픽 변경 사본으로 검증했으며 순수 열정페이 원본은 별도 실기 확인이 필요합니다. 타이틀과 파일 선택 화면은 기존 네이티브 엔진의 영문 호환 화면입니다.

## 설치 및 실행

1. SD 카드를 PC에 연결하고 ZIP을 **`roms/ports/`에 그대로 압축 해제**하세요.
2. 위 두 ROM 파일을 `roms/ports/bananazelda-native/content/`에 넣으세요. 기존 `roms/snes/`에 두 ROM이 있다면 그곳에서도 자동 찾습니다.
3. SFC, SMC 또는 ZIP을 지원하며 파일 이름은 변경하지 않아도 됩니다. 한글판은 구조로, 미국판은 원본 해시로 구분합니다.
4. SD 카드를 기기에 연결하고 BananaOS의 **포트(Ports) → BananaZeldaNative**를 실행하세요.

설치 후 폴더 예시:

```
BANANA/
└─ roms/
   └─ ports/
      ├─ BananaZeldaNative.sh
      └─ bananazelda-native/
         ├─ content/
         │  ├─ 열정페이 한글판.sfc
         │  └─ 미국판 원본.sfc
         ├─ cores/
         ├─ smz3/
         └─ native-wide/
```

최초 실행 때 게임에 필요한 데이터를 **기기 내부에서 자동 추출·생성**합니다. 잠시 기다리면 게임이 바로 시작됩니다. 이후에는 검증된 캐시를 재사용하므로 다시 변환하지 않습니다. 별도의 PC 변환기, 인터넷 연결, 3DS 파일이나 미리 생성된 DAT 파일이 필요하지 않습니다.

## 조작법

| 입력 | 기능 |
|---|---|
| 방향키 / 왼쪽 아날로그 | 링크 이동 |
| 오른쪽 아날로그 좌우 | 하단 지도 · 아이템 · 설정 탭 전환 (스틱을 중앙으로 돌린 뒤 다시 전환) |
| F 단독 | 바나나 스타일 메뉴 열기 / 게임 재개 |
| F + R1 | 상태 저장 |
| F + L1 | 상태 불러오기 |
| F + R2 | 배속 켜기 / 끄기 |
| F + 좌우 | 저장 슬롯 변경 |
| F + START | 게임 종료 |

- 하단 아이템 탭에서 소유한 Y키 사용 아이템을 터치하면 장착됩니다. 미획득 아이템과 자동 장비는 선택할 수 없습니다.
- F 메뉴에서 방향키/터치로 이동하고 A로 선택, B로 뒤로 돌아갑니다. F 또는 시작 버튼으로 재개할 수 있습니다.
- 설정에서 자동 / 4:3 / 5:3 / 16:9 화면 비율, 화면 필터, FPS 표시, 음소거, 저장/불러오기, 재시작 등을 변경할 수 있습니다. 화면 비율은 다음 실행에 적용되므로 게임 내 저장 후 변경하는 것을 권장합니다.
- 기존 Test8의 F 핫키와 화면·지도·아이템 기능을 유지합니다.

## 저장 및 문제 해결

- 기기의 데이터 파티션 `zelda-companion-native/`에 저장·설정·자동 생성 데이터가 분리됩니다. 일반 SNES 세이브와 자동으로 섞이지 않습니다. 게임 내 저장은 `native/<저장용 프로필 해시>/saves/`, 상태 저장은 `native/<프로필 해시>/states/`에 있습니다.
- 기존 Test8에서 사용한 노란 머리판은 같은 데이터 프로필을 유지하므로 같은 화면 비율의 상태 저장 및 게임 내 SRAM이 유지됩니다. 다른 그래픽 변형판은 실제 생성 데이터에 따라 프로필을 분리하며 ROM 해시는 캐시 식별용으로만 사용합니다. 화면 비율을 변경하기 전에는 게임 자체에서 저장하세요.
- RG DS / RG DS Plus에서 화면 제어권 충돌이 생기면 BananaOS 0.8.0.56은 포트 하단 메뉴 없이 자동으로 한 번 다시 시도합니다. 자동 재시도가 없는 펌웨어에서는 설정 → 다른 시스템 → 하단 화면 → 포트 게임 하단 화면을 끈 뒤 실행하세요. 젤다 자체 하단 지도/아이템 화면은 유지됩니다.
- 실행이 중단되면 ZIP을 제대로 풀었는지, 한글판이 호환되는 열정페이 구조인지, 미국판 원본 해시와 ROM 위치가 맞는지 확인하세요.
- 로그: SD 카드 `banana/logs/BananaZeldaNative.log` 또는 기기 `/data/zelda-companion-native/companion.log`.
- 문제 제보에는 기종, 펌웨어 버전, 게임 화면 및 로그를 첨부하세요. ROM, 생성된 게임 데이터, 세이브는 공개하지 마세요.

## 출처

- [BananaSMZ3](https://github.com/studleylemon/BananaSMZ3): 하단 보조 화면 및 지도 구성.
- [zelda-alttp-3ds](https://github.com/drillerboys-beep/zelda-alttp-3ds): 네이티브 와이드 엔진 기반.
- [zelda3](https://github.com/snesrev/zelda3): 사용자가 보유한 ROM을 기기에서 추출하는 도구.
- 기존 카트리지 에뮬레이션 방식의 독립 Companion과 구분됩니다. [기존 방식 안내](https://github.com/dj5927/BananaZelda/blob/3aed1da4eabbeaf63e32a536b4093709684f526f/README_KR.md).
- [라이선스 및 출처 고지](https://github.com/dj5927/BananaZelda/blob/fix/native-rgds-display-handoff/THIRD_PARTY.md). 원본 저작권과 라이선스를 유지합니다.
