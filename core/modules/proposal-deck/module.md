# proposal-deck — 기획 제안서를 발표용 덱(.pptx)으로 냅니다

<!-- v1.0 · 2026-11-06: 처음 만듦 -->

게임 · 앱의 기획 제안서를 **사람 앞에서 발표하고 설득하는 덱**으로 만듭니다. 어두운 바탕에 강조색
하나, 정해진 그리드와 몇 안 되는 부품만으로 장을 짓습니다. 내용은 사람이 주고 Claude가 정해진
입력(JSON)을 채우며, 도구가 그 입력에서 .pptx를 만듭니다. 도구를 거치는 이유는, 장마다 손으로
자리를 잡으면 넘길 때 제목 · 구분선 · 여백이 조금씩 흔들려 깔끔함이 사라지기 때문입니다.

## 언제 켜나

**기획 제안서를 발표용 슬라이드로 만들어 보여 주는가?** 그렇다면 켭니다. 팀이 함께 고치는 앱 기획
문서(Google Slides)라면 `app-planning-slides`, 구현 전에 시스템 하나를 깊게 합의하는 HTML 기획서라면
`gdd`가 맞습니다.

| 이럴 때 | 고르는 모듈 |
|---|---|
| 발표 · 공모 · 포트폴리오로 **보여 주는** 제안서 | 이 모듈 |
| 기획자 · 디자이너 · 개발자가 **함께 고치는** 앱 기획 문서 | `app-planning-slides` |
| 구현 전에 **깊게 합의하는** HTML 기획서 | `gdd` |

## 켜면 따라오는 것

| 구분 | 내용 |
|---|---|
| 규칙 | `rules/deck-design.md` — 틀 · 그리드 · 색 · 글자 · 부품 · 제한 규칙 · 검수표 · `rules/deck-patterns.md` — 장 구성 순서, 장 유형 카탈로그와 한도, 입력 형식 |
| 서식 | `design-template/` — 입력 예시 하나(`deck.example.json`)와 카탈로그 `proposal-deck-template-catalog.md`. 고르는 법은 base 카탈로그가 정본입니다 |
| 도구 | `scripts/build_deck.py` — 입력 검증 · .pptx 생성 · 검수(`lint`) · 장 렌더(`render`) · 글꼴 내장(`embed`) · 견본 덱(`gallery`). 장 유형은 `scripts/patterns.py`, 토큰과 부품은 `scripts/deckkit.py` |
| 점검 | `check.py` — 도구가 뜨는가, 예시로 만들어지는가, 검수가 토큰 밖 값을 잡는가, 잘못된 입력을 막는가 |
| 프로젝트에 생기는 것 | `deck/` (모듈을 켤 때 `module.py`가 만듭니다) |
| 프로젝트가 정하는 값 | 입력 JSON의 모든 내용과 그림. 강조색을 바꾸려면 「색 — 바탕 세 단계와 강조 하나」의 교체 절차를 따릅니다 |
| 필요한 것 | `python-pptx`(`requirements.txt`) · Pretendard 글꼴 · 선택: Windows의 PowerPoint(렌더 · 글꼴 내장) |

## 전제 모듈

없습니다. 제안서의 기획 내용을 기획 정본에서 가져온다면 `planning-spec`을 함께 켜고, 덱은 그 정본의
파생물로 다룹니다(`../../base/rules/canonical-source.md`).

## 읽기 게이트

| 상황 | 읽는 파일 | 멈추는 자리 |
|---|---|---|
| 덱을 만들거나 고칠 때 | `rules/deck-design.md` · `rules/deck-patterns.md` | 모르는 값은 묻거나 `?`로 남깁니다. 수치 · 출처를 추측으로 채우지 않습니다 |
| 디자인 토큰 · 부품을 바꿀 때 | `rules/deck-design.md` 「토큰을 바꿀 때」 · `scripts/deckkit.py` | 규칙 문서와 `deckkit.py`의 값을 함께 고치고 견본 덱으로 다시 확인하기 전에는 끝내지 않습니다 |
| 남의 그림 · 로고 · 화면을 덱에 넣을 때 | `../../base/doc-playbook.md` 「자료 수집 + 저작권 점검」 | 출처와 사용 허락을 확인하기 전에는 넣지 않습니다 |
