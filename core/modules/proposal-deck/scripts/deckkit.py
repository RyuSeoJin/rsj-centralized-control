# -*- coding: utf-8 -*-
# v1.0 · 2026-11-06: 처음 만듦 — 토큰(색 · 글자 크기 · 그리드 · 높이)과 부품(틀 · 카드 · 알약 · 흐름 · 줄 칸 · 결론 바)
"""deckkit — 발표용 제안서 덱의 토큰과 부품

규칙 문서(`rules/deck-design.md`)의 숫자는 **여기 한 곳에만** 있습니다. 규칙을 바꾸면 이 상수를
고치고 예시로 다시 만들어 봅니다. 문서와 도구가 서로 다른 값을 들고 있으면, 어느 쪽이 맞는지
다음 사람이 알 수 없기 때문입니다.

좌표는 모두 **1920 × 1080 캔버스의 px**입니다. 디자인 도구의 값을 그대로 옮겨 적을 수 있게 하려는
것이고, .pptx로 쓸 때 `E()`가 EMU로 바꿉니다(1px = 6350 EMU, 글자 1px = 0.5pt).

이름표 — 도구가 만든 도형에는 이름을 붙여 `lint`가 읽습니다.
  frame:*   모든 장에 같은 자리로 붙는 틀(장 번호 · 구분선 · 쪽 번호) — 여백 검사에서 뺍니다
  bleed:*   일부러 장 끝까지 닿는 그림 — 여백 검사에서 뺍니다
  em:{묶음}  강조색을 쓴 것 — 같은 묶음은 강조 하나로 셉니다
"""
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

W, H = 1920, 1080
EMU_PER_PX = 6350

# 색 — 바탕 세 단계 + 장식 + 강조 하나 + 글자 세 단계. 이 밖의 색은 lint가 막습니다.
COLOR = {
    "bg": "16171A",          # 장 바탕
    "surface": "1F2125",     # 카드 · 결론 바
    "raised": "2B2E33",      # 카드 안 칸 · 알약 · 구분 줄
    "deco": "40424A",        # 카드 모서리 장식 · 막대 · 흐린 화살표
    "accent": "D85A30",      # 강조 — 이 장의 결론과 이어지는 것에만
    "accent_dim": "B14D2C",  # 구분선 · 표 머리 줄 (강조 80%를 바탕에 미리 섞은 값)
    "text1": "F5F5F7",       # 제목 · 강조 글
    "text2": "D1D4D9",       # 본문
    "text3": "8C9199",       # 보조 · 라벨 · 쪽 번호
}

# 글자 크기(px) — 이 단계만 씁니다. 크기가 하나 늘 때마다 위계가 흐려집니다.
SCALE = (96, 40, 32, 24, 21, 20, 18, 17, 16, 15)

# 굵기 — 글꼴 이름과 굵게 여부. 굵기는 셋만 씁니다.
FONT = {
    "r": ("Pretendard", False),
    "sb": ("Pretendard SemiBold", False),
    "b": ("Pretendard", True),
}
FALLBACK = "맑은 고딕"           # 발표 컴퓨터에 Pretendard가 없을 때 PowerPoint가 고르는 대체 글꼴
ALLOWED_FACES = {"Pretendard", "Pretendard SemiBold", FALLBACK}

GRID = {
    "margin": 66,       # 좌우 여백
    "right": 1856,      # 내용 오른쪽 끝 (= 1920 - 66 + 2)
    "width": 1790,      # 내용 폭
    "gap": 24,          # 카드 사이 간격
    "top": 167,         # 요약 문장 시작
    "bottom": 1016,     # 내용 아래 끝
}

# 높이 — 알약 32 · 줄 칸 44 · 결론 바 64 셋만 씁니다.
SIZE = {
    "pill_h": 32, "pill_r": 16, "pill_pad": 14,
    "row_h": 44, "row_r": 8, "row_gap": 8,
    "bar_h": 64, "bar_mark": 6,
}

# 카드 장식 — 왼쪽 위 삼각과 오른쪽 아래 사선 띠. 띠 길이는 카드 폭의 20%입니다.
DECO = {
    "lg": {"tl": (28, 18), "br_h": 18, "br_max": 190},
    "sm": {"tl": (16, 10), "br_h": 12, "br_max": 140},
}
DECO_RATIO = 0.2       # 띠 길이 = 카드 폭의 20%, 단 br_max를 넘지 않음 (넓은 줄 카드에서 띠가 길어지지 않게)
SMALL_CARD_H = 240     # 이보다 낮은 카드는 작은 장식


def E(v):
    """px → EMU."""
    return Emu(int(round(v * EMU_PER_PX)))


def rgb(key):
    return RGBColor.from_string(COLOR.get(key, key))


# ── 글자 폭 어림 ────────────────────────────────────────────────────────
def text_width(s, size):
    """Pretendard로 찍었을 때의 폭(px)을 어림합니다. 알약 폭과 넘침 경고에 씁니다.

    실측(16px 기준 한글 한 자 ≈ 14px)에 맞춘 비율이며, 넘침은 경고로만 씁니다 —
    최종 확인은 렌더링한 장을 눈으로 봅니다.
    """
    w = 0.0
    for ch in str(s):
        o = ord(ch)
        if 0xAC00 <= o <= 0xD7A3 or 0x3130 <= o <= 0x318F or 0x4E00 <= o <= 0x9FFF:
            w += 0.88
        elif 0x2460 <= o <= 0x24FF or ch in "→←↔":
            w += 0.9
        elif ch == " ":
            w += 0.27
        elif ch.isdigit():
            w += 0.58
        elif ch.isupper():
            w += 0.66
        elif ch.isalpha():
            w += 0.53
        elif ch in "·.,:;'|!":
            w += 0.3
        else:
            w += 0.4
    return w * size


def lines_needed(content, size, width):
    """줄바꿈까지 넣어 몇 줄이 될지 어림합니다."""
    n = 0
    for para in str(content).split("\n"):
        n += max(1, -(-int(text_width(para, size)) // max(1, int(width))))
    return n


# ── 덱 ─────────────────────────────────────────────────────────────────
class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width = E(W)
        self.prs.slide_height = E(H)
        self.warnings = []

    def slide(self):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        fill = s.background.fill
        fill.solid()
        fill.fore_color.rgb = rgb("bg")
        return s

    def warn(self, where, msg):
        self.warnings.append("%s: %s" % (where, msg))

    def save(self, path):
        self.prs.save(path)


# ── 기본 도형 ──────────────────────────────────────────────────────────
def _clean(shape):
    """테마 스타일(그림자 · 테두리 기본값)을 떼어 냅니다. 남겨 두면 프로그램마다 다르게 보입니다."""
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)


def _paint(shape, fill, line=None, line_w=0):
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
    else:
        shape.fill.background()
    if line:
        shape.line.color.rgb = rgb(line)
        shape.line.width = E(line_w)
    else:
        shape.line.fill.background()


def rect(box, x, y, w, h, fill=None, line=None, line_w=0, radius=0, name=None):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    sh = box.shapes.add_shape(kind, E(x), E(y), E(w), E(h))
    _clean(sh)
    if radius:
        sh.adjustments[0] = min(0.5, float(radius) / min(w, h))
    _paint(sh, fill, line, line_w)
    if name:
        sh.name = name
    return sh


def poly(box, pts, fill, name=None):
    fb = box.shapes.build_freeform(E(pts[0][0]), E(pts[0][1]), scale=1.0)
    fb.add_line_segments([(E(x), E(y)) for x, y in pts[1:]], close=True)
    sh = fb.convert_to_shape()
    _clean(sh)
    _paint(sh, fill)
    if name:
        sh.name = name
    return sh


def _style_run(run, size, color, weight):
    f = run.font
    f.size = Pt(size / 2.0)
    f.color.rgb = rgb(color)
    face, bold = FONT[weight]
    f.bold = bold
    f.name = face
    rpr = run._r.get_or_add_rPr()
    prev = rpr.find(qn("a:latin"))
    for tag in ("a:ea", "a:cs"):           # 한글은 ea 글꼴로 찍힙니다 — latin만 두면 한글이 기본 글꼴로 빠집니다
        old = rpr.find(qn(tag))
        if old is not None:
            rpr.remove(old)
        el = rpr.makeelement(qn(tag), {"typeface": face})
        prev.addnext(el)
        prev = el


_ALIGN = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
_ANCHOR = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}


def text(box, x, y, w, h, content, size, color="text1", weight="r",
         align="l", lh=1.2, anchor="t", name=None):
    """글 상자. content는 글(줄바꿈은 문단) 또는 문단 목록이며, 문단은 글이거나
    [(글, {"color": …, "weight": …, "size": …}), …] 조각 목록입니다.

    줄 간격은 배수가 아니라 **고정 값(크기 × lh)**으로 겁니다 — 배수는 글꼴의 기본 줄 높이에
    다시 곱해져 디자인 도구의 줄 간격과 어긋납니다.
    """
    tb = box.shapes.add_textbox(E(x), E(y), E(w), E(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = _ANCHOR[anchor]
    paras = content if isinstance(content, list) else str(content).split("\n")
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = _ALIGN[align]
        segs = para if isinstance(para, list) else [(para, {})]
        top = max([size] + [st.get("size", size) for _, st in
                            [(s, {}) if isinstance(s, str) else s for s in segs]])
        p.line_spacing = Pt(top * lh / 2.0)
        for seg in segs:
            t, st = (seg, {}) if isinstance(seg, str) else seg
            r = p.add_run()
            r.text = t
            _style_run(r, st.get("size", size), st.get("color", color), st.get("weight", weight))
    if name:
        tb.name = name
    return tb


def picture(box, x, y, w, h, path, name=None):
    """그림을 상자에 맞춰 가운데를 남기고 자릅니다(비율 유지)."""
    pic = box.shapes.add_picture(path, E(x), E(y), E(w), E(h))
    iw, ih = pic.image.size
    box_r, img_r = float(w) / h, float(iw) / ih
    if img_r > box_r:
        cut = (1 - box_r / img_r) / 2
        pic.crop_left = pic.crop_right = cut
    elif img_r < box_r:
        cut = (1 - img_r / box_r) / 2
        pic.crop_top = pic.crop_bottom = cut
    if name:
        pic.name = name
    return pic


# ── 부품 ───────────────────────────────────────────────────────────────
def divider(box, y=123, x=31, w=1846):
    """제목 아래 구분선 — 가는 선 · 체크 띠 · 굵은 막대. 모든 장에 같은 자리입니다."""
    g = box.shapes.add_group_shape()
    g.name = "frame:divider"
    rect(g, x, y + 4, w - 339, 2, "accent_dim")
    sx = x + w - 334
    for i in range(24):
        rect(g, sx + 5 * i, y + (2 if i % 2 == 0 else 7), 5, 5, "accent_dim")
    rect(g, x + w - 213, y + 1, 213, 10, "accent_dim")
    return g


def header(box, title, page=None, chapter_no=None, chapter_name=None):
    """장 머리 — 장 번호 · 장 이름 · 제목 · 쪽 번호 · 구분선."""
    if chapter_no:
        text(box, 42, 24, 60, 22, chapter_no, 18, "accent", "sb", name="frame:chapter-no")
        if chapter_name:
            nx = 42 + text_width(chapter_no, 18) + 15
            text(box, nx, 24, 900, 22, chapter_name, 18, "text3", "sb", name="frame:chapter-name")
    text(box, 42, 65, 1600, 48, title, 40, "text1", "b", name="frame:title")
    if page is not None:
        text(box, 1678, 28, 200, 22, str(page), 18, "text3", "r", align="r", name="frame:page")
    divider(box)


def lead(box, deck, where, content, y=None):
    """요약 문장 — 장의 첫 문장. 두 줄을 넘기면 경고합니다. 끝 y를 돌려줍니다."""
    y = GRID["top"] if y is None else y
    n = lines_needed(content, 24, GRID["width"])
    if n > 2:
        deck.warn(where, "요약 문장이 %d줄입니다 — 두 줄 안으로 줄입니다" % n)
    h = n * 36
    text(box, GRID["margin"], y, GRID["width"], h, content, 24, "text2", "r", lh=1.5)
    return y + h


def card(box, x, y, w, h, focus=False):
    """카드 — 바탕 한 단계 위 + 모서리 장식. focus는 강조 테두리와 강조색 장식입니다."""
    em = "em:focus" if focus else None
    if focus:   # 테두리는 선 가운데에 그려지므로 1px 안으로 들여 바깥 끝을 카드 끝에 맞춥니다
        rect(box, x + 1, y + 1, w - 2, h - 2, "surface", "accent", 2, name=em)
    else:
        rect(box, x, y, w, h, "surface")
    d = DECO["sm" if h < SMALL_CARD_H else "lg"]
    tw, th = d["tl"]
    c = "accent" if focus else "deco"
    poly(box, [(x, y), (x + tw, y), (x, y + th)], c, name=em)
    bh = d["br_h"]
    L = min(round(w * DECO_RATIO), d["br_max"])
    poly(box, [(x + w - L + bh, y + h - bh), (x + w, y + h - bh), (x + w, y + h), (x + w - L, y + h)], c, name=em)


PILL_TONE = {                          # (바탕, 글자)
    "neutral": ("raised", "text2"),
    "strong": ("raised", "text1"),
    "muted": ("raised", "text3"),
    "key": ("raised", "accent"),
    "accent": ("accent", "text1"),
}


def pill_width(label, size=16):
    return int(round(text_width(label, size) + 2 * SIZE["pill_pad"]))


def pill(box, x, y, label, tone="neutral", em=None):
    """알약 — 높이 32 · 둥근 끝. 상태 · 단계 · 수치를 담습니다. 폭을 돌려줍니다."""
    bg, fg = PILL_TONE[tone]
    w = pill_width(label)
    name = em if tone in ("key", "accent") else None
    rect(box, x, y, w, SIZE["pill_h"], bg, radius=SIZE["pill_r"], name=name)
    text(box, x, y, w, SIZE["pill_h"], label, 16, fg, "sb", align="c", anchor="m", name=name)
    return w


def flow(box, deck, where, x, y, items, max_w):
    """흐름 알약 — 단계 알약을 → 로 잇습니다. 핵심 단계는 key로 강조합니다."""
    cx = x
    for i, it in enumerate(items):
        label = it if isinstance(it, str) else it["text"]
        key = isinstance(it, dict) and it.get("key")
        cx += pill(box, cx, y, label, "key" if key else "neutral", em="em:key")
        if i < len(items) - 1:
            text(box, cx + 8, y + 4, 15, 22, "→", 16, "text3")
            cx += 34
    if cx - x > max_w:
        deck.warn(where, "흐름 알약이 카드 폭을 %dpx 넘습니다 — 단계를 줄이거나 나눕니다" % (cx - x - max_w))
    return cx


def rows(box, x, y, w, items):
    """이름–값 줄 칸 — 높이 44, 사이 8. 핵심 줄은 이름만 강조색입니다. 끝 y를 돌려줍니다."""
    col = max(text_width(it["name"], 17) for it in items) + 37
    for it in items:
        key = it.get("key")
        rect(box, x, y, w, SIZE["row_h"], "raised", radius=SIZE["row_r"])
        text(box, x + 20, y + 11, col, 22, it["name"], 17, "accent" if key else "text1", "sb",
             lh=1.3, name="em:key" if key else None)
        if it.get("value"):
            text(box, x + 20 + col, y + 12, w - col - 40, 20, it["value"], 15, "text3", "r", lh=1.3)
        y += SIZE["row_h"] + SIZE["row_gap"]
    return y


def metric(box, x, y, label, values):
    """라벨 + 수치 알약 — 「무엇을 잰 값인가」를 왼쪽 라벨로 붙입니다."""
    text(box, x, y + 6, 160, 20, label, 16, "text3", "r")
    cx = x + 168
    for v in values:
        cx += pill(box, cx, y, v, "strong") + 23


def section_head(box, x, y, no, title):
    """소절 머리 — 번호(강조색)와 이름."""
    text(box, x, y, 40, 29, no, 24, "accent", "sb", name="em:section")
    text(box, x + 42, y, 900, 29, title, 24, "text1", "sb")


def conclusion(box, content, notes=None):
    """결론 바 — 장 맨 아래, 이 장이 말하는 것 한 줄. 왼쪽 막대만 강조색입니다."""
    notes = notes or []
    h = SIZE["bar_h"] + 26 * len(notes)
    y = GRID["bottom"] - h
    rect(box, GRID["margin"], y, GRID["width"], h, "surface")
    rect(box, GRID["margin"], y, SIZE["bar_mark"], h, "accent", name="em:conclusion")
    text(box, 102, y + 17, GRID["width"] - 72, 30, content, 21, "text1", "sb", lh=1.4)
    for i, n in enumerate(notes):
        text(box, 102, y + 56 + 26 * i, GRID["width"] - 72, 20, n, 15, "text3", "r", lh=1.3)
    return y


def connector(box, x1, x2, y, label=None):
    """전환 화살표 — 두 카드 사이의 「무엇이 되면 넘어가는가」. 조건 알약을 아래에 답니다."""
    rect(box, x1, y, x2 - x1 - 10, 2, "accent", name="em:transition")
    poly(box, [(x2 - 12, y - 7), (x2, y + 1), (x2 - 12, y + 9)], "accent", name="em:transition")
    if label:
        w = pill_width(label)
        pill(box, x1 + (x2 - x1 - w) / 2.0, y + 20, label, "accent", em="em:transition")


def chevrons(box, x, y):
    """비교 화살표 — 흐린 것에서 강조색으로 세 겹. 「왼쪽에서 오른쪽으로 바뀐다」를 그립니다."""
    for i, c in enumerate(("deco", "text3", "accent")):
        sh = box.shapes.add_shape(MSO_SHAPE.CHEVRON, E(x + 22 * i), E(y), E(28), E(40))
        _clean(sh)
        _paint(sh, c)
        if c == "accent":
            sh.name = "em:transition"


def image_slot(box, x, y, w, h, path=None, label="이미지", name=None):
    """그림 자리 — 그림이 있으면 맞춰 자르고, 없으면 자리 표시를 둡니다."""
    if path:
        return picture(box, x, y, w, h, path, name=name)
    rect(box, x, y, w, h, "surface", name=name)
    text(box, x, y, w, h, "그림 자리 · %s" % label, 16, "text3", "r", align="c", anchor="m", name=name)
