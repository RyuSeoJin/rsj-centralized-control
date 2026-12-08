# {저장소 이름}

{저장소가 무엇을 하는 곳인지 한두 문장}. 이 파일은 모든 작업이 따르는 규칙의 진입점이자
정본입니다. Claude Code는 `CLAUDE.md`의 `@AGENTS.md` 한 줄로 이 파일을 불러옵니다. 규칙을 고칠 때는 이 파일을 고칩니다.

## 중앙 규칙

규칙의 정본은 `core/`이며 **중앙 저장소에서 받아 온 사본입니다**(받은 기록: `core/.source.json`).
이 저장소에서 `core/`를 고치지 않습니다 — 중앙 저장소를 함께 열어 두었으면 그 자리에서 중앙을 고치고
다시 받습니다. 열 수 없으면 `repo-remaining-work.md`의 「중앙에 되돌려 보낼 것」에 적어 둡니다
(`core/base/rules/central-sync.md` §3).

- **작업을 시작할 때** `python core/base/scripts/sync_core.py --check`로 중앙 규칙이 바뀌었는지 먼저
  봅니다. 바뀌었으면 받을지 묻고, 승인 뒤에만 받습니다(`core/base/rules/central-sync.md` §2-1).
- 문서 제작 요청 → `core/base/doc-playbook.md`를 처음부터 끝까지 따릅니다. **확인 ① · ②를 받기
  전에는 본문을 쓰지 않습니다.**
- 요청 범위 밖의 수정은 제안만 합니다(`core/base/rules/change-scope.md`).
- 코드를 보여 줄 때(채팅 포함) → `core/base/rules/code-example.md`.
- 일을 여러 에이전트에 나눠 맡길 때 → `core/base/rules/agent-delegation.md`(파일 단위로 맡기기 · 에이전트 보고는
  확인 뒤 전하기 · 사람 확인은 모아서).
- 「끝났다」고 보고하거나 change-log에 검증을 적을 때 → `core/base/rules/completion-evidence.md`(검증 등급 ·
  DOM 검사는 시각 검수가 아님 · 돌리지 못한 검사는 이름을 들어 남김).
- 외부 도구의 반출본을 들이거나 외부 AI에 정본 묶음을 보낼 때 → `core/base/rules/external-material.md`.
- 사용자에게 보고 · 안내 · 질문할 때 → `core/base/rules/reporting.md`(한국어로 · 항목은 이름으로).
- 커밋 · push는 요청과 승인이 있을 때만 합니다(`core/base/rules/git-rules.md`). 커밋 제목은
  `{유형}({영역}): …`이고, 영역은 「이 저장소」 표의 자리에 맞춰 `repo` · `{프로젝트}`로 씁니다.

## 이 저장소

| 자리 | 무엇 |
|---|---|
| `workspace.json` | 저장소 이름표 — 공개 범위 · 프로젝트를 찾을 자리 · 저장소 전체 모듈 |
| `repo-change-log.md` · `repo-remaining-work.md` | 저장소 설정과 중앙 받기의 이력 · 할 일 |
| {프로젝트 자리} | {프로젝트 설명} |

## 관련 저장소

{이 저장소가 가리키는 다른 저장소의 이름과 원격 — `core/base/rules/git-rules.md` 「다른 저장소 가리키기」. 없으면 이 절을 지웁니다}

## 이 저장소만의 규칙

{중앙 규칙에 없는 이 저장소의 상시 규칙 — 없으면 이 절을 지웁니다}

---

<!-- gen:read-gates -->
<!-- /gen:read-gates -->
