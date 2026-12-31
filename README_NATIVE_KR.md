# BananaZelda Native 듀얼스크린 (0.2.0)

BananaOS용 젤다의 전설 신들의 트라이포스 네이티브 와이드스크린·하단 Companion 독립 포트입니다. 3DS 에뮬레이터가 아니며 Nintendo와 무관한 비공식 프로젝트입니다.

## 설치 및 최초 실행

1. 릴리스의 ROM-free ZIP을 SD 카드의 `roms/ports/`에 압축 해제합니다.
2. **본인이 보유한** 아래 두 ROM(SFC/SMC, 헤더 포함/미포함, ZIP 지원)을 `roms/ports/bananazelda-native/content/` 또는 기존 `roms/snes/`에 넣습니다. 정확한 해시로 자동 구별하므로 이름을 바꿀 필요가 없습니다.
   - 일본판 기반 열정페이 한글 패치 Yellow Hair (2 MiB): SHA-256 `f29a5817980c56d64b217ad8b010b25b45093d215a8e82b68e12578a001aa311`
   - 순정 미국판 Zelda: A Link to the Past (USA, 1 MiB): SHA-1 `6d4f10a8b10e10dbe624cb23cf03b88bb8252973`
3. BananaOS > Ports > BananaZeldaNative 를 실행합니다. 최초 실행 때 두 ROM의 필요한 데이터가 기기 내에서 자동 생성됩니다. 이후 실행은 캐시를 재사용합니다. 인터넷, 별도 PC 변환 프로그램, 3DS 파일은 필요하지 않습니다.

미국판 ROM은 기존 네이티브 엔진의 공통 리소스 및 타이틀/파일 선택 메뉴를 위한 것입니다. 한글 대사·아이템·Link 및 게임 그래픽은 위의 열정페이 한글 ROM 기준입니다. 다른 한글 패치나 지역판은 현재 지원하지 않습니다. 정품 ROM 파일과 로컬 생성 데이터는 배포 ZIP에 포함되어 있지 않습니다.

## 기능
- 상단 4:3 / 5:3 / 16:9 / 자동 화면 비율 변경 (다음 실행 적용).
- 하단 지도·아이템·설정. 오른쪽 아날로그 스틱 좌우로 탭 전환, 보유한 Y 아이템 터치 장착.
- F 단독: 바나나 스타일 메뉴 / 재개. F+R1 저장, F+L1 불러오기, F+R2 배속, F+START 종료.
- 원래 Test8의 설정, SRAM 및 같은 화면 비율 저장 상태를 유지합니다.
- 실기 Duo Lite에서 포트 실행을 확인했고 RG DS/Plus의 ARM64 코어 및 RetroArch 연동은 에뮬레이션 검증했습니다. RG DS/Plus 저사양 기기의 실제 성능은 별도 확인이 필요합니다.

최초 생성에 시간이 걸릴 수 있습니다. 실패 시 `banana/logs/BananaZeldaNative.log`와 `/data/zelda-companion-native/companion.log`를 확인하세요. ROM이나 생성된 데이터, 세이브는 공유하지 마세요.

[원본 엔진 및 제작 과정](native-wide/README.md) · [제3자 라이선스](THIRD_PARTY.md)
