# -*- coding: utf-8 -*-
# v1.0 · 2026-11-06: 처음 만듦 — 표지 · 목차 · 비교 · 구조 · 표 · 번호 목록 · 막대 비교 · 마무리
"""patterns — 장 유형 하나가 한 함수입니다

각 함수는 (덱, 장 입력, 쪽 정보)를 받아 한 장을 그립니다. 좌표는 `deckkit`의 그리드 위에 고정해
두었습니다 — 장마다 자리를 새로 정하면 넘길 때 요소가 흔들려 보이기 때문입니다. 장 유형마다
「언제 쓰나」와 한도는 `rules/deck-patterns.md`가 정본입니다.
"""
import os

import deckkit as k
from deckkit import GRID, text, rect, card, pill

M, R, CW = GRID["margin"], GRID["right"], GRID["width"]


def _head(d, s, info):
    sl = d.slide()
    k.header(sl, s["title"], info["page"], info.get("chapter_no"), info.get("chapter_name"))
    return sl


def _img(s, key, base):
    p = s.get(key)
    if p and not os.path.isabs(p):
        p = os.path.join(base, p)
    return p if p and os.path.exists(p) else None


# ── 표지 ──────────────────────────────────────────────────────────────
def cover(d, s, info):
    sl = d.slide()
    k.image_slot(sl, 1040, 0, 880, 1080, _img(s, "image", info["base"]), "표지 그림", name="bleed:art")
    rect(sl, 96, 412, 6, 56, "accent", name="em:cover")
    text(sl, 118, 410, 880, 28, s.get("eyebrow", ""), 20, "accent", "sb", name="em:cover")
    text(sl, 112, 450, 900, 130, s["title"], 96, "text1", "b", lh=1.15)
    if s.get("subtitle"):
        text(sl, 118, 598, 880, 36, s["subtitle"], 24, "text1", "r")
    if s.get("lead"):
        text(sl, 118, 660, 880, 60, s["lead"], 18, "text3", "r", lh=1.6)
    y = 962
    if s.get("author"):
        text(sl, 96, y, 800, 22, s["author"], 18, "text1", "sb")
        y += 32
    for line in s.get("meta", []):
        text(sl, 96, y, 800, 20, line, 16, "text3", "r")
        y += 30


# ── 목차 ──────────────────────────────────────────────────────────────
def toc(d, s, info):
    sl = _head(d, s, info)
    groups = info["chapters"]
    colw = (CW - 2 * 34) / 3.0
    top = 180
    # 장을 순서대로 세 단에 고르게 나눕니다 — 한 단에 몰리면 오른쪽이 비어 보입니다
    per = -(-len(groups) // 3) if groups else 1
    for i, g in enumerate(groups):
        col = i // per
        if i % per == 0:
            y = top
        h = 76 + 28 * len(g["items"]) + 36
        if y + h > GRID["bottom"]:
            d.warn("toc", "목차 %d단이 장 아래로 넘칩니다 — 장 이름을 줄이거나 목차를 두 장으로 나눕니다" % (col + 1))
        x = M + col * (colw + 34)
        rect(sl, x, y, colw, 1, "raised")
        text(sl, x, y + 22, 56, 38, g["no"], 32, "accent", "sb", name="em:index")
        text(sl, x + 58, y + 28, colw - 160, 26, g["title"], 20, "text1", "sb")
        a, b = g["pages"]
        text(sl, x + colw - 120, y + 32, 120, 20, "p. %d" % a if a == b else "p. %d–%d" % (a, b),
             15, "text3", "r", align="r")
        for i, it in enumerate(g["items"]):
            text(sl, x + 58, y + 76 + 28 * i, colw - 58, 20, it, 16, "text2", "r")
        y += h


# ── 비교 — 기존과 제안 ─────────────────────────────────────────────────
def _compare_card(sl, d, side, x, y, w, h, focus):
    card(sl, x, y, w, h, focus)
    text(sl, x + 40, y + 46, w - 80, 26, side["title"], 20, "text1", "sb")
    if side.get("quote"):
        text(sl, x + 40, y + 104, w - 80, 56, side["quote"], 20, "text1", "sb", lh=1.4)
    by = y + h - 130
    if side.get("tag"):
        text(sl, x + 40, by - 28, w - 80, 20, side["tag"], 15, "accent" if focus else "text3", "sb",
             name="em:focus" if focus else None)
    if side.get("body"):
        if k.lines_needed(side["body"], 18, w - 80) > 3:
            d.warn("compare", "「%s」 본문이 세 줄을 넘습니다" % side["title"])
        text(sl, x + 40, by, w - 80, 90, side["body"], 18, "text2", "r", lh=1.6)


def compare(d, s, info):
    sl = _head(d, s, info)
    k.lead(sl, d, "compare", s["lead"])
    feat = s.get("feature")
    y, h = (330, 316) if feat else (300, 420)
    w = 820
    _compare_card(sl, d, s["before"], M, y, w, h, False)
    k.chevrons(sl, M + w + 41, y + h / 2.0 - 20)
    _compare_card(sl, d, s["after"], R - w, y, w, h, True)
    if feat:
        text(sl, M, 676, 600, 20, feat.get("label", ""), 16, "text3", "r")
        rect(sl, M, 708, CW, 1, "raised")
        k.image_slot(sl, M, 738, 256, 270, _img(feat, "image", info["base"]), feat.get("title", ""))
        text(sl, 370, 790, 1400, 30, feat["title"], 24, "text1", "b")
        if feat.get("meta"):
            text(sl, 370, 830, 1400, 22, feat["meta"], 18, "text3", "r")
        if feat.get("body"):
            text(sl, 370, 874, 1480, 110, feat["body"], 17, "text2", "r", lh=1.7)


# ── 구조 — 두 단계 + 전환 + 설계 의도 + 결론 ─────────────────────────────
def _stage(sl, d, st, x, y, w, focus):
    h = 400
    card(sl, x, y, w, h, focus)
    ix, iw = x + 36, w - 72
    if st.get("tag"):
        pill(sl, ix, y + 36, st["tag"], "accent" if focus else "strong", em="em:focus")
    text(sl, ix, y + 84, iw, 38, st["title"], 32, "text1", "b")
    if st.get("meta"):
        text(sl, ix + k.text_width(st["title"], 32) + 48, y + 94, 300, 22, st["meta"], 18, "text3", "r")
    cy = y + 152
    where = "structure:%s" % st["title"]
    if st.get("flow"):
        k.flow(sl, d, where, ix, cy + 4, st["flow"], iw)
        cy += 60
    if st.get("bullets"):
        body = "\n".join("- " + b for b in st["bullets"])
        n = k.lines_needed(body, 18, iw)
        text(sl, ix, cy, iw, n * 30, body, 18, "text2", "r", lh=1.65)
        cy += n * 30 + 20
    if st.get("rows"):
        cy = k.rows(sl, ix, cy, iw, st["rows"])
    if st.get("metric"):
        if cy > y + 330:
            d.warn(where, "카드 내용이 아래 수치 줄과 겹칩니다 — 항목을 줄입니다")
        k.metric(sl, ix, y + 338, st["metric"]["label"], st["metric"]["values"])
    elif cy > y + h - 24:
        d.warn(where, "카드 내용이 카드 밖으로 넘칩니다")


def structure(d, s, info):
    sl = _head(d, s, info)
    k.lead(sl, d, "structure", s["lead"])
    a, b = s["stages"]
    y = 270
    lw, rw = 955, 550
    _stage(sl, d, a, M, y, lw, False)
    _stage(sl, d, b, R - rw, y, rw, True)
    k.connector(sl, M + lw + 8, R - rw - 6, y + 199, s.get("transition"))
    it = s.get("intent")
    if it:
        k.section_head(sl, M, 716, it.get("no", "01"), it.get("title", "설계 의도"))
        cards = it["cards"]
        n = len(cards)
        cw = (CW - GRID["gap"] * (n - 1)) / float(n)
        for i, c in enumerate(cards):
            x = M + i * (cw + GRID["gap"])
            card(sl, x, 762, cw, 170)
            text(sl, x + 28, 788, cw - 56, 26, c["title"], 20, "text1", "sb", lh=1.3)
            if k.lines_needed(c["body"], 17, cw - 56) > 3:
                d.warn("structure", "의도 카드 「%s」가 세 줄을 넘습니다" % c["title"])
            text(sl, x + 28, 828, cw - 56, 90, c["body"], 17, "text2", "r", lh=1.6)
    if s.get("conclusion"):
        k.conclusion(sl, s["conclusion"])


# ── 표 ────────────────────────────────────────────────────────────────
def table(d, s, info):
    sl = _head(d, s, info)
    groups = s.get("groups")
    cols = s["columns"]
    widths = [c["w"] for c in cols]
    limit = 1430 if groups else CW
    if sum(widths) > limit:
        d.warn("table", "열 폭 합이 %d로 %d를 넘습니다" % (sum(widths), limit))
    top = 175
    if s.get("lead"):
        top = k.lead(sl, d, "table", s["lead"]) + 24
    xs = [M]
    for w in widths[:-1]:
        xs.append(xs[-1] + w)
    for x, c in zip(xs, cols):
        text(sl, x, top, c["w"] - 12, 22, c["label"], 16, "text1", "sb")
    tw = sum(widths)
    rect(sl, M, top + 37, tw, 2, "accent_dim", name="frame:table-head")
    hl = set(s.get("highlight", []))
    bottom = GRID["bottom"]
    if s.get("conclusion"):
        bottom = k.conclusion(sl, s["conclusion"], s.get("notes")) - 16
    pitch = 62
    y0 = top + 39
    if y0 + pitch * len(s["rows"]) > bottom:
        d.warn("table", "행 %d개가 장에 들어가지 않습니다 — 표를 나눕니다" % len(s["rows"]))
    for r, row in enumerate(s["rows"]):
        ry = y0 + r * pitch
        strong = r in hl
        for ci, (x, c) in enumerate(zip(xs, cols)):
            color = "text1" if strong else ("text3" if ci == 0 else "text2")
            text(sl, x, ry + 20, c["w"] - 12, 22, str(row[ci]), 16, color, "sb" if strong else "r",
                 name="em:key" if strong and ci == 0 else None)
        rect(sl, M, ry + pitch - 1, tw, 1, "raised")
    if groups:
        gx = M + 1464
        text(sl, gx, top, 300, 22, s.get("group_label", ""), 16, "text1", "sb")
        for g in groups:
            gy = y0 + g["from"] * pitch + 8
            gh = (g["to"] - g["from"] + 1) * pitch - 16
            rect(sl, gx, gy, 3, gh, "accent" if g.get("key") else "deco",
                 name="em:focus" if g.get("key") else None)
            text(sl, gx + 20, gy, 300, gh, g["label"], 16, "text1", "sb", anchor="m")


# ── 번호 목록 — 문제와 대응 ────────────────────────────────────────────
def numbered(d, s, info):
    sl = _head(d, s, info)
    y = 240
    if s.get("lead"):
        y = k.lead(sl, d, "numbered", s["lead"]) + 36
    labels = s.get("labels")
    if labels:
        text(sl, 170, y, 500, 20, labels[0], 15, "text3", "r")
        text(sl, 760, y, 500, 20, labels[1], 15, "text3", "r")
        y += 36
    items = s["items"]
    pitch = min(140.0, (GRID["bottom"] - y + 20) / len(items))
    h = pitch - 20
    for i, it in enumerate(items):
        cy = y + i * pitch
        card(sl, M, cy, CW, h)
        mid = cy + h / 2.0
        text(sl, 102, mid - 24, 64, 48, "%02d" % (i + 1), 40, "accent", "b", name="em:index")
        text(sl, 170, mid - 13, 500, 26, it["title"], 20, "text1", "sb")
        if it.get("answer"):
            sh = sl.shapes.add_shape(k.MSO_SHAPE.CHEVRON, k.E(680), k.E(mid - 9), k.E(10), k.E(18))
            k._clean(sh)
            k._paint(sh, "text3")
            text(sl, 760, mid - 12, 900, 24, it["answer"], 18, "text2", "r")
        if it.get("ref"):
            w = k.pill_width(it["ref"])
            pill(sl, R - 36 - w, mid - 16, it["ref"], "muted")


# ── 막대 비교 ─────────────────────────────────────────────────────────
def bars(d, s, info):
    sl = _head(d, s, info)
    items = s["items"]
    hi = s.get("highlight")
    unit = s.get("unit", "")
    vmax = max(float(it["value"]) for it in items)
    scale = 900.0 / vmax
    top, area = 170, 790
    pitch = min(64.0, area / len(items))      # 항목이 적으면 간격을 넓혀 세로를 채웁니다
    bh = min(32.0, pitch * 0.6)
    for i, it in enumerate(items):
        y = top + i * pitch
        strong = it["label"] == hi
        ty = y + bh / 2.0 - 11
        text(sl, M, ty, 210, 22, it["label"], 16, "text1" if strong else "text2",
             "sb" if strong else "r", align="r")
        bw = max(2, float(it["value"]) * scale)
        rect(sl, 290, y, bw, bh, "accent" if strong else "deco", name="em:key" if strong else None)
        text(sl, 300 + bw, ty, 160, 22, "%g%s" % (float(it["value"]), unit),
             16 if strong else 15, "text1" if strong else "text3", "sb" if strong else "r")
    if s.get("average", True):
        avg = sum(float(it["value"]) for it in items) / len(items)
        ax = 290 + avg * scale
        end = top + len(items) * pitch
        rect(sl, ax, top - 10, 1, end - top + 10, "text3")
        text(sl, ax - 100, end + 8, 200, 20, "평균 %.1f%s" % (avg, unit), 15, "text3", "r", align="c")
    sm = s.get("summary")
    if sm:
        card(sl, 1330, 170, 526, 470)
        text(sl, 1366, 206, 454, 26, sm["title"], 20, "text1", "sb")
        text(sl, 1366, 256, 454, 200, "\n".join(sm.get("lines", [])), 17, "text2", "r", lh=1.6)
        if sm.get("note"):
            text(sl, 1366, 530, 454, 80, sm["note"], 15, "text3", "r", lh=1.6)
    side = s.get("side")
    if side:
        text(sl, 1330, 690, 526, 26, side["title"], 20, "text1", "sb")
        text(sl, 1330, 734, 526, 200, side["body"], 17, "text2", "r", lh=1.6)


# ── 마무리 ────────────────────────────────────────────────────────────
def closing(d, s, info):
    sl = d.slide()
    if s.get("eyebrow"):
        text(sl, M, 410, CW, 28, s["eyebrow"], 20, "accent", "sb", align="c", name="em:cover")
    text(sl, M, 450, CW, 120, s["title"], 96, "text1", "b", align="c", lh=1.15)
    if s.get("subtitle"):
        text(sl, M, 596, CW, 36, s["subtitle"], 24, "text3", "r", align="c")
    k.divider(sl, y=680, x=660, w=600)


PATTERNS = {
    "cover": cover,
    "toc": toc,
    "compare": compare,
    "structure": structure,
    "table": table,
    "numbered": numbered,
    "bars": bars,
    "closing": closing,
}
