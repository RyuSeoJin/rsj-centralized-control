# -*- coding: utf-8 -*-
"""스프라이트 시트의 모든 프레임이 색 · 반투명 · 접지 · 중심 · 부피에서 흔들리지 않는지 기계로 검사합니다

lint.py는 그림 한 장(시트의 첫 칸)을 봅니다. 이 도구는 시트의 프레임을 모두 잘라 **기준 프레임**
(기본 0번)과 견줍니다. 동작은 프레임마다 따로 그리거나 고치므로, 한 프레임만 색이 바뀌거나 발이
들리거나 몸이 부풀어도 눈으로는 재생해 봐야 겨우 보입니다. 재생을 볼 수 없는 검토자(멈춘 그림만 읽는
에이전트)가 놓치는 반복 이음매 · 끝맺음 · 칸 가장자리도 여기서 숫자로 잡습니다.

프레임마다 재는 것 (표 한 줄)
----------------------------
  색      그 프레임이 쓴 색 수(칠한 칸의 RGB 종류)
  밖      시트 팔레트 밖 색 수 — 팔레트는 --spec의 팔레트, 없으면 기준 프레임의 색 집합
          (--fx는 --spec이 있을 때만 봅니다. 보지 않으면 「-」)
  반투명  알파가 0도 255도 아닌 칸 수
  불투명  알파 255인 칸 수(부피)와 기준 대비 변화율
  상자    불투명 칸의 외접 상자 (x0, y0, x1, y1) — 칸 안 좌표
  바닥y   맨 아래 불투명 줄의 y — 접지
  중심x   불투명 칸의 가로 무게중심 x

판정 (허용치는 인자로 바꿉니다)
-----------------------------
  실패 — 종료 코드 1
  ① 팔레트 밖 색 > 0 — 반투명 칸의 RGB도 봅니다
  ② 반투명 칸 > 0 — --alpha-steps가 있으면 그 목록 밖 알파를 쓴 칸 > 0
  ③ 접지 프레임의 바닥 y가 기준 프레임과 다름 (rules/pixel-anim.md — 발바닥은 기준선에 붙어 있어야 합니다)
  ④ 빈 프레임 (배치 파일이 프레임이라고 적은 칸이 완전히 투명함)
  경고 — 종료 코드를 바꾸지 않습니다
  ⑤ 가로 중심이 기준에서 --center-tol(기본 1px)을 넘게 벗어남
  ⑥ 부피 변화가 --volume-tol(기본 0.15 = 15%)을 넘음
  ⑦ 칸 가장자리 — 칸의 맨 바깥 줄 · 열에 그린 칸(알파 > 0)이 있음. 칸에 잘렸을 수 있으니 캔버스를
     키우거나 원점을 옮깁니다
  ⑧ 반복 이음매 튐 (--loop, 프레임 3개 이상) — 이웃한 두 프레임 사이에 RGBA가 다른 칸 수를 모두 세어
     그 90번째 백분위를 「보통」으로 둡니다. 마지막 → 0의 바뀐 칸이 보통 × 2와 12칸을 모두 넘으면 경고
  ⑨ 툭 사라짐 (--fx이고 반복이 아닐 때) — 마지막 프레임의 그린 칸이 가장 큰 프레임의 --end-ratio
     (기본 0.10)배를 넘음. 작아짐 · 깜빡임 · 소멸 디더로 끝냅니다(rules/pixel-fx.md §3)
  반복(loop)이면 마지막 → 첫 프레임 사이도 ③ · ⑤ · ⑥과 같은 기준으로 봅니다(이어 붙는 자리).
  기준이 0번이면 마지막 프레임 줄의 비교가 곧 이음매 비교라 따로 적지 않습니다.

  경고인 까닭: 팔을 뻗는 프레임은 중심이 옮겨 가고, 웅크리는 프레임은 부피가 줄어듭니다. 의도한
  움직임인지는 기계가 모릅니다. 숫자가 튄 프레임을 사람이 보는 신호로 씁니다.

이펙트 시트 (--fx)
-----------------
  이펙트는 모양이 바뀌는 것이 정상이라 ③ · ⑤ · ⑥(접지 · 중심 · 부피)을 보지 않습니다. 늦은 시작 ·
  깜빡임 · 끝은 빈 칸을 남기므로 ④도 보지 않고, 빈 프레임은 표에 「빈 프레임」으로 남깁니다.
  팔레트(①)는 --spec이 있을 때만 봅니다 — 한 프레임의 색 집합은 이펙트 팔레트가 아닙니다.

반투명 층 (--alpha-steps, rules/pixel-fx.md §3-2)
------------------------------------------------
  연기 · 안개 · 김만 따로 떼어 낸 층 파일은 반투명을 허용합니다. 알파 단계는 2~3개로 고정해
  --alpha-steps 64,128,192처럼 적고, 목록 밖 알파는 실패입니다. 이펙트 층이므로 --fx와 함께 씁니다.
  본체 시트는 그대로 불투명입니다 — 이 인자 없이 검사합니다.

시트 배치
--------
  --cell 32x48           칸 크기로 왼쪽 위부터 행 순서로 자릅니다. 완전히 빈 칸은 건너뜁니다
                         (--fx는 빈 칸도 프레임으로 셉니다 — 시트 끝에 남는 칸은 --frames로 뺍니다)
  --frames 6             --cell과 함께 — 앞에서부터 이만큼만 프레임으로 봅니다(빈 칸도 셉니다)
  --json 시트.json       anim_build.py가 쓴 시트 정보(cell · tags.{태그}.row · frames · loop)
                         또는 Aseprite가 내보낸 시트 JSON(frames[].frame · meta.frameTags).
                         태그마다 따로 검사합니다. --tag로 하나만 고릅니다

사용법
------
    python frame_check.py 시트.png --cell 32x48 --spec spec/design/pixel-spec.json --loop
    python frame_check.py 시트.png --json 시트.json --tag walk --grounded 0,1,4,5
    python frame_check.py fx_불꽃.png --cell 32 --fx --spec spec/design/pixel-spec-fx.json
    python frame_check.py fx_연기층.png --cell 32 --fx --loop --alpha-steps 64,128 --spec spec/design/pixel-spec-fx.json
    python frame_check.py --selftest     결함을 하나씩 넣은 시트를 만들어 각 판정이 잡는지 봅니다
"""
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile

from PIL import Image

import spec as specmod  # 출력 인코딩 맞추기 · hex_rgb


# --- 배치 ---------------------------------------------------------------
def parse_size(text):
    parts = str(text).lower().replace("×", "x").split("x")
    return int(parts[0]), int(parts[-1])


def parse_list(text, n):
    """「0,2,4」 · 「all」 · 「none」 → 프레임 번호 집합."""
    t = str(text).strip().lower()
    if t in ("all", "*"):
        return set(range(n))
    if t in ("none", ""):
        return set()
    out = set()
    for tok in t.split(","):
        tok = tok.strip()
        if "-" in tok:
            a, b = tok.split("-")
            out.update(range(int(a), int(b) + 1))
        elif tok:
            out.add(int(tok))
    bad = sorted(i for i in out if not 0 <= i < n)
    if bad:
        raise ValueError("프레임 번호 %s이(가) 범위 밖입니다(프레임 %d개)" % (bad, n))
    return out


def parse_alpha_steps(text):
    """「64,128,192」 → 반투명 층에서 허용하는 알파 값 집합. 알파 단계는 2~3개로 고정합니다(사용자 결정)."""
    vals = {int(t) for t in str(text).split(",") if t.strip()}
    bad = sorted(v for v in vals if not 0 < v < 255)
    if bad:
        raise ValueError("알파 단계 %s — 1~254만 적습니다(0은 투명, 255는 불투명입니다)" % bad)
    if not vals or len(vals) > 3:
        raise ValueError("알파 단계는 2~3개로 고정합니다 — %d개를 받았습니다" % len(vals))
    return vals


def _empty(im):
    return im.getextrema()[3][1] == 0


def cut_grid(sheet, cell, count=None):
    """칸 크기로 행 순서대로 자릅니다. count가 없으면 완전히 빈 칸을 건너뜁니다.

    돌려주는 값: [(이름, 그림)], 건너뛴 빈 칸 수
    """
    cw, ch = cell
    W, H = sheet.size
    if W % cw or H % ch:
        raise ValueError("시트 %d×%d가 칸 %d×%d로 나뉘지 않습니다" % (W, H, cw, ch))
    out, skipped = [], 0
    for r in range(H // ch):
        for c in range(W // cw):
            if count is not None and len(out) >= count:
                return out, skipped
            im = sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
            if count is None and _empty(im):
                skipped += 1
                continue
            out.append(("%d:%d" % (c, r), im))
    return out, skipped


def cut_json(sheet, info):
    """시트 JSON → [(태그, [(이름, 그림)], 반복 여부 또는 None)]."""
    if "cell" in info and "tags" in info and isinstance(info["tags"], dict):   # anim_build.py
        cw, ch = info["cell"]
        seqs = []
        for tag, t in sorted(info["tags"].items(), key=lambda kv: kv[1]["row"]):
            r = int(t["row"])
            frames = [("%d:%d" % (c, r), sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)))
                      for c in range(int(t["frames"]))]
            seqs.append((tag, frames, t.get("loop")))
        return seqs
    if "frames" in info:                                                        # Aseprite
        fr = info["frames"]
        items = list(fr.items()) if isinstance(fr, dict) else [(f.get("filename", str(i)), f)
                                                               for i, f in enumerate(fr)]
        cut = []
        for name, f in items:
            x, y, w, h = (int(f["frame"][k]) for k in ("x", "y", "w", "h"))
            im = sheet.crop((x, y, x + w, y + h))
            ss = f.get("spriteSourceSize")
            if f.get("trimmed") and ss:                     # 잘린 프레임은 원래 캔버스 자리로 되돌립니다
                full = Image.new("RGBA", (f["sourceSize"]["w"], f["sourceSize"]["h"]), (0, 0, 0, 0))
                full.paste(im, (int(ss["x"]), int(ss["y"])))
                im = full
            cut.append((str(name), im))
        tags = info.get("meta", {}).get("frameTags") or []
        if not tags:
            return [("(전체)", cut, None)]
        return [(t["name"], cut[int(t["from"]):int(t["to"]) + 1], None) for t in tags]
    raise ValueError("시트 JSON 형식을 모릅니다 — anim_build.py의 cell · tags 또는 Aseprite의 frames가 필요합니다")


def load_palette(path):
    """사양 파일의 팔레트(외곽선 + 램프)를 RGB 집합으로. 캐릭터 · 타일 사양 모두 palette 형식이 같습니다."""
    with io.open(path, encoding="utf-8") as f:
        data = json.load(f)
    pal = data.get("palette")
    if not pal:
        raise ValueError("%s: palette 항목이 없습니다" % path)
    cols = set()
    if pal.get("outline"):
        cols.add(specmod.hex_rgb(pal["outline"]))
    for ramp in pal.get("ramps", {}).values():
        cols.update(specmod.hex_rgb(h) for h in ramp)
    return cols


# --- 재기 ---------------------------------------------------------------
EDGES = ("위", "아래", "왼쪽", "오른쪽")      # 칸 가장자리 이름 — 경고에 이 순서로 적습니다
SEAM_RATIO, SEAM_FLOOR = 2, 12                  # ⑧ 반복 이음매 — 보통 차이의 2배, 적어도 12칸


def measure(im):
    """프레임 하나의 수치."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    colors, semi, n, sx = set(), 0, 0, 0
    alphas, edges = {}, set()
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            colors.add((r, g, b))
            if x in (0, w - 1) or y in (0, h - 1):      # 칸 맨 바깥 줄 · 열에 닿은 그림
                edges |= {e for e, hit in zip(EDGES, (y == 0, y == h - 1, x == 0, x == w - 1)) if hit}
            if a != 255:
                semi += 1
                alphas[a] = alphas.get(a, 0) + 1
                continue
            n += 1
            sx += x
            x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    return {"colors": colors, "semi": semi, "opaque": n,
            "drawn": n + semi,                         # 그린 칸 = 알파 > 0
            "alphas": alphas,                          # 반투명 칸의 알파 값 → 칸 수
            "edges": [e for e in EDGES if e in edges],
            "box": (x0, y0, x1, y1) if n else None,
            "bottom": y1 if n else None,
            "cx": (sx / n + 0.5) if n else None}       # 칸 가운데를 칸의 중심으로 봅니다(0번 칸 = 0.5)


def diff_count(a, b):
    """두 프레임에서 RGBA가 다른 칸 수. 완전히 투명한 칸끼리는 RGB가 달라도 같은 칸으로 봅니다.

    크기가 다르면 왼쪽 위를 맞추고, 한쪽에만 있는 자리는 투명으로 봅니다."""
    a, b = a.convert("RGBA"), b.convert("RGBA")
    pa, pb = a.load(), b.load()
    none = (0, 0, 0, 0)
    n = 0
    for y in range(max(a.height, b.height)):
        for x in range(max(a.width, b.width)):
            p = pa[x, y] if x < a.width and y < a.height else none
            q = pb[x, y] if x < b.width and y < b.height else none
            if p != q and (p[3] or q[3]):
                n += 1
    return n


def seam(images):
    """반복 이음매 — (마지막 → 0의 바뀐 칸, 보통 차이, 이웃한 프레임 사이 바뀐 칸 목록).

    보통 = 이웃 차이를 작은 순으로 늘어놓은 목록의 90번째 백분위(자리 floor(개수 × 0.9)). 가장 큰 값 대신
    백분위를 쓰는 까닭은, 프레임이 많을 때 일부러 크게 바뀌는 한두 프레임(터짐 · 착지)에 기준이 끌려가지 않게 하려는 것입니다."""
    d = [diff_count(images[i], images[i + 1]) for i in range(len(images) - 1)]
    typical = sorted(d)[min(len(d) - 1, int(len(d) * 0.9))]
    return diff_count(images[-1], images[0]), typical, d


def check(frames, palette=None, ref=0, grounded=None, loop=False, center_tol=1.0, volume_tol=0.15,
          fx=False, end_ratio=0.10, alpha_steps=None):
    """frames: [(이름, 그림)]. 돌려주는 값: (표의 줄들, 실패 목록, 경고 목록).

    fx           이펙트 시트 — 접지 · 중심 · 부피 · 빈 프레임을 보지 않고, 팔레트는 palette가 있을 때만 봅니다
    end_ratio    fx이고 반복이 아닐 때 끝 프레임에 남아도 되는 그린 칸의 비율(가장 큰 프레임 대비)
    alpha_steps  반투명 층에서 허용하는 알파 값 집합. None이면 반투명 칸은 모두 실패입니다
    """
    n = len(frames)
    if not n:
        return [], ["프레임이 없습니다"], []
    if not 0 <= ref < n:
        raise ValueError("기준 프레임 %d이(가) 범위 밖입니다(프레임 %d개)" % (ref, n))
    grounded = set(range(n)) if grounded is None else set(grounded)
    ms = [measure(im) for _, im in frames]
    base = ms[ref]
    # 이펙트는 한 프레임의 색 집합을 팔레트로 쓰지 않습니다 — 사양이 없으면 팔레트를 보지 않습니다(None)
    pal = set(palette) if palette is not None else None if fx else set(base["colors"])
    fails, warns, rows = [], [], []
    if fx and not any(m["drawn"] for m in ms):
        return [], ["모든 프레임이 비었습니다"], []
    if not fx and not base["opaque"]:
        return [], ["기준 프레임 %d(%s)이 비었습니다" % (ref, frames[ref][0])], []

    def compare(i, j, tag):
        """j를 i와 견줍니다. tag는 메시지 머리."""
        a, b = ms[i], ms[j]
        f, w = [], []
        if not b["opaque"] or not a["opaque"]:
            return f, w
        if i in grounded and j in grounded and a["bottom"] != b["bottom"]:
            f.append("%s 바닥 y %d → %d (%+dpx) — 접지 프레임은 바닥이 같아야 합니다"
                     % (tag, a["bottom"], b["bottom"], b["bottom"] - a["bottom"]))
        d = b["cx"] - a["cx"]
        if abs(d) > center_tol:
            w.append("%s 가로 중심 %.2f → %.2f (%+.2fpx > 허용 %.2f)" % (tag, a["cx"], b["cx"], d, center_tol))
        v = (b["opaque"] - a["opaque"]) / a["opaque"]
        if abs(v) > volume_tol:
            w.append("%s 부피 %d → %d (%+.1f%% > 허용 %.0f%%)"
                     % (tag, a["opaque"], b["opaque"], v * 100, volume_tol * 100))
        return f, w

    for k, ((name, _), m) in enumerate(zip(frames, ms)):
        mark = []
        head = "프레임 %d(%s)" % (k, name)
        out = sorted(m["colors"] - pal) if pal is not None else []
        if out:
            fails.append("%s 팔레트 밖 색 %d개: %s" % (head, len(out), ["#%02X%02X%02X" % c for c in out[:6]]))
            mark.append("실패")
        if m["semi"] and alpha_steps is None:
            fails.append("%s 반투명 칸 %d개 — 알파는 0 또는 255만" % (head, m["semi"]))
            mark.append("실패")
        elif m["semi"]:                                 # 반투명 층 — 정한 알파 단계만 씁니다
            bad = sorted(v for v in m["alphas"] if v not in alpha_steps)
            if bad:
                fails.append("%s 허용 밖 알파 %d칸: %s — 반투명 층의 알파는 %s만"
                             % (head, sum(m["alphas"][v] for v in bad), bad[:8],
                                ", ".join(str(v) for v in sorted(alpha_steps))))
                mark.append("실패")
        if not m["opaque"] and not fx:
            fails.append("%s 빈 프레임" % head)
            mark.append("실패")
        if k != ref and not fx:
            f, w = compare(ref, k, head)
            fails += f
            warns += w
            mark += ["실패"] * len(f) + ["경고"] * len(w)
        if m["edges"]:
            warns.append("%s 칸 가장자리(%s)에 그림이 닿습니다 — 칸에 잘렸을 수 있습니다. 캔버스를 키우거나 원점을 옮깁니다"
                         % (head, " · ".join(m["edges"])))
            mark.append("경고")
        vol = (m["opaque"] - base["opaque"]) / base["opaque"] if base["opaque"] else None
        rows.append({"i": k, "name": name, "colors": len(m["colors"]),
                     "outside": len(out) if pal is not None else None,
                     "semi": m["semi"], "opaque": m["opaque"], "drawn": m["drawn"], "volume": vol, "box": m["box"],
                     "bottom": m["bottom"], "cx": m["cx"], "ref": k == ref,
                     "grounded": fx or k in grounded,
                     "verdict": "실패" if "실패" in mark else "경고" if mark else "통과" if m["drawn"] else "빈 프레임"})
    if loop and n > 1 and ref != 0 and not fx:  # 기준이 0번이면 마지막 프레임 줄에서 이미 견줬습니다
        f, w = compare(n - 1, 0, "반복 이음매(프레임 %d → 0)" % (n - 1))
        fails += f
        warns += w
    if loop and n >= 3:                          # ⑧ 끝에서 처음으로 이어 붙는 자리가 보통 걸음보다 크게 튀는가
        jump, typical, _ = seam([im for _, im in frames])
        if jump > max(SEAM_RATIO * typical, SEAM_FLOOR):
            warns.append("반복 이음매(프레임 %d → 0) 바뀐 칸 %d개 — 이웃한 프레임 사이 보통 %d개(90번째 백분위)의 "
                         "%d배와 %d칸을 넘어 끝에서 처음으로 튑니다" % (n - 1, jump, typical, SEAM_RATIO, SEAM_FLOOR))
    if fx and not loop and n >= 2:               # ⑨ 한 번 터지고 끝나는 이펙트가 큰 채로 끝나는가
        big = max(range(n), key=lambda j: ms[j]["drawn"])
        last, most = ms[-1]["drawn"], ms[big]["drawn"]
        if last > end_ratio * most:
            warns.append("끝 프레임 %d의 그린 칸 %d개 — 가장 큰 프레임 %d(%d칸)의 %.0f%%(허용 %.0f%%)가 남은 채 끝나 "
                         "툭 사라집니다. 작아짐 · 깜빡임 · 소멸 디더로 끝냅니다(rules/pixel-fx.md §3). "
                         "반복 이펙트면 --loop로 봅니다"
                         % (n - 1, last, big, most, 100.0 * last / most, end_ratio * 100))
    return rows, fails, warns


def report(title, rows, fails, warns, note="", fx=False):
    print("[frame] %s — 프레임 %d개%s" % (title, len(rows), note))
    head = ("칸", "이름", "색", "밖", "반투명", "불투명", "부피", "상자(x0,y0,x1,y1)", "바닥y", "중심x", "판정")
    print("  " + " | ".join(head))
    for r in rows:
        box = "-" if r["box"] is None else "%d,%d,%d,%d" % r["box"]
        cells = ("%d%s" % (r["i"], "*" if r["ref"] else ""), r["name"], str(r["colors"]),
                 "-" if r["outside"] is None else str(r["outside"]),
                 str(r["semi"]), str(r["opaque"]),
                 "-" if r["volume"] is None else "%+.1f%%" % (r["volume"] * 100), box,
                 "-" if r["bottom"] is None else "%d%s" % (r["bottom"], "" if r["grounded"] else "(공중)"),
                 "-" if r["cx"] is None else "%.2f" % r["cx"], r["verdict"])
        print("  " + " | ".join(cells))
    if fx:
        print("  (* 부피의 기준 프레임 · --fx: 접지 · 중심 · 부피 · 빈 프레임은 판정하지 않습니다)")
    else:
        print("  (* 기준 프레임 · (공중) 접지 판정에서 뺀 프레임)")
    for f in fails:
        print("  실패 · " + f)
    for w in warns:
        print("  경고 · " + w)
    if not fails:
        print("  통과")


# --- 자기 시험 -------------------------------------------------------------
def self_test():
    """임시 폴더에 합성 시트를 PNG로 쓰고 다시 읽어, 결함마다 잡히는지와 깨끗한 시트가 통과하는지 봅니다."""
    W, H, N = 16, 24, 4
    OUT = (34, 26, 38, 255)
    SKIN = (246, 210, 188, 255)
    CLOTH = (90, 120, 200, 255)
    FX = ((255, 247, 178, 255), (255, 175, 56, 255), (235, 93, 33, 255))     # 이펙트 램프 — 밝은 중심 → 어두운 끝
    HAZE = (196, 192, 208)                                                      # 연기 층 색 — 알파는 따로 줍니다
    pal = {OUT[:3], SKIN[:3], CLOTH[:3], HAZE} | {c[:3] for c in FX}

    def figure(dx=0, dy=0, bob=0, extra=0):
        """머리 · 몸 · 두 다리. bob은 윗몸만 오르내림(발은 그대로), dx · dy는 통째로 옮김."""
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))

        def rect(x0, y0, x1, y1, fill):
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    edge = x in (x0, x1) or y in (y0, y1)
                    im.putpixel((x + dx, y + dy), OUT if edge else fill)
        rect(5, 2 + bob, 10, 7 + bob, SKIN)                 # 머리
        rect(4, 8 + bob, 11, 15, CLOTH)                     # 몸
        rect(4, 16, 7, 22, SKIN)                            # 왼다리 — 바닥 y 22
        rect(8, 16, 11, 22, SKIN)                           # 오른다리
        for y in range(extra):                              # 부피 급증: 등에 짐 덩어리
            for x in range(0, 4):
                im.putpixel((x + dx, 8 + y + dy), CLOTH)
        return im

    def sheet(frames):
        s = Image.new("RGBA", (W * len(frames), H), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            s.alpha_composite(f, (i * W, 0))
        return s

    def burst(r):
        """칸 가운데 (8, 12)에서 반지름 r인 마름모 덩어리 — 이펙트 프레임. r은 6까지(칸 가장자리에 닿지 않게)."""
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for y in range(H):
            for x in range(W):
                d = abs(x - 8) + abs(y - 12)
                if d <= r:
                    im.putpixel((x, y), FX[0] if d <= r // 3 else FX[1] if d < r else FX[2])
        return im

    def block(x0, alpha=255, col=FX[1][:3]):
        """(x0, 10)에서 시작하는 4×4 덩어리 — 반복 이음매 · 반투명 층 시험용."""
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for y in range(10, 14):
            for x in range(x0, x0 + 4):
                im.putpixel((x, y), col + (alpha,))
        return im

    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    clean = [figure(bob=b) for b in (0, 1, 0, 1)]
    cases = []
    cases.append(("깨끗한 시트", clean, {"loop": True}, None))

    f = [im.copy() for im in clean]
    f[2].putpixel((7, 10), (91, 120, 200, 255))             # 옷 색 하나가 1만큼 틀어짐
    cases.append(("색 하나 바뀜", f, {}, ("실패", "팔레트 밖")))

    f = [im.copy() for im in clean]
    f[1].putpixel((6, 4), SKIN[:3] + (180,))
    cases.append(("반투명 한 칸", f, {}, ("실패", "반투명")))

    f = list(clean)
    f[3] = figure(dy=-1, bob=1)                              # 통째로 1px 들림
    cases.append(("발 1px 들림", f, {}, ("실패", "바닥 y")))
    cases.append(("들린 프레임을 접지에서 뺌", f, {"grounded": {0, 1, 2}}, None))

    f = list(clean)
    f[2] = figure(extra=8)
    cases.append(("부피 급증", f, {}, ("경고", "부피")))

    f = list(clean)
    f[1] = figure(dx=2, bob=1)
    cases.append(("중심 이동", f, {}, ("경고", "가로 중심")))

    # 반복 이음매: 기준(1번)에서 첫 프레임은 -1px, 마지막은 +1px — 각각은 허용치 안이지만 이어 붙는 자리는 2px
    f = [figure(dx=-1), figure(bob=1), figure(), figure(dx=1, bob=1)]
    cases.append(("반복 이음매 — 반복 아님", f, {"ref": 1}, None))
    cases.append(("반복 이음매", f, {"ref": 1, "loop": True}, ("경고", "반복 이음매")))

    # 칸 가장자리: 모두 1px 내려 발이 칸 맨 아랫줄에 닿음(다 같이 내려 접지 비교는 그대로)
    cases.append(("칸 가장자리에 닿음", [figure(dy=1, bob=b) for b in (0, 1, 0, 1)], {}, ("경고", "가장자리")))

    # 이펙트 시트(--fx): 끝맺음 · 빈 프레임 · 접지를 보지 않음
    cases.append(("이펙트 — 큰 채로 끝남", [burst(2), burst(6), burst(5), burst(5)], {"fx": True},
                  ("경고", "툭 사라")))
    cases.append(("이펙트 — 작아지며 끝남", [burst(2), burst(6), burst(4), burst(2), burst(0)], {"fx": True}, None))
    cases.append(("이펙트 — 늦게 시작해 깜빡이며 끝남", [blank, burst(6), burst(4), blank, burst(3), blank],
                  {"fx": True}, None))
    f = list(clean)
    f[3] = figure(dy=-1, bob=1)                              # 본체 시트라면 「발 1px 들림」 실패
    cases.append(("이펙트 — 바닥이 다른 프레임", f, {"fx": True, "loop": True}, None))

    # 반복 이음매(바뀐 칸 수): 1px씩 가다가 처음으로 5px 되돌아감 · 갔다가 1px씩 돌아옴
    cases.append(("이음매 — 끝에서 처음으로 튐", [block(x) for x in (3, 4, 5, 6, 7, 8)], {"fx": True, "loop": True},
                  ("경고", "반복 이음매")))
    cases.append(("이음매 — 고르게 돎", [block(x) for x in (3, 4, 5, 6, 5, 4)], {"fx": True, "loop": True}, None))

    # 반투명 층(--alpha-steps 64,128,192)
    steps = {64, 128, 192}
    haze = [block(x, a, HAZE) for x, a in ((4, 64), (5, 128), (6, 64), (5, 128))]
    cases.append(("반투명 층 — 허용 알파", haze, {"fx": True, "loop": True, "alpha_steps": steps}, None))
    bad_haze = [im.copy() for im in haze]
    bad_haze[2].putpixel((7, 11), HAZE + (100,))
    cases.append(("반투명 층 — 허용 밖 알파", bad_haze, {"fx": True, "loop": True, "alpha_steps": steps},
                  ("실패", "허용 밖 알파")))

    fails = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, frames, opt, want in cases:
            p = os.path.join(tmp, "sheet.png")
            sheet(frames).save(p)
            # 이펙트는 명령줄 --fx처럼 빈 칸도 프레임으로 셉니다
            cut, _ = cut_grid(Image.open(p).convert("RGBA"), (W, H), len(frames) if opt.get("fx") else None)
            if len(cut) != len(frames):
                fails.append("%s — 프레임 %d개를 잘라야 하는데 %d개" % (name, len(frames), len(cut)))
                continue
            rows, fl, wn = check(cut, palette=pal, **opt)
            got = [("실패", s) for s in fl] + [("경고", s) for s in wn]
            ok = not got if want is None else any(k == want[0] and want[1] in s for k, s in got)
            if want is not None and want[0] == "경고" and fl:
                ok = False                                   # 경고 결함이 실패까지 끌어내면 안 됩니다
            print("  %s %s — %s" % ("통과" if ok else "어긋남", name,
                                    "; ".join("%s · %s" % g for g in got) or "지적 없음"))
            if not ok:
                fails.append("%s — 기대 %s, 결과 %s" % (name, want or "지적 없음", got or "지적 없음"))
        # 사양 팔레트 없이: 기준 프레임 색 집합이 팔레트가 됩니다
        sheet([im.copy() for im in clean]).save(os.path.join(tmp, "s.png"))
        cut, _ = cut_grid(Image.open(os.path.join(tmp, "s.png")).convert("RGBA"), (W, H))
        cut[2][1].putpixel((7, 10), (1, 2, 3, 255))
        _, fl, _ = check(cut)
        if not any("팔레트 밖" in s for s in fl):
            fails.append("사양 없이 기준 프레임 색 집합 밖의 색을 잡지 못했습니다")
        # 배치 JSON(anim_build.py 형식) — 태그 줄 · 프레임 수 · 반복을 읽어야 합니다
        two = Image.new("RGBA", (W * N, H * 2), (0, 0, 0, 0))
        two.alpha_composite(sheet(clean), (0, 0))
        two.alpha_composite(sheet(clean[:2]), (0, H))
        info = {"cell": [W, H], "tags": {"idle": {"row": 0, "frames": 4, "loop": True},
                                         "wave": {"row": 1, "frames": 2, "loop": False}}}
        seqs = cut_json(two, info)
        if [(t, len(fr), lp) for t, fr, lp in seqs] != [("idle", 4, True), ("wave", 2, False)]:
            fails.append("anim_build 시트 JSON 읽기 — %s" % [(t, len(fr), lp) for t, fr, lp in seqs])
        # Aseprite 시트 JSON(배열 · 태그)
        ase = {"frames": [{"filename": "f%d" % i, "frame": {"x": i * W, "y": 0, "w": W, "h": H}}
                          for i in range(N)],
               "meta": {"frameTags": [{"name": "idle", "from": 0, "to": 3}]}}
        seqs = cut_json(sheet(clean), ase)
        if len(seqs) != 1 or len(seqs[0][1]) != N or check(seqs[0][1], palette=pal)[1]:
            fails.append("Aseprite 시트 JSON 읽기가 어긋났습니다")
        # 예시 사양 파일의 팔레트를 읽을 수 있어야 합니다
        ex = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pixel-spec.example.json")
        if os.path.exists(ex) and not load_palette(ex):
            fails.append("예시 사양의 팔레트가 비었습니다")
        # --fx에 사양이 없으면 팔레트를 보지 않습니다(한 프레임의 색 집합은 이펙트 팔레트가 아닙니다)
        cut = [("f%d" % i, im) for i, im in enumerate((burst(2), burst(6), burst(1)))]
        cut[1][1].putpixel((8, 12), (1, 2, 3, 255))
        if any("팔레트 밖" in s for s in check(cut, fx=True)[1]):
            fails.append("--fx에 사양이 없는데 기준 프레임 색 집합으로 팔레트를 봤습니다")
        # 알파 단계 인자 — 3개까지 · 1~254만
        ok = parse_alpha_steps("64, 128") == {64, 128}
        for arg in ("64,128,192,224", "0,128", "128,255"):
            try:
                parse_alpha_steps(arg)
                ok = False
            except ValueError:
                pass
        if not ok:
            fails.append("--alpha-steps 읽기 — 1~254의 값 3개까지만 받아야 합니다")
        # 명령줄 --fx: 빈 칸도 프레임으로 세어 표에 「빈 프레임」으로 남기고, 사양이 없으면 팔레트를 건너뛴다고 알립니다
        p = os.path.join(tmp, "fx.png")
        sheet([blank, burst(6), burst(4), blank, burst(3), blank]).save(p)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main([p, "--cell", "%dx%d" % (W, H), "--fx"])
        text = buf.getvalue()
        if code != 0 or text.count("| 빈 프레임") != 3 or "--spec" not in text:
            fails.append("명령줄 --fx — 종료 코드 %d(기대 0), 빈 프레임 줄 %d개(기대 3), 팔레트 안내 %s"
                         % (code, text.count("| 빈 프레임"), "있음" if "--spec" in text else "없음"))
        p = os.path.join(tmp, "haze.png")
        sheet(bad_haze).save(p)
        with contextlib.redirect_stdout(io.StringIO()):
            code = main([p, "--cell", "%dx%d" % (W, H), "--fx", "--loop", "--alpha-steps", "64,128,192"])
        if code != 1:
            fails.append("명령줄 --alpha-steps — 허용 밖 알파가 있는데 종료 코드 %d(기대 1)" % code)
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="판정 목록과 배치 지정은 이 파일 맨 위 설명에 있습니다.")
    ap.add_argument("image", nargs="?", help="검사할 스프라이트 시트 PNG")
    ap.add_argument("--cell", help="칸 크기 — 32 또는 32x48")
    ap.add_argument("--frames", type=int, help="--cell과 함께: 앞에서부터 이만큼만 프레임으로 봅니다")
    ap.add_argument("--json", help="시트 정보 JSON (anim_build.py 또는 Aseprite 내보내기)")
    ap.add_argument("--tag", help="--json에서 이 태그만 검사합니다")
    ap.add_argument("--spec", help="사양 파일 — palette를 시트 팔레트로 씁니다. 없으면 기준 프레임의 색 집합")
    ap.add_argument("--ref", type=int, default=0, help="기준 프레임 번호 (기본 0, 태그 안에서 셉니다)")
    ap.add_argument("--grounded", default="all", metavar="0,2,4|all|none",
                    help="발이 땅에 닿는 프레임 — 바닥 y를 기준과 맞춰 봅니다 (기본 all)")
    lp = ap.add_mutually_exclusive_group()
    lp.add_argument("--loop", dest="loop", action="store_true", default=None,
                    help="반복 동작 — 마지막 → 첫 프레임도 봅니다")
    lp.add_argument("--no-loop", dest="loop", action="store_false", help="반복하지 않는 동작")
    ap.add_argument("--center-tol", type=float, default=1.0, help="가로 중심 허용 이동 px (기본 1)")
    ap.add_argument("--volume-tol", type=float, default=0.15, help="부피 허용 변화율 (기본 0.15 = 15%%)")
    ap.add_argument("--fx", action="store_true",
                    help="이펙트 시트 — 접지 · 중심 · 부피 · 빈 프레임을 보지 않고 끝맺음(툭 사라짐)을 봅니다. "
                         "--cell로 자를 때 빈 칸도 프레임으로 셉니다")
    ap.add_argument("--end-ratio", type=float, default=0.10,
                    help="--fx이고 반복이 아닐 때: 끝 프레임에 남아도 되는 그린 칸 — 가장 큰 프레임 대비 (기본 0.10)")
    ap.add_argument("--alpha-steps", metavar="64,128,192",
                    help="반투명 층(연기 · 안개 · 김) — 허용하는 알파 값 2~3개. 목록 밖 알파는 실패. 본체 시트에는 쓰지 않습니다")
    ap.add_argument("--selftest", "--self-test", action="store_true",
                    help="결함 시트를 만들어 각 판정이 잡는지 시험합니다")
    a = ap.parse_args(argv)

    if a.selftest:
        fails = self_test()
        print("[frame] 자기 시험 — %s" % ("통과" if not fails else "실패 %d건" % len(fails)))
        for f in fails:
            print("  실패 · " + f)
        return 1 if fails else 0
    if not a.image or not (a.cell or a.json):
        ap.error("시트 PNG와 --cell 또는 --json이 필요합니다")
    steps = None
    if a.alpha_steps:
        try:
            steps = parse_alpha_steps(a.alpha_steps)
        except ValueError as e:
            ap.error(str(e))

    sheet = Image.open(a.image).convert("RGBA")
    palette = load_palette(a.spec) if a.spec else None
    if a.fx and palette is None:
        print("[frame] 참고 · 팔레트 검사를 건너뜁니다 — --fx는 --spec이 있어야 팔레트를 봅니다"
              "(한 프레임의 색 집합은 이펙트 팔레트가 아닙니다)")
    if a.json:
        with io.open(a.json, encoding="utf-8") as f:
            seqs = cut_json(sheet, json.load(f))
        if a.tag:
            seqs = [s for s in seqs if s[0] == a.tag]
            if not seqs:
                ap.error("태그 %s가 시트 JSON에 없습니다" % a.tag)
        notes = [""] * len(seqs)
    else:
        cell = parse_size(a.cell)
        count = a.frames
        if a.fx and count is None:                  # 이펙트는 빈 칸(늦은 시작 · 깜빡임 · 끝)도 프레임입니다
            count = (sheet.width // cell[0]) * (sheet.height // cell[1])
        frames, skipped = cut_grid(sheet, cell, count)
        seqs = [("(칸)", frames, None)]
        notes = [" · 빈 칸 %d개 건너뜀" % skipped if skipped else ""]
    bad = 0
    for (tag, frames, loop), note in zip(seqs, notes):
        loop = a.loop if a.loop is not None else bool(loop)
        grounded = parse_list(a.grounded, len(frames))
        rows, fails, warns = check(frames, palette, a.ref, grounded, loop, a.center_tol, a.volume_tol,
                                   fx=a.fx, end_ratio=a.end_ratio, alpha_steps=steps)
        report("%s %s" % (a.image, tag), rows, fails, warns,
               note + (" · 반복" if loop else "") + (" · 이펙트" if a.fx else "")
               + (" · 팔레트: 사양" if palette else " · 팔레트: 안 봄" if a.fx else " · 팔레트: 기준 프레임")
               + (" · 알파 단계 %s" % ",".join(str(v) for v in sorted(steps)) if steps else ""), fx=a.fx)
        bad += bool(fails)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
