# 원본 모음 (게임에서 바로 쓰지 않는 원본·작업 재료)

- `character/` — 캐릭터 작업 재료 (새 기준 몸 작업용)
  - `기준몸_마젠타/` 기준 몸 마젠타 시트
  - `GPT요청_기준몸_2피스/` 2피스 기준 몸 GPT 요청서·자세 참고
- `tool/` — 도구 원본
  - `deep_rehearsal_gpt_original.html` 수심 이미지 트레이닝 GPT 원본 (`tools/build_deep.py`가 이것으로 `deep.html`을 만든다)
- `marine_connect/` — 해양생물 사천성 그림 원본 (원본 크기 그대로, 2026-12-03)
  - `art/` 사용자 그림 20장: 배경 3장(bg_title·bg_map·bg_play), 로고, 버튼 아이콘 16장. 게임은 줄인 `marine-connect/art/`를 씀
  - `icons/` 해양생물 아이콘 39종 (`marine_icons.zip`의 PNG를 무손실 webp로). 게임은 그중 20종을 줄인 `marine-connect/icons/`를 씀

2026-12-02 정리: 이미 게임 파일로 바꿔 쓰고 있거나 쓰지 않게 된 원본(헤어 키트, 카모 슈트·원본 동작 시트, GPT 질감·건물 그림, 데크 코드)은 지웠다. git 기록에서 되살릴 수 있다.
- `swimmers/` — 수영하는 사람 그림 `swim_sta·dyn·dnf.webp` (옛 맵 레인풀장에서 쓰던 것, 지금 게임은 안 씀. 2026-12-03 보관)
- `big_trash/` — 해변 큰 쓰레기 원본 4종 (스티로폼 부표·플라스틱·그물·드럼통, 사용자 GPT 그림, 2026-12-03). 게임은 폭 520px로 줄인 최상위 `trash_big_*.webp`를 씀
- `icons/` — 화면 버튼 아이콘 원본. `icon_map.webp` 위쪽 지도 버튼 (사용자 GPT 그림, 2026-12-03). 게임은 120px로 줄인 최상위 `icon_map.webp`를 씀. `WHALES_Action_Icons_V01_6_PNG.zip` 하단 동작 버튼 아이콘 6장(1024px PNG: 서기·앉기·인사·OK·브이·하트, 2026-12-09). 게임은 112px로 줄인 `act/*.webp`를 씀
