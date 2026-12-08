# -*- coding: utf-8 -*-
"""read-gates.md (정본) -> AGENTS.md 표시 주석 사이 (파생)

파이프라인에서의 위치
--------------------
  core/base/rules/read-gates.md   (정본 — 읽기 게이트 · 착수 보고 · 경로별 참조 규칙)
    │  이 스크립트 — 절을 이름으로 찾아 한 자리에 찍는다
    └──▶ AGENTS.md (마커 안쪽만)   저장소의 진입점이자 규칙 정본. 마커 바깥은 손으로 쓴다
         CLAUDE.md                  `@AGENTS.md` 한 줄로 불러오기만 한다 — 찍지 않는다

  · 도구마다 규칙을 따로 적어 두면 한쪽만 고쳤을 때 어긋나는데, 어긋나도 에러가 나지 않는다.
    그래서 정본은 AGENTS.md 하나로 두고, Claude Code는 CLAUDE.md의 @AGENTS.md로 같은 파일을 읽는다
  · AGENTS.md는 통째로 파생물이 아니다. 마커 사이만 갈아 끼우고 나머지는 손대지 않는다
  · 절 제목이 곧 인터페이스다 — SEC_* 상수의 이름으로 찾는다

사용법:
    python gen_read_gates.py --repo-root .
    python gen_read_gates.py --repo-root . --check   # 쓰지 않고 다른지만 본다
"""
# CHANGELOG · 2026-12-08: (변경) AGENTS.md를 정본 진입점으로 — 마커 사이에 세 절을 찍고, CLAUDE.md 대상은 없앰
import argparse
import io
import os
import re
import sys

#: 정본에서 찾아 쓰는 절 이름. read-gates.md의 「이 파일을 고칠 때」가 이것을 안내한다
SEC_GATE = "읽기 게이트"
SEC_REPORT = "착수 보고"
SEC_PATHS = "경로별 참조 규칙"

MARK_OPEN = "<!-- gen:read-gates -->"
MARK_CLOSE = "<!-- /gen:read-gates -->"

#: 옛 방식(AGENTS.md 전량 생성)으로 만든 파일의 첫머리 — 옮기는 법을 알리고 멈춘다
OLD_HEAD = "<!-- core/base/rules/read-gates.md에서 생성됩니다. 직접 고치지 않습니다. -->"

NOTE = ("<!-- 이 표시 주석 사이는 core/base/rules/read-gates.md에서 생성됩니다. "
        "고칠 곳은 그 파일이고, 고친 뒤에는 core/base/scripts/regen.py를 돌립니다. -->")


def repo_root(start=None):
    d = start or os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.exists(os.path.join(d, "workspace.json")):
            return d
        p = os.path.dirname(d)
        if p == d:
            return d
        d = p


def sections(text):
    """## 제목 -> 그 절의 본문. ### 은 절을 가르지 않으므로 그대로 딸려 온다"""
    out, name, buf = {}, None, []
    for line in text.split("\n"):
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if name is not None:
                out[name] = "\n".join(buf).strip("\n")
            name, buf = m.group(1), []
            continue
        if name is not None:
            buf.append(line)
    if name is not None:
        out[name] = "\n".join(buf).strip("\n")
    return out


def need(secs, name, src):
    if name not in secs:
        sys.stderr.write("%s 에 「%s」 절이 없습니다 — 절 제목이 인터페이스입니다\n"
                         % (src, name))
        sys.exit(2)
    return secs[name]


def trim_hr(block):
    """절 끝의 구분선을 뗀다 — 정본에서는 다음 절과의 경계지만, 여기서는 표시 주석과 겹친다"""
    lines = block.split("\n")
    while lines and lines[-1].strip() in ("", "---"):
        lines.pop()
    return "\n".join(lines)


def build_block(secs):
    parts = [NOTE, ""]
    names = (SEC_GATE, SEC_REPORT, SEC_PATHS)
    for k, name in enumerate(names):
        parts.append("## %s\n\n%s" % (name, trim_hr(secs[name])))
        if k < len(names) - 1:
            parts.append("\n---\n")
    return "\n".join(parts)


def build_agents(old, block):
    """마커 사이만 갈아 끼운다. 마커가 없으면 어디에 넣을지 정할 수 없으므로 멈춘다"""
    i = old.find(MARK_OPEN)
    j = old.find(MARK_CLOSE)
    if i < 0 or j < 0 or j < i:
        if OLD_HEAD in old:
            sys.stderr.write(
                "AGENTS.md가 옛 방식(전량 생성)입니다. CLAUDE.md의 내용을 AGENTS.md로 옮기고 "
                "%s … %s 마커를 둔 뒤, CLAUDE.md는 @AGENTS.md 한 줄로 바꿉니다 "
                "(core/base/design-template/repo/AGENTS.md · CLAUDE.md 서식)\n"
                % (MARK_OPEN, MARK_CLOSE))
        else:
            sys.stderr.write("AGENTS.md 에 %s … %s 마커가 없습니다\n" % (MARK_OPEN, MARK_CLOSE))
        sys.exit(2)
    return old[:i] + MARK_OPEN + "\n" + block + "\n" + old[j:]


def write(path, text, check):
    old = io.open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if check:
        if old == text:
            print("최신입니다 — %s" % path)
            return 0
        print("정본과 다릅니다 — %s" % path)
        return 1
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("%s (%d자)" % (path, len(text)))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--check", action="store_true",
                    help="쓰지 않고 정본과 다른지만 봅니다")
    args = ap.parse_args()
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except AttributeError:
            pass

    root = repo_root(os.path.abspath(args.repo_root) if args.repo_root else None)
    src = os.path.join(root, "core", "base", "rules", "read-gates.md")
    secs = sections(io.open(src, encoding="utf-8").read())
    for n in (SEC_GATE, SEC_REPORT, SEC_PATHS):
        need(secs, n, "core/base/rules/read-gates.md")

    p = os.path.join(root, "AGENTS.md")
    if not os.path.exists(p):
        sys.stderr.write("AGENTS.md가 없습니다 — core/base/design-template/repo/AGENTS.md 서식으로 만듭니다\n")
        return 2
    old = io.open(p, encoding="utf-8").read()
    return write(p, build_agents(old, build_block(secs)), args.check)


if __name__ == "__main__":
    sys.exit(main())
