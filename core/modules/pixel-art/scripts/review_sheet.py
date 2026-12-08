# -*- coding: utf-8 -*-
"""검토 시트 — 한 판의 그림을 검토자(에이전트 · 사람)가 한 장으로 읽도록 펼칩니다

왜 이 도구인가 (rules/pixel-review-loop.md §4)
--------------------------------------------
  만드는 에이전트가 그리고 고치면, 검토하는 에이전트가 그림만 보고 판정합니다. 검토하는 쪽은 재생을 보지
  못하고 멈춘 PNG만 읽으므로, 한 판의 프레임을 **한 장**에 모아 1배 · 확대 · 실루엣 · 명도 · 겹쳐 보기로
  펼칩니다. 눈이 놓치는 것(색 · 접지 · 반복 이음매 · 끝맺음)은 frame_check.py가 숫자로 잡습니다.
  이 도구는 판정하지 않습니다 — 보는 도구입니다.

구획 (위에서 아래로, 구획마다 이름표)
-----------------------------------
  1배        프레임마다 실제 크기 — 칸 왼쪽은 밝은 바탕(#E8E4DC), 오른쪽은 어두운 바탕(#1E1E28).
             --ref가 있으면 기준 그림을 그림 높이(불투명 상자 높이)에 맞춰 첫 줄 끝에 둡니다
  확대 ×N    최근접 확대 · 회색 바탕. --spec이 있으면 기준선(노랑, 이름표는 줄 맨 앞 칸)과 중심선(하늘색)을
             그림 뒤에 긋고, --grid면 1px 점 격자를 얹습니다. 기준 그림도 같은 화면 높이로 첫 줄 끝에 둡니다
  실루엣 ×M  불투명 칸을 어두운 한 색으로, 흰 바탕 위에 — 윤곽만으로 읽히는지 (M = N의 절반, 적어도 2)
  명도 ×M    회색조(밝기만, 알파는 그대로) · 회색 바탕 — 파츠가 명도만으로 갈리는지 (rules/pixel-style.md §7-3)
  겹쳐 보기  프레임이 2개 이상일 때. 앞 프레임(k-1)을 옅은 분홍으로 깔고 그 위에 프레임 k를 얹어
             「k-1 → k」로 적습니다. 간격이 고른지 · 한 프레임만 튀는지가 멈춘 그림에서 보입니다.
             이름표 끝의 숫자는 두 프레임 사이에 바뀐 칸 수입니다. --loop면 마지막 → 0도 넣습니다
  칸 아래에는 프레임 번호와 ms(--ms나 --json에 있을 때)를 적습니다.

견주기 (--compare)
-----------------
  입력 하나가 시안 하나입니다. 시안마다 한 줄 — 파일 이름 · 1배 밝은 바탕 · 1배 어두운 바탕 · 확대 칸들.
  열은 모든 시안에서 같은 프레임 번호이고, 프레임이 --cols보다 많으면 고르게 골라 냅니다(처음과 끝은 늘 넣음).
  어떤 시안에 없는 번호는 「없음」 칸으로 둡니다. --ref가 있으면 맨 위에 기준 그림 줄을 둡니다.

입력과 맞춤
----------
  PNG 여러 장 — 한 장이 한 프레임입니다. --cell이나 --json을 주면 한 장을 시트로 보고 자릅니다
  (frame_check.py의 자르기를 그대로 씁니다. --cell은 완전히 빈 칸을 건너뛰고, --frames를 주면 빈 칸도 셉니다).
  확대 배율은 주지 않으면 확대 한 줄(기준선 이름표 칸 + 프레임 칸들 + 기준 그림)이 약 1800px 안에 들도록
  2~10에서 고릅니다. 그래도 넘치면 2로 두니, 프레임이 많으면 --cols를 줄이거나 --zoom을 줍니다.
  파일 이름이 겹치면(판마다 같은 이름) 겹치지 않을 때까지 위 폴더 이름을 붙여 적습니다.
  기준 그림은 --ref-crop(x0,y0,x1,y1 — 끝 좌표는 넣지 않음)이 없으면 투명한 테두리를 잘라 내고 씁니다.
  높이를 맞출 때 키우면 최근접, 줄이면 부드럽게(Lanczos) 바꿉니다.
  이름표는 한글 글꼴(맑은 고딕 · 애플 SD 고딕 Neo · 나눔고딕 · Noto CJK)로 쓰고, 찾지 못하면 Pillow 기본 글꼴과
  영문 이름표로 씁니다.

사용법
------
    python review_sheet.py 걷기.png --cell 64 --spec spec/design/pixel-spec-field.json --loop \\
        --out export/review/걷기/r01-sheet.png
    python review_sheet.py 시트.png --json 시트.json --tag idle --ref 참고.png --ref-crop 10,0,120,160 --out r01-sheet.png
    python review_sheet.py --compare 시안a.png 시안b.png 시안c.png --spec 사양.json --out export/review/불꽃/drafts.png
    python review_sheet.py --selftest     합성 프레임으로 시트를 만들어 구획이 제자리에 그려지는지 봅니다
"""
import argparse
import contextlib
import io
import json
import math
import os
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

import frame_check  # 시트 자르기(cut_grid · cut_json · parse_size) · 불투명 상자(measure) · 바뀐 칸 수(diff_count)
import spec as specmod  # 출력 인코딩 맞추기 · 사양 파일(기준선 · 중심선)

# --- 색 · 치수 -------------------------------------------------------------
LIGHT = (232, 228, 220, 255)      # 1배 밝은 바탕 #E8E4DC
DARK = (30, 30, 40, 255)          # 1배 어두운 바탕 #1E1E28
MID = (128, 128, 128, 255)        # 확대 · 명도 바탕 — 중간 회색. 명도 칸에 색이 끼지 않게 무채색
GUTTER = (56, 56, 64, 255)        # 기준선 이름표 칸 바탕 — 노란 글자가 읽히게 어둡게
PAPER = (255, 255, 255, 255)      # 실루엣 · 겹쳐 보기 바탕
INK = (28, 26, 36, 255)           # 실루엣 — 불투명 칸
INK_SEMI = (176, 174, 184, 255)   # 실루엣 — 반투명 칸(반투명 층)
TINT = (244, 150, 172, 255)       # 겹쳐 보기 — 앞 프레임
YELLOW = (255, 230, 0, 255)       # 기준선 (lineup.py와 같은 색)
CYAN = (0, 220, 255, 255)         # 중심선
DOT = (16, 16, 24, 110)           # 1px 점 격자
SHEET = (246, 244, 240)           # 시트 바탕
BORDER = (176, 172, 164)          # 칸 테두리
TEXT = (36, 34, 44)
SUBTEXT = (100, 96, 108)

PAD, GAP, MARGIN, CAP_GAP = 5, 6, 16, 4    # 칸 안 여백 · 칸 사이 · 시트 가장자리 · 그림과 이름표 사이
MAX_W = 1800                               # 확대 한 줄의 목표 폭(자동 배율)
ZOOM_MIN, ZOOM_MAX = 2, 10
NAME_W = 240                               # 견주기 시안 이름 칸의 최대 폭
LEAD = 16                                  # 기준선 이름표와 선 높이를 잇는 이끔선 자리

# --- 글꼴 · 이름표 -----------------------------------------------------------
FONT_FILES = (
    "C:/Windows/Fonts/malgun.ttf",                                  # Windows — 맑은 고딕
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",                   # macOS — 애플 SD 고딕 Neo
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",              # Linux — 나눔고딕
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",       # Linux — Noto CJK
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "malgun.ttf", "AppleSDGothicNeo.ttc", "NanumGothic.ttf", "NotoSansCJK-Regular.ttc",  # 글꼴 폴더에서 이름으로
)

# 이름표 — (한글, 한글 글꼴이 없을 때 쓰는 영문)
WORDS = {
    "title": ("검토 시트", "Review sheet"),
    "dash": (" — ", " - "),
    "sep": (" · ", " / "),
    "frames": ("프레임 %d개", "%d frames"),
    "drafts": ("시안 %d개", "%d drafts"),
    "size": ("%d×%dpx", "%dx%dpx"),
    "zoomx": ("확대 ×%d", "zoom x%d"),
    "spec": ("사양 %s", "spec %s"),
    "ref_is": ("기준 그림 %s", "ref %s"),
    "loop": ("반복", "loop"),
    "one": ("1배 — 칸마다 왼쪽: 밝은 바탕 #E8E4DC · 오른쪽: 어두운 바탕 #1E1E28",
            "1x - left: light #E8E4DC / right: dark #1E1E28"),
    "one_ref": (" · 첫 줄 끝: 기준 그림(그림 높이에 맞춤)", " / first row end: ref (scaled to subject height)"),
    "zoom": ("확대 ×%d — 최근접 · 회색 바탕", "zoom x%d - nearest, grey"),
    "zoom_lines": (" · 노랑: 사양 기준선(그림 뒤) · 하늘색: 중심선", " / yellow: spec anchors (behind art) / cyan: center"),
    "zoom_grid": (" · 점: 1px 격자", " / dots: 1px grid"),
    "zoom_ref": (" · 첫 줄 끝: 기준 그림(같은 화면 높이, 양옆 눈금 = 기준선)",
                 " / first row end: ref (same height, side ticks = anchors)"),
    "sil": ("실루엣 ×%d — 불투명 칸을 한 색으로, 흰 바탕", "silhouette x%d - opaque pixels in one colour on white"),
    "sil_semi": (" · 옅은 회색: 반투명 칸", " / light grey: semi-transparent"),
    "value": ("명도 ×%d — 회색조(밝기만) · 회색 바탕 — 파츠가 명도만으로 갈리는지",
              "value x%d - grayscale luminance on grey"),
    "onion": ("겹쳐 보기 ×%d — 분홍: 앞 프레임(k-1) · 그 위: 프레임 k · 숫자: 바뀐 칸 수",
              "onion x%d - pink: previous frame (k-1), on top: frame k, number: changed pixels"),
    "onion_loop": (" · 마지막 → 0 포함", " / includes last -> 0"),
    "onion_cap": ("%d → %d · %d칸", "%d->%d d=%d"),
    "compare": ("견주기 — 시안마다 한 줄 · 열은 모든 시안에서 같은 프레임 번호",
                "compare - one row per draft, same frame index per column"),
    "picked": ("프레임 %s", "frames %s"),
    "light": ("1배 밝은 바탕", "1x light"),
    "dark": ("1배 어두운 바탕", "1x dark"),
    "ref": ("기준 그림", "ref"),
    "missing": ("%d · 없음", "%d - none"),
    "ms": ("%d · %dms", "%d - %dms"),
    "no_lines": ("기준선 없음 — 사양 캔버스 %d×%d와 프레임 크기 %s가 다릅니다",
                 "no anchor lines - spec canvas %dx%d differs from frame size %s"),
}


class Fonts:
    """글꼴 묶음 — 한글 글꼴을 못 찾으면(또는 korean=False면) Pillow 기본 글꼴과 영문 이름표를 씁니다."""

    def __init__(self, korean=True):
        self.path = None
        for p in FONT_FILES if korean else ():
            try:
                ImageFont.truetype(p, 12)
            except OSError:
                continue
            self.path = p
            break
        self.ko = self.path is not None
        self.title, self.head, self.cap = self._load(20), self._load(15), self._load(13)

    def _load(self, size):
        if self.ko:
            return ImageFont.truetype(self.path, size)
        try:
            return ImageFont.load_default(size)          # Pillow 10.1 이상 — 크기를 받습니다
        except TypeError:
            return ImageFont.load_default()

    def word(self, key, *args):
        s = WORDS[key][0 if self.ko else 1]
        return s % args if args else s

    def plain(self, text):
        """이 글꼴이 그릴 수 있는 글로 — 영문 글꼴이면 한글 · 기호를 ?로 바꿉니다."""
        return text if self.ko else str(text).encode("ascii", "replace").decode("ascii")

    def width(self, text, font):
        return int(math.ceil(font.getlength(text))) if text else 0

    def line(self, font):
        """한 줄 높이."""
        try:
            ascent, descent = font.getmetrics()
            return ascent + descent
        except AttributeError:                           # 옛 비트맵 기본 글꼴
            return font.getbbox("Ag")[3] + 2

    def fit(self, text, font, max_w):
        """max_w 안에 들게 — 넘치면 끝을 줄이고 말줄임표를 붙입니다."""
        text = self.plain(text)
        if self.width(text, font) <= max_w:
            return text
        dots = "…" if self.ko else "..."
        while text and self.width(text + dots, font) > max_w:
            text = text[:-1]
        return text + dots


# --- 칸과 시트 짜기 ----------------------------------------------------------
class Cell:
    """칸 하나 — 바탕까지 그린 그림(im) 또는 글(text), 그림 아래 이름표(cap), 자리 기록(marks).

    marks: [(종류, 프레임 번호, 시안 번호, 그림 안 상자 (x0, y0, x1, y1))] — 시트를 짠 뒤 시트 좌표로 바꿔
    돌려줍니다. 자기 시험이 이 자리에서 시트를 잘라 구획이 제대로 그려졌는지 봅니다.
    """

    def __init__(self, im=None, cap="", marks=(), text="", border=True):
        self.im, self.cap, self.marks, self.text, self.border = im, cap, list(marks), text, border


def cell_size(c, fonts):
    """칸의 (폭, 높이) — 그림 · 이름표 · 여백을 모두 넣은 크기. 글 칸은 줄바꿈(\\n)으로 여러 줄을 씁니다."""
    if c.im is None:
        lines = c.text.split("\n")
        return max(fonts.width(t, fonts.head) for t in lines) + 2 * PAD, len(lines) * fonts.line(fonts.head) + 2 * PAD
    w = max(c.im.width, fonts.width(c.cap, fonts.cap)) + 2 * PAD
    return w, c.im.height + 2 * PAD + (CAP_GAP + fonts.line(fonts.cap) if c.cap else 0)


def assemble(rows, fonts):
    """줄 목록을 한 장으로 짭니다.

    rows: ("text", 글, 글꼴, 색) · ("cells", [Cell], 열 폭 목록 또는 None) · ("space", px)
    돌려주는 값: (시트 RGB 그림, 자리 목록 [{"kind", "i", "d", "box"}])
    """
    def widths(cells, colw):
        return [max(cell_size(c, fonts)[0], colw[j] if colw and j < len(colw) else 0) for j, c in enumerate(cells)]

    dims = []
    for r in rows:
        if r[0] == "text":
            dims.append((fonts.width(r[1], r[2]), fonts.line(r[2]) + 2))
        elif r[0] == "space":
            dims.append((0, r[1]))
        else:
            ws = widths(r[1], r[2])
            dims.append((sum(ws) + GAP * (len(ws) - 1), max(cell_size(c, fonts)[1] for c in r[1])))
    sheet = Image.new("RGB", (max(w for w, _ in dims) + 2 * MARGIN, sum(h for _, h in dims) + 2 * MARGIN), SHEET)
    draw = ImageDraw.Draw(sheet)
    places, y = [], MARGIN
    for r, (_, rh) in zip(rows, dims):
        if r[0] == "text":
            draw.text((MARGIN, y), r[1], font=r[2], fill=r[3])
        elif r[0] == "cells":
            x = MARGIN
            for c, cw in zip(r[1], widths(r[1], r[2])):
                if c.im is None:                                 # 글 칸 — 왼쪽 맞춤, 줄마다
                    ix, iy = x + PAD, y + PAD
                    for j, t in enumerate(c.text.split("\n")):
                        draw.text((ix, iy + j * fonts.line(fonts.head)), t, font=fonts.head, fill=TEXT)
                else:                                            # 그림 칸 — 가운데 맞춤 · 테두리 · 이름표
                    ix, iy = x + (cw - c.im.width) // 2, y + PAD
                    sheet.paste(c.im, (ix, iy), c.im)
                    if c.border:
                        draw.rectangle((ix - 1, iy - 1, ix + c.im.width, iy + c.im.height), outline=BORDER)
                    if c.cap:
                        draw.text((x + (cw - fonts.width(c.cap, fonts.cap)) // 2, iy + c.im.height + CAP_GAP),
                                  c.cap, font=fonts.cap, fill=TEXT)
                for kind, i, d, (x0, y0, x1, y1) in c.marks:
                    places.append({"kind": kind, "i": i, "d": d, "box": (ix + x0, iy + y0, ix + x1, iy + y1)})
                x += cw + GAP
        y += rh
    return sheet, places


def wrap(cells, cols, tail=(), lead=None):
    """칸을 cols개씩 줄로 나눕니다. tail은 첫 줄 끝에, lead는 줄마다 맨 앞에 붙습니다."""
    rows = []
    for j in range(0, len(cells), cols):
        row = ([lead] if lead is not None else []) + cells[j:j + cols] + (list(tail) if j == 0 else [])
        rows += [("cells", row, None), ("space", GAP)]
    return rows


# --- 칸 그리기 ---------------------------------------------------------------
def on_bg(im, size, xy, bg):
    """bg 바탕(size) 위 xy 자리에 im을 얹은 그림."""
    out = Image.new("RGBA", size, bg)
    out.alpha_composite(im, xy)
    return out


def pair_cell(im, cap, kind="one", i=None, top=0, h=None):
    """1배 칸 — 왼쪽 밝은 바탕, 오른쪽 어두운 바탕에 같은 그림을 실제 크기로. 기준 그림은 높이 h 바탕의 top 줄에."""
    w, h = im.width, h or im.height
    out = Image.new("RGBA", (w * 2, h), LIGHT)
    out.paste(DARK, (w, 0, w * 2, h))
    out.alpha_composite(im, (0, top))
    out.alpha_composite(im, (w, top))
    return Cell(out, cap, [(kind + "_light", i, None, (0, 0, w, h)), (kind + "_dark", i, None, (w, 0, w * 2, h))])


def scale_ref(ref, h):
    """기준 그림을 높이 h로 — 키울 때는 최근접, 줄일 때는 부드럽게(투명 가장자리가 번지지 않게 곱한 알파로)."""
    h = max(1, int(round(h)))
    w = max(1, int(round(ref.width * h / float(ref.height))))
    if h >= ref.height:
        return ref.resize((w, h), Image.NEAREST)
    return ref.convert("RGBa").resize((w, h), Image.LANCZOS).convert("RGBA")


def zoom_cell(im, z, lines=None, grid=False):
    """확대 칸 — 회색 바탕에 기준선 · 중심선을 먼저 긋고(그림이 선을 가립니다) 최근접으로 키운 그림을 얹습니다.
    grid면 칸마다 왼쪽 위 모서리에 점 하나."""
    w, h = im.width * z, im.height * z
    out = Image.new("RGBA", (w, h), MID)
    if lines:
        draw = ImageDraw.Draw(out)
        for _, y in lines["anchors"]:
            draw.line([(0, y * z + z // 2), (w - 1, y * z + z // 2)], fill=YELLOW)
        cx = min(w - 1, int(lines["center_x"] * z))
        draw.line([(cx, 0), (cx, h - 1)], fill=CYAN)
    out.alpha_composite(im.resize((w, h), Image.NEAREST))
    if grid:
        dots = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        px = dots.load()
        for y in range(0, h, z):
            for x in range(0, w, z):
                px[x, y] = DOT
        out.alpha_composite(dots)
    return out


def ref_width(ref, bh, z):
    """확대 기준 그림 칸의 폭 — 높이 bh × z로 맞춘 기준 그림 + 양옆 눈금 자리."""
    return int(round(ref.width * bh * z / float(ref.height))) + 2 * max(6, z)


def ref_zoom_cell(rs, fh, top, z, lines, fonts):
    """확대 기준 그림 — 그림 상자와 같은 화면 높이(rs)를 같은 자리(top × z)에 둡니다. 기준선은 양옆 눈금으로만
    긋습니다 — 기준 그림을 가리지 않고 우리 기준선이 기준 그림의 어디에 오는지 견주게."""
    side = max(6, z)
    w, h = rs.width + 2 * side, fh * z
    out = on_bg(rs, (w, h), (side, top * z), MID)
    if lines:
        draw = ImageDraw.Draw(out)
        for _, y in lines["anchors"]:
            yy = y * z + z // 2
            draw.line([(0, yy), (side - 2, yy)], fill=YELLOW)
            draw.line([(w - side + 1, yy), (w - 1, yy)], fill=YELLOW)
    return Cell(out, fonts.word("ref"), [("ref_zoom", None, None, (0, 0, w, h))])


def gutter_texts(lines, fonts):
    return [fonts.plain("%s %d" % (name, y)) for name, y in lines["anchors"]]


def gutter_width(lines, fonts):
    return 4 + max(fonts.width(t, fonts.cap) for t in gutter_texts(lines, fonts)) + LEAD


def gutter_cell(lines, z, h, fonts):
    """확대 줄 맨 앞의 기준선 이름표 칸. 붙어 있는 기준선은 이름표를 아래로 밀고 이끔선으로 선 높이에 잇습니다."""
    texts = gutter_texts(lines, fonts)
    lh = fonts.line(fonts.cap)
    tw = max(fonts.width(t, fonts.cap) for t in texts)
    w = 4 + tw + LEAD
    pos, nxt = [], 0
    for t, (_, y) in zip(texts, lines["anchors"]):
        cy = y * z + z // 2
        ty = max(cy - lh // 2, nxt)                      # 앞 이름표와 겹치면 아래로 밉니다
        pos.append((t, ty, cy))
        nxt = ty + lh
    out = Image.new("RGBA", (w, max(h, nxt)), GUTTER)
    draw = ImageDraw.Draw(out)
    for t, ty, cy in pos:
        draw.text((4, ty), t, font=fonts.cap, fill=YELLOW)
        draw.line([(4 + tw + 3, ty + lh // 2), (w - 1, cy)], fill=YELLOW)
    return Cell(out)


def silhouette_cell(im, s):
    """실루엣 — 불투명 칸은 어두운 한 색, 반투명 칸은 옅은 회색, 흰 바탕 (rules/pixel-style.md §7-2)."""
    out = Image.new("RGBA", im.size, PAPER)
    src, dst = im.load(), out.load()
    for y in range(im.height):
        for x in range(im.width):
            a = src[x, y][3]
            if a:
                dst[x, y] = INK if a == 255 else INK_SEMI
    return out.resize((im.width * s, im.height * s), Image.NEAREST)


def value_cell(im, s):
    """명도 — 밝기만 남긴 회색조(Pillow L 변환), 알파는 그대로, 회색 바탕 위에 (rules/pixel-style.md §7-3)."""
    lum = im.convert("L")
    gray = Image.merge("RGBA", (lum, lum, lum, im.getchannel("A")))
    return on_bg(gray, im.size, (0, 0), MID).resize((im.width * s, im.height * s), Image.NEAREST)


def onion_cell(prev, cur, z):
    """겹쳐 보기 — 흰 바탕에 앞 프레임의 그린 칸을 옅은 분홍으로 깔고, 그 위에 지금 프레임을 그대로 얹습니다."""
    w, h = max(prev.width, cur.width), max(prev.height, cur.height)
    out = Image.new("RGBA", (w, h), PAPER)
    src, dst = prev.load(), out.load()
    for y in range(prev.height):
        for x in range(prev.width):
            if src[x, y][3]:
                dst[x, y] = TINT
    out.alpha_composite(cur)
    return out.resize((w * z, h * z), Image.NEAREST)


def strip_cell(frames, idx, bg, kind, d, cap):
    """견주기의 1배 띠 — 고른 프레임을 한 바탕 위에 실제 크기로 나란히(사이 2px)."""
    have = [i for i in idx if i < len(frames)]
    fw = max(frames[i].width for i in have)
    fh = max(frames[i].height for i in have)
    out = Image.new("RGBA", (len(have) * (fw + 2) - 2, fh), bg)
    marks = []
    for j, i in enumerate(have):
        x = j * (fw + 2)
        out.alpha_composite(frames[i], (x, 0))
        marks.append((kind, i, d, (x, 0, x + frames[i].width, frames[i].height)))
    return Cell(out, cap, marks)


# --- 맞춤 ---------------------------------------------------------------------
def subject_box(frames):
    """그림 높이 — 불투명 상자가 가장 높은 프레임의 (윗줄 y, 높이). 불투명 칸이 없으면 그린 칸(알파 > 0)으로,
    그것도 없으면 캔버스 전체로 봅니다. 기준 그림을 이 높이 · 이 자리에 맞춥니다."""
    best = None
    for f in frames:
        box = frame_check.measure(f)["box"]                   # 불투명 칸의 외접 상자(끝 포함)
        if box and (best is None or box[3] - box[1] + 1 > best[1]):
            best = (box[1], box[3] - box[1] + 1)
    if best is None:
        for f in frames:
            bb = f.getchannel("A").getbbox()                  # 그린 칸의 상자(끝 제외)
            if bb and (best is None or bb[3] - bb[1] > best[1]):
                best = (bb[1], bb[3] - bb[1])
    return best or (0, max(f.height for f in frames))


def anchors_for(sp, frames, fonts):
    """사양의 기준선 · 중심선 — 프레임 크기가 사양 캔버스와 같을 때만. 돌려주는 값: (선 정보 또는 None, 알림)."""
    if sp is None:
        return None, ""
    sizes = sorted({f.size for f in frames})
    if sizes != [(sp.width, sp.height)]:
        return None, fonts.word("no_lines", sp.width, sp.height, ", ".join(fonts.word("size", *s) for s in sizes))
    return {"anchors": sorted(sp.anchors.items(), key=lambda kv: kv[1]), "center_x": sp.center_x}, ""


def auto_zoom(row_width):
    """확대 한 줄의 폭이 MAX_W 안에 드는 가장 큰 배율(ZOOM_MIN~ZOOM_MAX). row_width: 배율 → 폭."""
    for z in range(ZOOM_MAX, ZOOM_MIN - 1, -1):
        if row_width(z) <= MAX_W:
            return z
    return ZOOM_MIN


def sample_indices(n, cols):
    """프레임 n개에서 cols개를 고르게 고릅니다 — 처음과 끝은 늘 넣습니다."""
    if n <= cols:
        return list(range(n))
    if cols <= 1:
        return [0]
    return sorted({int(i * (n - 1) / float(cols - 1) + 0.5) for i in range(cols)})


def name_lines(name, fonts):
    """시안 줄 이름표 — NAME_W보다 길면 마지막 「/」에서 두 줄로 나누고, 그래도 길면 줄마다 말줄임표."""
    if fonts.width(fonts.plain(name), fonts.head) <= NAME_W or "/" not in name:
        return fonts.fit(name, fonts.head, NAME_W)
    folder, base = name.rsplit("/", 1)
    return fonts.fit(folder + "/", fonts.head, NAME_W) + "\n" + fonts.fit(base, fonts.head, NAME_W)


def caption(i, ms, fonts):
    """칸 아래 이름표 — 프레임 번호와 ms(알 때)."""
    if ms and i < len(ms) and ms[i] is not None:
        return fonts.word("ms", i, ms[i])
    return str(i)


# --- 시트 두 가지 -------------------------------------------------------------
def build(frames, ms=None, sp=None, ref=None, zoom=None, cols=8, loop=False, grid=False,
          title=None, info=(), fonts=None):
    """보통 검토 시트 — 1배 · 확대 · 실루엣 · 명도 · 겹쳐 보기.

    frames: [그림], ms: 프레임별 ms 또는 None, sp: 사양(spec.Spec) 또는 None, ref: 쓸 부분만 남긴 기준 그림 또는 None,
    info: 제목 아래 줄에 덧붙일 글 조각. 돌려주는 값: (시트, 자리 목록, 확대 배율)
    """
    fonts = fonts or Fonts()
    frames = [f.convert("RGBA") for f in frames]
    n = len(frames)
    if not n:
        raise ValueError("프레임이 없습니다")
    cols = max(1, int(cols))
    fw, fh = max(f.width for f in frames), max(f.height for f in frames)
    lines, note = anchors_for(sp, frames, fonts)
    gut = bool(lines and lines["anchors"])
    top, bh = subject_box(frames)
    caps = [caption(i, ms, fonts) for i in range(n)]
    capw = max(fonts.width(c, fonts.cap) for c in caps)
    k = min(n, cols)

    def row_width(z):                    # 확대 첫 줄 — 기준선 이름표 칸 + 프레임 k칸 + 기준 그림
        w = k * (max(fw * z, capw) + 2 * PAD + GAP) - GAP
        w += gutter_width(lines, fonts) + 2 * PAD + GAP if gut else 0
        if ref is not None:
            w += max(ref_width(ref, bh, z), fonts.width(fonts.word("ref"), fonts.cap)) + 2 * PAD + GAP
        return w

    z = max(1, int(zoom)) if zoom else auto_zoom(row_width)
    s = max(2, z // 2)                   # 실루엣 · 명도 배율 — 윤곽과 밝기만 보면 되므로 확대의 절반
    semi = any(any(f.getchannel("A").histogram()[1:255]) for f in frames)
    sub = [fonts.word("frames", n), fonts.word("size", fw, fh), fonts.word("zoomx", z)] + list(info)
    sub += ([fonts.word("loop")] if loop else []) + ([note] if note else [])
    rows = [("text", fonts.fit(title or fonts.word("title"), fonts.title, MAX_W), fonts.title, TEXT),
            ("text", fonts.fit(fonts.word("sep").join(sub), fonts.cap, MAX_W), fonts.cap, SUBTEXT), ("space", 10)]

    def section(text):
        rows.extend([("text", fonts.fit(text, fonts.head, MAX_W), fonts.head, TEXT), ("space", 4)])

    # 1배 — 기준 그림은 그림 상자 높이로 줄여 같은 줄 높이(top)에
    section(fonts.word("one") + (fonts.word("one_ref") if ref is not None else ""))
    tail = [pair_cell(scale_ref(ref, bh), fonts.word("ref"), "ref_one", None, top, fh)] if ref is not None else []
    rows += wrap([pair_cell(f, caps[i], "one", i) for i, f in enumerate(frames)], cols, tail)
    # 확대
    section(fonts.word("zoom", z) + (fonts.word("zoom_lines") if lines else "")
            + (fonts.word("zoom_grid") if grid else "") + (fonts.word("zoom_ref") if ref is not None else ""))
    tail = [ref_zoom_cell(scale_ref(ref, bh * z), fh, top, z, lines, fonts)] if ref is not None else []
    cells = [Cell(zoom_cell(f, z, lines, grid), caps[i], [("zoom", i, None, (0, 0, f.width * z, f.height * z))])
             for i, f in enumerate(frames)]
    rows += wrap(cells, cols, tail, gutter_cell(lines, z, fh * z, fonts) if gut else None)
    # 실루엣 · 명도
    section(fonts.word("sil", s) + (fonts.word("sil_semi") if semi else ""))
    rows += wrap([Cell(silhouette_cell(f, s), str(i), [("sil", i, None, (0, 0, f.width * s, f.height * s))])
                  for i, f in enumerate(frames)], cols)
    section(fonts.word("value", s))
    rows += wrap([Cell(value_cell(f, s), str(i), [("value", i, None, (0, 0, f.width * s, f.height * s))])
                  for i, f in enumerate(frames)], cols)
    # 겹쳐 보기 — 앞 프레임 위에 다음 프레임
    if n >= 2:
        section(fonts.word("onion", z) + (fonts.word("onion_loop") if loop else ""))
        cells = []
        for a, b in [(i - 1, i) for i in range(1, n)] + ([(n - 1, 0)] if loop else []):
            im = onion_cell(frames[a], frames[b], z)
            cells.append(Cell(im, fonts.word("onion_cap", a, b, frame_check.diff_count(frames[a], frames[b])),
                              [("onion", b, None, (0, 0, im.width, im.height))]))
        rows += wrap(cells, cols)
    sheet, places = assemble(rows, fonts)
    return sheet, places, z


def build_compare(drafts, ms=None, sp=None, ref=None, zoom=None, cols=8, grid=False,
                  title=None, info=(), fonts=None):
    """견주기 시트 — 시안마다 한 줄(이름 · 1배 밝은 바탕 · 1배 어두운 바탕 · 확대 칸들), 열은 같은 프레임 번호.

    drafts: [(이름, [그림])]. 돌려주는 값: (시트, 자리 목록, 확대 배율, 고른 프레임 번호)
    """
    fonts = fonts or Fonts()
    drafts = [(name, [f.convert("RGBA") for f in fr]) for name, fr in drafts]
    if not drafts or not all(fr for _, fr in drafts):
        raise ValueError("프레임이 없는 시안이 있습니다")
    idx = sample_indices(max(len(fr) for _, fr in drafts), max(1, int(cols)))
    allf = [f for _, fr in drafts for f in fr]
    fw, fh = max(f.width for f in allf), max(f.height for f in allf)
    lines, note = anchors_for(sp, allf, fonts)
    gut = bool(lines and lines["anchors"])
    top, bh = subject_box(allf)
    caps = {i: caption(i, ms, fonts) for i in idx}
    capw = max(fonts.width(c, fonts.cap) for c in caps.values())
    names = [name_lines(name, fonts) for name, _ in drafts]
    namew = max(fonts.width(t, fonts.head) for t in "\n".join(names + [fonts.word("ref")]).split("\n"))
    stripw = max(len(idx) * (fw + 2) - 2, fonts.width(fonts.word("dark"), fonts.cap))

    def row_width(z):                    # 시안 한 줄 — 이름 · 1배 띠 둘 · 기준선 이름표 칸 · 확대 칸들
        w = namew + 2 * (stripw + 2 * PAD + GAP) + 2 * PAD + GAP
        w += gutter_width(lines, fonts) + 2 * PAD + GAP if gut else 0
        cw = max(fw * z, capw)
        first = max(cw, ref_width(ref, bh, z)) if ref is not None else cw   # 기준 그림 줄이 첫 확대 열을 넓힐 수 있음
        return w + first + (len(idx) - 1) * cw + len(idx) * (2 * PAD + GAP) - GAP

    z = max(1, int(zoom)) if zoom else auto_zoom(row_width)
    gutter = gutter_cell(lines, z, fh * z, fonts) if gut else None
    table = []
    if ref is not None:                  # 맨 위 기준 그림 줄 — 시안들의 그림 높이에 맞춤
        rs = scale_ref(ref, bh)
        row = [Cell(text=fonts.word("ref")),
               Cell(on_bg(rs, (rs.width, fh), (0, top), LIGHT), fonts.word("light"),
                    [("ref_one_light", None, None, (0, 0, rs.width, fh))]),
               Cell(on_bg(rs, (rs.width, fh), (0, top), DARK), fonts.word("dark"),
                    [("ref_one_dark", None, None, (0, 0, rs.width, fh))])]
        row += [gutter] if gut else []
        row.append(ref_zoom_cell(scale_ref(ref, bh * z), fh, top, z, lines, fonts))
        table.append(row)
    for d, ((_, fr), name) in enumerate(zip(drafts, names)):
        row = [Cell(text=name),
               strip_cell(fr, idx, LIGHT, "one_light", d, fonts.word("light")),
               strip_cell(fr, idx, DARK, "one_dark", d, fonts.word("dark"))]
        row += [gutter] if gut else []
        for i in idx:
            if i < len(fr):
                row.append(Cell(zoom_cell(fr[i], z, lines, grid), caps[i],
                                [("zoom", i, d, (0, 0, fr[i].width * z, fr[i].height * z))]))
            else:                        # 이 시안에는 없는 프레임 번호
                row.append(Cell(text=fonts.word("missing", i), marks=[("missing", i, d, (0, 0, 0, 0))]))
        table.append(row)
    colw = [max(cell_size(r[j], fonts)[0] for r in table if j < len(r)) for j in range(max(len(r) for r in table))]
    sub = [fonts.word("drafts", len(drafts)), fonts.word("picked", ", ".join(str(i) for i in idx)),
           fonts.word("size", fw, fh), fonts.word("zoomx", z)] + list(info) + ([note] if note else [])
    head = (fonts.word("compare") + (fonts.word("zoom_lines") if lines else "")
            + (fonts.word("zoom_grid") if grid else ""))
    rows = [("text", fonts.fit(title or fonts.word("title"), fonts.title, MAX_W), fonts.title, TEXT),
            ("text", fonts.fit(fonts.word("sep").join(sub), fonts.cap, MAX_W), fonts.cap, SUBTEXT), ("space", 10),
            ("text", fonts.fit(head, fonts.head, MAX_W), fonts.head, TEXT), ("space", 4)]
    for row in table:
        rows += [("cells", row, colw), ("space", GAP)]
    sheet, places = assemble(rows, fonts)
    return sheet, places, z, idx


# --- 입력 ---------------------------------------------------------------------
def json_durations(info):
    """시트 JSON의 프레임 ms — frame_check.cut_json과 같은 태그 순서로 [ms 목록 또는 None]."""
    if "cell" in info and "tags" in info and isinstance(info["tags"], dict):     # anim_build.py
        out = []
        for _, t in sorted(info["tags"].items(), key=lambda kv: kv[1]["row"]):
            ms = t.get("ms")
            if isinstance(ms, (int, float)):
                ms = [ms] * int(t["frames"])
            out.append([int(v) for v in ms] if ms else None)
        return out
    if "frames" in info:                                                          # Aseprite
        fr = info["frames"]
        ms = [f.get("duration") for f in (fr.values() if isinstance(fr, dict) else fr)]
        ms = None if None in ms else [int(v) for v in ms]
        tags = info.get("meta", {}).get("frameTags") or []
        if not tags:
            return [ms]
        return [ms[int(t["from"]):int(t["to"]) + 1] if ms else None for t in tags]
    return []


def read_frames(path, cell=None, count=None, info=None, tag=None):
    """PNG 한 장 → (프레임 목록, ms 목록 또는 None, 반복 여부 또는 None, 고른 태그, 있는 태그 목록).
    시트 JSON이 있으면 그것으로, cell이 있으면 칸으로 자르고, 둘 다 없으면 한 장이 한 프레임입니다."""
    im = Image.open(path).convert("RGBA")
    if info is not None:
        seqs = frame_check.cut_json(im, info)
        names = [t for t, _, _ in seqs]
        if tag is not None and tag not in names:
            raise ValueError("태그 %s가 시트 JSON에 없습니다 — 있는 태그: %s" % (tag, ", ".join(names)))
        k = names.index(tag) if tag is not None else 0
        durs = json_durations(info)
        t, fr, loop = seqs[k]
        return [f for _, f in fr], (durs[k] if k < len(durs) else None), loop, t, names
    if cell:
        fr, _ = frame_check.cut_grid(im, frame_check.parse_size(cell), count)
        return [f for _, f in fr], None, None, None, []
    return [im], None, None, None, []


def short_names(paths):
    """줄 이름표 · 제목에 쓸 파일 이름 — 이름이 겹치면(판마다 같은 이름) 겹치지 않을 때까지 위 폴더를 붙입니다."""
    parts = [os.path.normpath(os.path.abspath(p)).split(os.sep) for p in paths]
    names = [x[-1] for x in parts]
    for k in range(2, max(len(x) for x in parts) + 1):
        if len(set(names)) == len(names):
            break
        names = ["/".join(x[-k:]) for x in parts]
    return names


def parse_ms(text, n):
    """「100」 또는 「100,120,…」 → 프레임 n개의 ms 목록."""
    vals = [int(v) for v in str(text).split(",") if v.strip()]
    if len(vals) == 1:
        return vals * n
    if len(vals) != n:
        raise ValueError("--ms 값 %d개가 프레임 %d개와 다릅니다" % (len(vals), n))
    return vals


def load_ref(path, crop=None):
    """기준 그림에서 쓸 부분 — crop(x0,y0,x1,y1, 끝 좌표는 넣지 않음)이 없으면 투명한 테두리를 잘라 냅니다."""
    im = Image.open(path).convert("RGBA")
    if crop:
        vals = [int(v) for v in str(crop).split(",") if v.strip()]
        if len(vals) != 4:
            raise ValueError("--ref-crop은 x0,y0,x1,y1 네 값입니다: %s" % crop)
        x0, y0, x1, y1 = vals
        if not (0 <= x0 < x1 <= im.width and 0 <= y0 < y1 <= im.height):
            raise ValueError("--ref-crop %s이(가) 기준 그림 %d×%d 밖이거나 뒤집혀 있습니다" % (crop, im.width, im.height))
        return im.crop((x0, y0, x1, y1))
    box = im.getchannel("A").getbbox()
    return im.crop(box) if box else im


# --- 자기 시험 -------------------------------------------------------------
def self_test():
    """합성 프레임으로 보통 시트 · 견주기 시트를 임시 폴더에 쓰고 다시 읽어, 구획이 제자리에 그려졌는지 봅니다.

    돌려주는 값: 실패 목록(비면 통과)
    """
    W, H = 16, 24
    OUT, SKIN, CLOTH = (34, 26, 38, 255), (246, 210, 188, 255), (90, 120, 200, 255)

    def figure(dx):
        """머리 · 몸 · 두 다리를 dx만큼 오른쪽으로. 불투명 상자는 y 2~22 — 높이 21."""
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))

        def rect(x0, y0, x1, y1, fill):
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    im.putpixel((x + dx, y), OUT if x in (x0, x1) or y in (y0, y1) else fill)
        rect(5, 2, 10, 7, SKIN)
        rect(4, 8, 11, 15, CLOTH)
        rect(4, 16, 7, 22, SKIN)
        rect(8, 16, 11, 22, SKIN)
        return im

    frames = [figure(dx) for dx in range(4)]                  # 한 프레임에 1px씩 오른쪽으로
    ref = Image.new("RGBA", (50, 90), (0, 0, 0, 0))           # 투명 테두리 안의 30×60 불투명 기준 그림
    for y in range(15, 75):
        for x in range(10, 40):
            ref.putpixel((x, y), (40, 160, 90, 255) if (x + y) % 5 else (20, 90, 50, 255))
    spec_data = {"schema_version": 1, "canvas": {"width": W, "height": H}, "center_x": 8,
                 "anchors": {"head_top": 2, "eye": 5, "chin": 7, "sole": 22},
                 "palette": {"outline": "#221A26", "ramps": {"SKIN": ["#F6D2BC"]}}}
    sp = specmod.Spec(spec_data)
    fonts = Fonts()
    fails = []

    def drawn_rows(img, box, skip):
        """box 안에서 skip 색이 아닌 칸이 있는 줄 수 — 그려진 높이."""
        crop = img.crop(box)
        px = crop.load()
        return sum(1 for y in range(crop.height) if any(px[x, y] not in skip for x in range(crop.width)))

    def counts(places):
        out = {}
        for p in places:
            out[p["kind"]] = out.get(p["kind"], 0) + 1
        return out

    def same_1x(img, places, frames_of, label):
        """1배 칸이 프레임을 바탕 위에 그대로 얹은 것과 칸 단위로 같은지."""
        for p in places:
            if p["kind"] in ("one_light", "one_dark"):
                f = frames_of(p)
                want = on_bg(f, f.size, (0, 0), LIGHT if p["kind"] == "one_light" else DARK).convert("RGB")
                if img.crop(p["box"]).tobytes() != want.tobytes():
                    fails.append("%s — 1배 칸(%s, 프레임 %d)이 프레임 그대로가 아닙니다" % (label, p["kind"], p["i"]))

    def group(name, before):
        print("  %s %s" % ("통과" if len(fails) == before else "어긋남", name))

    with tempfile.TemporaryDirectory() as tmp:
        rp = os.path.join(tmp, "ref.png")
        ref.save(rp)
        rcrop = load_ref(rp)
        if rcrop.size != (30, 60):
            fails.append("기준 그림 자동 자르기 — %s(기대 30×60)" % (rcrop.size,))

        # 1) 보통 시트 — 사양 · 기준 그림 · 반복 · 격자를 모두 켭니다
        before = len(fails)
        sheet, places, z = build(frames, [100, 120, 100, 120], sp, rcrop, loop=True, grid=True,
                                 title="selftest", fonts=fonts)
        out = os.path.join(tmp, "sheet.png")
        sheet.save(out)
        if not os.path.getsize(out):
            fails.append("보통 시트 파일이 비었습니다")
        img = Image.open(out).convert("RGB")
        n = len(frames)
        want = {"one_light": n, "one_dark": n, "zoom": n, "sil": n, "value": n, "onion": n,  # 반복이라 겹쳐 보기 n칸
                "ref_one_light": 1, "ref_one_dark": 1, "ref_zoom": 1}
        got = counts(places)
        for kind, cnt in sorted(want.items()):
            if got.get(kind, 0) != cnt:
                fails.append("보통 시트 — %s 칸 %d개(기대 %d)" % (kind, got.get(kind, 0), cnt))
        same_1x(img, places, lambda p: frames[p["i"]], "보통 시트")
        for kind, scale, skip in (("ref_one_light", 1, {LIGHT[:3]}), ("ref_zoom", z, {MID[:3], YELLOW[:3]})):
            for p in places:
                if p["kind"] == kind and abs(drawn_rows(img, p["box"], skip) - 21 * scale) > 1:
                    fails.append("기준 그림 높이(%s) %dpx — 기대 %d±1(그림 상자 21px × %d)"
                                 % (kind, drawn_rows(img, p["box"], skip), 21 * scale, scale))
        s = max(2, z // 2)
        lum = Image.new("RGB", (1, 1), OUT[:3]).convert("L").getpixel((0, 0))
        for p in places:                                  # 프레임 0의 (5, 2)는 머리 외곽선 칸
            if p["i"] == 0 and p["kind"] == "zoom":       # 그림 칸 가운데 · 빈 자리의 기준선(eye 5) · 중심선(x 8)
                x0, y0 = p["box"][:2]
                seen = [img.getpixel((x0 + 5 * z + z // 2, y0 + 2 * z + z // 2)),
                        img.getpixel((x0 + 1, y0 + 5 * z + z // 2)), img.getpixel((x0 + 8 * z, y0 + 1))]
                if seen != [OUT[:3], YELLOW[:3], CYAN[:3]]:
                    fails.append("확대 칸 — 그림 · 기준선 · 중심선 자리 %s(기대 %s)" % (seen, [OUT[:3], YELLOW[:3], CYAN[:3]]))
            if p["i"] == 0 and p["kind"] in ("sil", "value"):
                px = img.getpixel((p["box"][0] + 5 * s, p["box"][1] + 2 * s))
                exp = INK[:3] if p["kind"] == "sil" else (lum, lum, lum)
                if px != exp:
                    fails.append("%s 칸 — 외곽선 자리 %s(기대 %s)" % (p["kind"], px, exp))
            if p["kind"] == "onion":                      # 1px씩 움직였으므로 앞 프레임(분홍) 가장자리가 보여야 합니다
                if TINT[:3] not in {c for _, c in img.crop(p["box"]).getcolors(1 << 20)}:
                    fails.append("겹쳐 보기 칸(→ %d)에 앞 프레임이 보이지 않습니다" % p["i"])
        _, one, _ = build(frames[:1], fonts=fonts)
        if any(p["kind"] == "onion" for p in one) or not any(p["kind"] == "value" for p in one):
            fails.append("프레임 하나 — 겹쳐 보기 칸이 없고 명도 칸은 있어야 합니다")
        group("보통 시트 — 구획 칸 수 · 1배 칸 = 프레임 · 기준 그림 높이 %d·%dpx · 실루엣 · 명도 색 · 겹쳐 보기"
              % (21, 21 * z), before)

        # 2) 견주기 — 시안 a는 4프레임, b는 2프레임(없는 번호는 「없음」 칸)
        before = len(fails)
        sheet, places, zc, idx = build_compare([("a.png", frames), ("b.png", frames[:2])], sp=sp, ref=rcrop,
                                               fonts=fonts)
        out = os.path.join(tmp, "compare.png")
        sheet.save(out)
        if not os.path.getsize(out):
            fails.append("견주기 시트 파일이 비었습니다")
        img = Image.open(out).convert("RGB")

        def cnt(kind, d):
            return sum(1 for p in places if p["kind"] == kind and p["d"] == d)
        if idx != [0, 1, 2, 3] or (cnt("zoom", 0), cnt("zoom", 1), cnt("missing", 1)) != (4, 2, 2):
            fails.append("견주기 — 열 %s · 확대 칸 a %d · b %d · 없음 %d(기대 0~3 · 4 · 2 · 2)"
                         % (idx, cnt("zoom", 0), cnt("zoom", 1), cnt("missing", 1)))
        same_1x(img, places, lambda p: frames[p["i"]], "견주기")
        for p in places:
            if p["kind"] == "ref_one_light" and abs(drawn_rows(img, p["box"], {LIGHT[:3]}) - 21) > 1:
                fails.append("견주기 — 기준 그림 높이 %dpx(기대 21±1)" % drawn_rows(img, p["box"], {LIGHT[:3]}))
        if (sample_indices(10, 4), sample_indices(4, 2), sample_indices(3, 8)) != ([0, 3, 6, 9], [0, 3], [0, 1, 2]):
            fails.append("프레임 고르기 — 처음과 끝을 넣어 고르게 골라야 합니다")
        if build_compare([("a.png", frames)], cols=2, fonts=fonts)[3] != [0, 3]:
            fails.append("견주기 --cols 2 — 열이 [0, 3]이어야 합니다")
        named = (short_names([os.path.join(tmp, "r1", "walk.png"), os.path.join(tmp, "r2", "walk.png")]),
                 short_names([os.path.join(tmp, "a.png"), os.path.join(tmp, "b.png")]))
        if named != (["r1/walk.png", "r2/walk.png"], ["a.png", "b.png"]):
            fails.append("겹치는 파일 이름 — 위 폴더를 붙여 갈라야 합니다: %s" % (named,))
        group("견주기 시트 — 같은 열 · 없음 칸 · 1배 칸 = 프레임 · 기준 그림 높이 · 고르게 고르기 · 이름 가르기", before)

        # 3) 한글 글꼴이 없을 때 — 영문 이름표로도 시트가 나와야 합니다
        before = len(fails)
        en, places, _ = build(frames, sp=sp, ref=rcrop, fonts=Fonts(korean=False))
        if en.width < 100 or counts(places).get("value") != n:
            fails.append("영문 이름표 시트가 어긋났습니다 — %s" % (en.size,))
        group("한글 글꼴 없이 — 영문 이름표", before)

        # 4) 명령줄 — 시트 자르기 · 시트 JSON의 ms · 사양 · 기준 그림 · 견주기
        before = len(fails)
        strip = Image.new("RGBA", (W * n, H), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            strip.alpha_composite(f, (i * W, 0))
        sp_path, sheet_path, js_path = (os.path.join(tmp, nm) for nm in ("spec.json", "walk.png", "walk.json"))
        strip.save(sheet_path)
        with io.open(sp_path, "w", encoding="utf-8") as fh_:
            json.dump(spec_data, fh_)
        sheet_info = {"cell": [W, H], "tags": {"walk": {"row": 0, "frames": n, "ms": [90, 110, 90, 110], "loop": True}}}
        with io.open(js_path, "w", encoding="utf-8") as fh_:
            json.dump(sheet_info, fh_)
        aseprite = {"frames": [{"frame": {"x": i * W, "y": 0, "w": W, "h": H}, "duration": 80 + i} for i in range(n)],
                    "meta": {"frameTags": [{"name": "a", "from": 0, "to": 1}, {"name": "b", "from": 2, "to": 3}]}}
        if json_durations(sheet_info) != [[90, 110, 90, 110]] or json_durations(aseprite) != [[80, 81], [82, 83]]:
            fails.append("시트 JSON의 ms를 읽지 못했습니다 — %s · %s" % (json_durations(sheet_info), json_durations(aseprite)))
        runs = (("칸 자르기", [sheet_path, "--cell", "%dx%d" % (W, H), "--spec", sp_path, "--ref", rp, "--loop",
                             "--grid", "--ms", "100", "--out", os.path.join(tmp, "c1.png")]),
                ("시트 JSON", [sheet_path, "--json", js_path, "--out", os.path.join(tmp, "c2.png")]),
                ("견주기", ["--compare", sheet_path, rp, "--cell", "%dx%d" % (W, H), "--out",
                         os.path.join(tmp, "c3.png")]))
        for name, argv in runs[:2]:
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    code = main(argv)
            except SystemExit as e:                     # ap.error
                code = e.code
            if code != 0 or "검토 시트 —" not in buf.getvalue() or not os.path.getsize(argv[-1]):
                fails.append("명령줄 %s — 종료 코드 %s, 출력 %r" % (name, code, buf.getvalue().strip()[-120:]))
        # 견주기: 기준 그림 PNG(50×90)는 16×24 칸으로 나뉘지 않으므로 오류로 멈춰야 합니다
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = main(runs[2][1])
        except SystemExit as e:
            code = e.code
        if code != 2:
            fails.append("명령줄 견주기 — 칸으로 나뉘지 않는 입력인데 종료 코드 %s(기대 2)" % code)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["--compare", sheet_path, sheet_path, "--cell", "%dx%d" % (W, H), "--cols", "2",
                         "--out", os.path.join(tmp, "c4.png")])
        if code != 0 or "프레임 0, 3" not in buf.getvalue():
            fails.append("명령줄 견주기 — 종료 코드 %s, 출력 %r" % (code, buf.getvalue().strip()[-120:]))
        group("명령줄 — 칸 자르기 · 시트 JSON · 견주기 · 잘못된 입력", before)
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="구획 · 견주기 배치 · 맞춤 방법은 이 파일 맨 위 설명에 있습니다.")
    ap.add_argument("images", nargs="*", help="PNG — 한 장이 한 프레임. --cell · --json이 있으면 한 장이 시트")
    ap.add_argument("--out", help="검토 시트 PNG를 쓸 자리 (필수)")
    ap.add_argument("--cell", help="칸 크기 — 64 또는 32x48. 입력을 시트로 보고 자릅니다(완전히 빈 칸은 건너뜀)")
    ap.add_argument("--frames", type=int, help="--cell과 함께: 앞에서부터 이만큼만 프레임으로 봅니다(빈 칸도 셉니다)")
    ap.add_argument("--json", help="시트 정보 JSON (anim_build.py 또는 Aseprite 내보내기) — 프레임 ms도 여기서 읽습니다")
    ap.add_argument("--tag", help="--json에서 이 태그만 (없으면 첫 태그)")
    ap.add_argument("--spec", help="사양 파일 — 확대 칸에 기준선 · 중심선을 긋습니다")
    ap.add_argument("--zoom", type=int,
                    help="확대 배율 (기본: 확대 한 줄이 약 %dpx 안에 들도록 %d~%d)" % (MAX_W, ZOOM_MIN, ZOOM_MAX))
    ap.add_argument("--cols", type=int, default=8,
                    help="한 줄의 프레임 수 — 넘으면 다음 줄로 (기본 8). --compare에서는 고를 열 수")
    ap.add_argument("--ms", help="프레임 ms — 100 또는 100,120,… (없으면 --json에서 읽습니다)")
    ap.add_argument("--ref", help="기준 그림(벤치마크) — 그림 높이에 맞춰 1배 · 확대 줄 끝에 둡니다")
    ap.add_argument("--ref-crop", metavar="x0,y0,x1,y1",
                    help="기준 그림에서 쓸 부분(끝 좌표는 넣지 않음). 없으면 투명한 테두리를 잘라 냅니다")
    ap.add_argument("--compare", action="store_true", help="입력 하나가 시안 하나 — 시안마다 한 줄로 견줍니다")
    lp = ap.add_mutually_exclusive_group()
    lp.add_argument("--loop", dest="loop", action="store_true", default=None,
                    help="반복 동작 — 겹쳐 보기에 마지막 → 0도 넣습니다 (--json의 loop를 따르는 것이 기본)")
    lp.add_argument("--no-loop", dest="loop", action="store_false", help="반복하지 않는 동작")
    ap.add_argument("--title", help="시트 맨 위 제목 (기본: 「검토 시트 — 파일 이름」)")
    ap.add_argument("--grid", action="store_true", help="확대 칸에 1px 점 격자")
    ap.add_argument("--selftest", "--self-test", action="store_true",
                    help="합성 프레임으로 시트를 만들어 구획이 제자리에 그려지는지 시험합니다")
    a = ap.parse_args(argv)

    if a.selftest:
        fails = self_test()
        print("[review] 자기 시험 — %s" % ("통과" if not fails else "실패 %d건" % len(fails)))
        for f in fails:
            print("  실패 · " + f)
        return 1 if fails else 0
    if not a.images or not a.out:
        ap.error("PNG와 --out이 필요합니다")
    if a.cell and a.json:
        ap.error("--cell과 --json 가운데 하나만 씁니다")
    if a.cols < 1:
        ap.error("--cols는 1 이상입니다")
    try:
        info = None
        if a.json:
            with io.open(a.json, encoding="utf-8") as f:
                info = json.load(f)
        sp = specmod.load(a.spec) if a.spec else None
        ref = load_ref(a.ref, a.ref_crop) if a.ref else None
        fonts = Fonts()
        extra = [fonts.word("spec", os.path.basename(a.spec))] if sp is not None else []
        if ref is not None:
            extra.append(fonts.word("ref_is", os.path.basename(a.ref) + (" [%s]" % a.ref_crop if a.ref_crop else "")))
        seqs = [(p,) + read_frames(p, a.cell, a.frames, info, a.tag) for p in a.images]
        for p, fr, _, _, tag, tags in seqs:
            if not fr:
                raise ValueError("%s — 프레임이 없습니다(모든 칸이 비었으면 --frames로 셉니다)" % p)
            if len(tags) > 1 and a.tag is None:
                print("[review] 참고 · %s — 태그 %d개(%s) 가운데 첫 태그 %s만 씁니다. --tag로 고릅니다"
                      % (os.path.basename(p), len(tags), ", ".join(tags), tag))
        names = short_names(a.images)
        title = a.title or fonts.word("title") + fonts.word("dash") + ", ".join(names)
        if a.compare:
            drafts = [(nm, fr) for nm, (_, fr, _, _, _, _) in zip(names, seqs)]
            n = max(len(fr) for _, fr in drafts)
            ms = parse_ms(a.ms, n) if a.ms else next((m for _, _, m, _, _, _ in seqs if m), None)
            note = anchors_for(sp, [f for _, fr in drafts for f in fr], fonts)[1]
            sheet, _, z, idx = build_compare(drafts, ms, sp, ref, a.zoom, a.cols, a.grid, title, extra, fonts)
            what = "시안 %d개 · 프레임 %s" % (len(drafts), ", ".join(str(i) for i in idx))
        else:
            frames = [f for _, fr, _, _, _, _ in seqs for f in fr]
            if a.ms:
                ms = parse_ms(a.ms, len(frames))
            else:                            # 시트 JSON의 ms — 모르는 프레임은 None
                ms = [v for _, fr, m, _, _, _ in seqs for v in (m or [None] * len(fr))]
                ms = ms if any(v is not None for v in ms) else None
            loop = a.loop if a.loop is not None else any(lp_ for _, _, _, lp_, _, _ in seqs if lp_)
            note = anchors_for(sp, frames, fonts)[1]
            sheet, _, z = build(frames, ms, sp, ref, a.zoom, a.cols, loop, a.grid, title, extra, fonts)
            what = "프레임 %d개%s" % (len(frames), " · 반복" if loop else "")
    except (ValueError, OSError) as e:
        ap.error(str(e))
    if note:
        print("[review] 참고 · " + note)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    sheet.save(a.out)
    print("검토 시트 — %s (%d×%dpx · %s · 확대 ×%d)" % (a.out, sheet.width, sheet.height, what, z))
    return 0


if __name__ == "__main__":
    sys.exit(main())
