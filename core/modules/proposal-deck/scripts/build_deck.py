# -*- coding: utf-8 -*-
# v1.0 · 2026-11-06: 처음 만듦 — 입력 검증 · .pptx 생성 · 검수(lint) · 렌더(render) · 글꼴 내장(embed) · 견본(gallery)
"""build_deck — 입력(JSON)에서 발표용 제안서 덱(.pptx)을 만듭니다

    python build_deck.py build  {입력}.json {출력}.pptx     검증 → 생성 → 검수
    python build_deck.py lint   {파일}.pptx                  토큰 밖 색 · 크기 · 글꼴, 여백 밖 도형, 강조 개수
    python build_deck.py render {파일}.pptx {폴더}           장마다 PNG (Windows + PowerPoint)
    python build_deck.py embed  {파일}.pptx {출력}.pptx      글꼴을 파일에 넣어 저장 (Windows + PowerPoint)
    python build_deck.py gallery {폴더}                      예시 입력으로 견본 덱을 만듭니다

종료 코드: 0 통과 · 1 오류(만들지 않음) · 2 실행 환경 없음(render · embed)
"""
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import deckkit as k          # noqa: E402
import patterns as pt        # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SCHEMA = "proposal-deck@1"
EXAMPLE = os.path.join(HERE, "..", "design-template", "deck.example.json")

# 장 유형별 필수 자리와 한도. 한도의 이유는 rules/deck-patterns.md 「장 유형 카탈로그」.
REQUIRED = {
    "cover": ["title"],
    "toc": [],
    "compare": ["title", "lead", "before", "after"],
    "structure": ["title", "lead", "stages"],
    "table": ["title", "columns", "rows"],
    "numbered": ["title", "items"],
    "bars": ["title", "items"],
    "closing": ["title"],
}
LIMITS = {"numbered.items": (2, 5), "bars.items": (3, 20), "table.rows": (1, 11),
          "structure.intent.cards": (2, 4), "flow": (2, 6)}
NO_HEADER = ("cover", "closing")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _count(errors, where, items, key):
    lo, hi = LIMITS[key]
    if not isinstance(items, list) or not (lo <= len(items) <= hi):
        n = len(items) if isinstance(items, list) else "?"
        errors.append("%s: %s는 %d~%d개입니다 (지금 %s)" % (where, key, lo, hi, n))


def validate(deck):
    """오류(만들지 않음)와 경고를 돌려줍니다."""
    errors, warnings = [], []
    if deck.get("schema") != SCHEMA:
        errors.append("schema가 %s가 아닙니다" % SCHEMA)
        return errors, warnings
    chapters = {c.get("no"): c for c in deck.get("chapters", [])}
    if len(chapters) != len(deck.get("chapters", [])):
        errors.append("chapters의 no가 겹칩니다")
    slides = deck.get("slides")
    if not isinstance(slides, list) or not slides:
        errors.append("slides가 비었습니다")
        return errors, warnings
    for i, s in enumerate(slides, 1):
        t = s.get("type")
        where = "slides[%d] %s" % (i, t)
        if t not in REQUIRED:
            errors.append("%s: 알 수 없는 장 유형입니다 (%s)" % (where, ", ".join(REQUIRED)))
            continue
        for key in REQUIRED[t]:
            if not s.get(key):
                errors.append("%s: %s가 비었습니다" % (where, key))
        if t not in NO_HEADER and t != "toc":
            ch = s.get("chapter")
            if ch is None:
                warnings.append("%s: chapter가 없어 장 번호 없이 찍히고 목차에서 빠집니다" % where)
            elif ch not in chapters:
                errors.append("%s: chapters에 없는 장 번호 %r" % (where, ch))
        if t == "numbered":
            _count(errors, where, s.get("items"), "numbered.items")
        if t == "bars":
            _count(errors, where, s.get("items"), "bars.items")
            labels = [it.get("label") for it in s.get("items", [])]
            if s.get("highlight") and s["highlight"] not in labels:
                errors.append("%s: highlight %r가 items에 없습니다" % (where, s["highlight"]))
            for it in s.get("items", []):
                try:
                    float(it.get("value"))
                except (TypeError, ValueError):
                    errors.append("%s: %r의 value가 수가 아닙니다" % (where, it.get("label")))
        if t == "table":
            _count(errors, where, s.get("rows"), "table.rows")
            ncol = len(s.get("columns", []))
            for r, row in enumerate(s.get("rows", [])):
                if len(row) != ncol:
                    errors.append("%s: %d번째 행의 칸 수(%d)가 열 수(%d)와 다릅니다" % (where, r + 1, len(row), ncol))
            for g in s.get("groups", []):
                if not (0 <= g.get("from", -1) <= g.get("to", -1) < len(s.get("rows", []))):
                    errors.append("%s: 묶음 %r의 from · to가 행 범위를 벗어납니다" % (where, g.get("label")))
        if t == "structure":
            st = s.get("stages")
            if not isinstance(st, list) or len(st) != 2:
                errors.append("%s: stages는 둘입니다 (왼쪽 · 강조할 오른쪽)" % where)
            else:
                for x in st:
                    if x.get("flow"):
                        _count(errors, where, x["flow"], "flow")
            if s.get("intent"):
                _count(errors, where, s["intent"].get("cards"), "structure.intent.cards")
    if not any(s.get("type") == "cover" for s in slides):
        warnings.append("표지(cover)가 없습니다")
    return errors, warnings


def plan(deck):
    """쪽 번호와 목차 정보를 미리 셉니다 — 목차가 뒤의 장을 알아야 하기 때문입니다."""
    start = int(deck.get("deck", {}).get("page_start", 1))
    names = {c["no"]: c["title"] for c in deck.get("chapters", [])}
    pages, groups = [], {}
    for i, s in enumerate(deck["slides"]):
        p = start + i
        pages.append(p)
        ch = s.get("chapter")
        if ch in names and s["type"] not in NO_HEADER:
            g = groups.setdefault(ch, {"no": ch, "title": names[ch], "pages": [p, p], "items": []})
            g["pages"][1] = p
            if s["title"] not in g["items"]:
                g["items"].append(s["title"])
    order = [c["no"] for c in deck.get("chapters", []) if c["no"] in groups]
    return pages, [groups[n] for n in order], names


def build(deck, out, base):
    d = k.Deck()
    pages, chapters, names = plan(deck)
    for s, p in zip(deck["slides"], pages):
        info = {"page": p, "chapters": chapters, "base": base,
                "chapter_no": s.get("chapter"), "chapter_name": names.get(s.get("chapter"))}
        pt.PATTERNS[s["type"]](d, s, info)
    d.save(out)
    return d.warnings


# ── 검수 ──────────────────────────────────────────────────────────────
def _walk(shapes, parent=""):
    """(도형, 이름표)를 돌려줍니다. 묶음 안의 도형은 묶음의 이름표를 물려받습니다."""
    for sh in shapes:
        name = parent if parent and not (sh.name or "").startswith(("frame:", "bleed:", "em:")) else (sh.name or "")
        yield sh, name
        if sh.shape_type == 6:        # 묶음
            for x in _walk(sh.shapes, name):
                yield x


def lint(path):
    """토큰 밖 값과 배치 위험을 찾습니다. (오류, 경고)를 돌려줍니다."""
    from pptx import Presentation
    from pptx.enum.dml import MSO_FILL
    palette = set(k.COLOR.values())
    errors, warnings = [], []
    prs = Presentation(path)
    if (prs.slide_width, prs.slide_height) != (k.E(k.W), k.E(k.H)):
        errors.append("장 크기가 16:9 1920×1080 기준이 아닙니다")
    for n, slide in enumerate(prs.slides, 1):
        ems = set()
        for sh, name in _walk(slide.shapes):
            if name.startswith("em:") and name not in ("em:section", "em:index", "em:conclusion", "em:cover"):
                ems.add(name)
            if sh.shape_type == 6:
                continue
            x, y = sh.left / float(k.EMU_PER_PX), sh.top / float(k.EMU_PER_PX)
            r, b = x + sh.width / float(k.EMU_PER_PX), y + sh.height / float(k.EMU_PER_PX)
            if x < -1 or y < -1 or r > k.W + 1 or b > k.H + 1:
                errors.append("%d장 %s: 장 밖으로 나갑니다" % (n, name))
            elif (x < k.GRID["margin"] - 1 or r > k.GRID["right"] + 1) and not name.startswith(("frame:", "bleed:")):
                warnings.append("%d장 %s: 좌우 여백(%d) 안으로 들어오지 않습니다" % (n, name, k.GRID["margin"]))
            if hasattr(sh, "fill") and sh.shape_type != 13:
                ft = sh.fill.type
                if ft == MSO_FILL.SOLID and str(sh.fill.fore_color.rgb) not in palette:
                    errors.append("%d장 %s: 토큰 밖 채우기 색 %s" % (n, name, sh.fill.fore_color.rgb))
                elif ft not in (None, MSO_FILL.SOLID, MSO_FILL.BACKGROUND):
                    errors.append("%d장 %s: 단색이 아닌 채우기(그라데이션 · 무늬)" % (n, name))
            if hasattr(sh, "line") and sh.shape_type != 13:
                try:
                    lc = sh.line.color.rgb if sh.line.fill.type == MSO_FILL.SOLID else None
                except AttributeError:
                    lc = None
                if lc is not None and str(lc) not in palette:
                    errors.append("%d장 %s: 토큰 밖 선 색 %s" % (n, name, lc))
            if sh.has_text_frame:
                for p in sh.text_frame.paragraphs:
                    for run in p.runs:
                        f = run.font
                        if f.size is not None and int(round(f.size.pt * 2)) not in k.SCALE:
                            errors.append("%d장 %s: 크기 단계 밖 글자 %gpx" % (n, name, f.size.pt * 2))
                        if f.name and f.name not in k.ALLOWED_FACES:
                            errors.append("%d장 %s: 허용 밖 글꼴 %s" % (n, name, f.name))
                        try:
                            c = str(f.color.rgb) if f.color and f.color.type is not None else None
                        except AttributeError:
                            c = None
                        if c and c not in palette:
                            errors.append("%d장 %s: 토큰 밖 글자 색 %s" % (n, name, c))
        if len(ems) > 4:
            warnings.append("%d장: 내용 강조가 %d곳입니다(%s) — 네 곳 이하로 줄입니다" % (n, len(ems), ", ".join(sorted(ems))))
    return errors, warnings


# ── PowerPoint 연동 (Windows) ──────────────────────────────────────────
def _powershell(script):
    if os.name != "nt":
        return None, "Windows가 아닙니다"
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as f:
        f.write(script)
        ps = f.name
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps],
                           capture_output=True, text=True, timeout=300)
        return r.returncode, (r.stdout + r.stderr).strip()
    finally:
        os.remove(ps)


def _ps_quote(p):
    return "'" + os.path.abspath(p).replace("'", "''") + "'"


def render(path, outdir):
    """PowerPoint로 장마다 PNG를 냅니다. 눈으로 보는 확인용입니다."""
    os.makedirs(outdir, exist_ok=True)
    script = """
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open(%s, $true, $false, $false)
$i = 0
foreach ($s in $p.Slides) { $i++; $s.Export((Join-Path %s ('slide-{0:D2}.png' -f $i)), 'PNG', 1920, 1080) }
$p.Close(); $app.Quit()
Write-Output $i
""" % (_ps_quote(path), _ps_quote(outdir))
    rc, out = _powershell(script)
    if rc is None or rc != 0:
        return 2, out
    return 0, out


def embed(path, out):
    """PowerPoint의 「파일에 글꼴 포함」으로 다시 저장하고, 실제로 들어갔는지 봅니다."""
    script = """
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open(%s, $true, $false, $false)
$p.SaveAs(%s, 24, -1)
$p.Close(); $app.Quit()
""" % (_ps_quote(path), _ps_quote(out))
    rc, msg = _powershell(script)
    if rc is None or rc != 0:
        return 2, msg
    with zipfile.ZipFile(out) as z:
        fonts = [n for n in z.namelist() if n.startswith("ppt/fonts/")]
    if not fonts:
        return 1, ("글꼴이 들어가지 않았습니다 — 설치된 Pretendard가 OTF(CFF)판이면 PowerPoint가 넣지 못합니다. "
                   "TTF판을 설치하고 다시 돌리거나, 발표 컴퓨터에 Pretendard를 설치합니다")
    return 0, "글꼴 %d개를 넣었습니다" % len(fonts)


# ── 명령 ──────────────────────────────────────────────────────────────
def run(src, out):
    deck = load(src)
    errors, warnings = validate(deck)
    for w in warnings:
        print("  경고 " + w)
    if errors:
        for e in errors:
            print("  오류 " + e)
        return 1
    warnings = build(deck, out, os.path.dirname(os.path.abspath(src)))
    for w in warnings:
        print("  경고 " + w)
    le, lw = lint(out)
    for w in lw:
        print("  경고 " + w)
    for e in le:
        print("  오류 " + e)
    print("만듦 %s (%d장)" % (out, len(deck["slides"])))
    return 1 if le else 0


def main(argv):
    if len(argv) < 2 or argv[1] not in ("build", "lint", "render", "embed", "gallery"):
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == "build" and len(argv) == 4:
        return run(argv[2], argv[3])
    if cmd == "lint" and len(argv) == 3:
        e, w = lint(argv[2])
        for x in w:
            print("  경고 " + x)
        for x in e:
            print("  오류 " + x)
        print("검수 %s — 오류 %d · 경고 %d" % (argv[2], len(e), len(w)))
        return 1 if e else 0
    if cmd == "render" and len(argv) == 4:
        rc, msg = render(argv[2], argv[3])
        print(msg)
        return rc
    if cmd == "embed" and len(argv) == 4:
        rc, msg = embed(argv[2], argv[3])
        print(msg)
        return rc
    if cmd == "gallery" and len(argv) == 3:
        os.makedirs(argv[2], exist_ok=True)
        return run(EXAMPLE, os.path.join(argv[2], "proposal-deck-gallery.pptx"))
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
