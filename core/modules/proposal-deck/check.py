# -*- coding: utf-8 -*-
# v1.0 · 2026-11-06: 처음 만듦 — 도구가 뜨는가, 예시로 만들어지는가, 검수가 토큰 밖 값을 잡는가, 잘못된 입력을 막는가
"""proposal-deck 모듈 자기 점검

무엇을 보나
----------
  ① scripts/의 도구를 실제로 불러 봅니다.
  ② design-template/의 예시로 덱을 만들고, 검수(lint) 오류가 0인지 봅니다.
  ③ 검수가 토큰 밖 색 · 단계 밖 글자 크기 · 허용 밖 글꼴 · 장 밖 도형을 잡는지 봅니다.
  ④ 잘못된 입력(장 유형 · 없는 장 번호 · 한도 · 칸 수 · 강조 대상)을 막는지 봅니다.

무엇을 안 보나
-------------
  장이 보기 좋은지는 보지 않습니다 — `build_deck.py render`로 찍어 사람이 봅니다. PowerPoint가
  필요한 render · embed도 여기서 돌리지 않습니다(점검이 실행 환경에 기대지 않게). 실제로 걸린 것이
  나오면 그 케이스를 여기 더합니다.

사용법
------
    python core/modules/proposal-deck/check.py        통과하면 exit 0
"""
import copy
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "base", "scripts"))
import modcheck  # noqa: E402

HERE = modcheck.module_dir(__file__)
sys.path.insert(0, os.path.join(HERE, "scripts"))


def main():
    fails = modcheck.imports(__file__)
    if fails:
        return modcheck.done("proposal-deck", fails)
    import build_deck as b
    import deckkit as k
    from pptx import Presentation
    from pptx.util import Pt

    src = os.path.join(HERE, "design-template", "deck.example.json")
    deck = b.load(src)
    tmp = tempfile.mkdtemp()
    try:
        # ② 예시로 만들고 검수합니다
        out = os.path.join(tmp, "example.pptx")
        errors, _ = b.validate(deck)
        if errors:
            fails.append("예시 입력이 검증을 통과하지 못합니다: %s" % errors[0])
        else:
            b.build(deck, out, os.path.dirname(src))
            fails += modcheck.wrote(out, "예시 산출")
            le, _ = b.lint(out)
            if le:
                fails.append("예시 덱에 검수 오류가 있습니다: %s" % le[0])
            if len(Presentation(out).slides) != len(deck["slides"]):
                fails.append("예시 덱의 장 수가 입력과 다릅니다")

            # ③ 검수가 토큰 밖 값을 잡는가 — 만든 덱을 일부러 망가뜨려 봅니다
            cases = []
            prs = Presentation(out)
            tb = prs.slides[2].shapes.add_textbox(k.E(100), k.E(300), k.E(200), k.E(40))
            r = tb.text_frame.paragraphs[0].add_run()
            r.text = "x"
            r.font.size = Pt(11)                      # 22px — 단계 밖
            r.font.name = "Comic Sans MS"             # 허용 밖
            k.rect(prs.slides[2], 100, 400, 50, 50, "123456")   # 토큰 밖 색
            k.rect(prs.slides[2], 1900, 400, 80, 50, "surface")  # 장 밖
            bad = os.path.join(tmp, "bad.pptx")
            prs.save(bad)
            le, _ = b.lint(bad)
            joined = "\n".join(le)
            for want, why in (("크기 단계 밖", "단계 밖 글자 크기"), ("허용 밖 글꼴", "허용 밖 글꼴"),
                              ("토큰 밖 채우기 색", "토큰 밖 색"), ("장 밖", "장 밖 도형")):
                if want not in joined:
                    cases.append(why)
            if cases:
                fails.append("검수가 잡지 못했습니다: %s" % ", ".join(cases))

            # 강조가 다섯 곳 이상이면 경고합니다
            prs = Presentation(out)
            for i in range(3):
                k.rect(prs.slides[3], 200 + 60 * i, 900, 40, 20, "accent", name="em:extra%d" % i)
            many = os.path.join(tmp, "many.pptx")
            prs.save(many)
            if not any("내용 강조" in w for w in b.lint(many)[1]):
                fails.append("강조가 다섯 곳 이상인 장을 알리지 않았습니다")

        # ④ 잘못된 입력을 막는가
        def broken(edit, why):
            x = copy.deepcopy(deck)
            edit(x)
            if not b.validate(x)[0]:
                fails.append("잘못된 입력을 통과시켰습니다: %s" % why)

        def slide(x, t):
            return next(s for s in x["slides"] if s["type"] == t)

        broken(lambda x: x.update(schema="proposal-deck@0"), "다른 schema")
        broken(lambda x: x["slides"].append({"type": "hologram", "title": "?"}), "알 수 없는 장 유형")
        broken(lambda x: slide(x, "compare").update(chapter="99"), "chapters에 없는 장 번호")
        broken(lambda x: slide(x, "numbered")["items"].extend([{"title": "a"}] * 3), "번호 목록 6개 이상")
        broken(lambda x: slide(x, "table")["rows"][0].append("칸 하나 더"), "열 수와 다른 행")
        broken(lambda x: slide(x, "table")["groups"].append({"label": "?", "from": 3, "to": 99}), "행 범위 밖 묶음")
        broken(lambda x: slide(x, "bars").update(highlight="없는 항목"), "없는 막대 강조")
        broken(lambda x: slide(x, "structure")["stages"].pop(), "단계가 하나뿐인 구조 장")
        broken(lambda x: slide(x, "structure")["stages"][0]["flow"].extend(["a", "b"]), "흐름 알약 7개")
        broken(lambda x: slide(x, "compare").pop("after"), "비교 장의 오른쪽 빠짐")

        # 쪽 번호와 목차 — 장 번호마다 쪽 범위가 이어지는가
        _, chapters, _ = b.plan(deck)
        if [c["no"] for c in chapters] != [c["no"] for c in deck["chapters"]]:
            fails.append("목차의 장 순서가 chapters와 다릅니다")
        for c in chapters:
            if c["pages"][0] > c["pages"][1]:
                fails.append("목차 %s장의 쪽 범위가 거꾸로입니다" % c["no"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return modcheck.done("proposal-deck", fails)


if __name__ == "__main__":
    sys.exit(main())
