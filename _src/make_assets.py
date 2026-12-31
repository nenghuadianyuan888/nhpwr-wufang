# -*- coding: utf-8 -*-
"""用户 docx 实拍图 -> 抠图（透明底）-> 机柜加公司名 -> 产品卡/横幅合成。
用法：python3 _src/make_assets.py [cut|brand|compose|all]
"""
import os, sys, json, math
from collections import deque
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
SRC = os.path.join(BASE, "assets_src")
CUT = os.path.join(ROOT, "assets", "img", "cut")
OUTP = os.path.join(ROOT, "assets", "img", "p")
OUTB = os.path.join(ROOT, "assets", "img", "b")
for d in (CUT, OUTP, OUTB):
    os.makedirs(d, exist_ok=True)

FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
WORK = 420


def border_color(arr):
    b = np.concatenate([arr[0, :, :3], arr[-1, :, :3], arr[:, 0, :3], arr[:, -1, :3]])
    return np.median(b, axis=0)


def flood_bg(small, tol):
    h, w = small.shape[:2]
    bgc = border_color(small)
    d = np.sqrt(((small[:, :, :3].astype(np.float32) - bgc) ** 2).sum(axis=2))
    cand = d < tol
    mask = np.zeros((h, w), bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if cand[y, x] and not mask[y, x]:
                mask[y, x] = True; q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if cand[y, x] and not mask[y, x]:
                mask[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and cand[ny, nx] and not mask[ny, nx]:
                mask[ny, nx] = True; q.append((ny, nx))
    return mask


def cut_one(path, name, tol=46):
    im = Image.open(path)
    has_a = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    rgba = im.convert("RGBA")
    a = np.array(rgba)
    alpha = a[:, :, 3]
    if has_a and (alpha < 12).mean() > 0.10:
        fg = rgba
        bb = Image.fromarray(alpha).getbbox()
        if bb:
            fg = fg.crop(bb)
        method = "alpha"
    else:
        rgb = im.convert("RGB")
        w, h = rgb.size
        sc = WORK / max(w, h)
        sm = np.array(rgb.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS))
        mask = flood_bg(sm, tol)
        cov = mask.mean()
        if cov < 0.12 or cov > 0.95:
            return None
        m = Image.fromarray((mask * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
        m = m.filter(ImageFilter.GaussianBlur(max(1.0, w / 400)))
        al = 1.0 - np.array(m).astype(np.float32) / 255.0
        al = np.clip((al - 0.25) / 0.5, 0, 1)
        newa = (alpha.astype(np.float32) * al).astype(np.uint8)
        fg = Image.fromarray(np.dstack([a[:, :, 0], a[:, :, 1], a[:, :, 2], newa]), "RGBA")
        bb = Image.fromarray(newa).getbbox()
        if bb:
            fg = fg.crop(bb)
        method = "flood"
    w, h = fg.size
    if max(w, h) > 1000:
        s = 1000 / max(w, h)
        fg = fg.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    dst = os.path.join(CUT, name + ".webp")
    fg.save(dst, "WEBP", quality=90, method=6)
    return dict(name=name, src=os.path.basename(path), size=list(fg.size), method=method)


def do_cut():
    files = sorted([f for f in os.listdir(SRC) if f.lower().endswith((".png", ".jpg", ".jpeg"))],
                   key=lambda x: int("".join(c for c in x if c.isdigit()) or 0))
    logs = []
    for f in files:
        n = "p" + "".join(c for c in f if c.isdigit())
        if n == "p1":
            continue
        try:
            r = cut_one(os.path.join(SRC, f), n)
        except Exception as e:
            print("ERR", f, e); r = None
        if r:
            logs.append(r)
    json.dump(logs, open(os.path.join(CUT, "index.json"), "w"), ensure_ascii=False, indent=1)
    print("cutouts:", len(logs), "of", len(files) - 1)
    for r in logs:
        print(r["name"], r["size"], r["method"])




# ============================================================
# 机柜加公司名（品牌标签）+ 卡片 / 横幅合成
# ============================================================
def brand_one(name):
    p = os.path.join(CUT, name + ".webp")
    im = Image.open(p).convert("RGBA")
    w, h = im.size
    fh = max(18, int(h * 0.035))
    f = ImageFont.truetype(FONT_BOLD, fh)
    f2 = ImageFont.truetype(FONT_BOLD, max(9, fh // 3))
    txt = "济南能华机电"
    d = ImageDraw.Draw(im)
    if w / h > 1.5:
        x, y = int(w * 0.30), int(h * 0.06)
    else:
        x, y = int(w * 0.09), int(h * 0.84)
    tw = d.textlength(txt, font=f)
    d.rectangle([x - 6, y - 4, x + tw + 6, y + fh + 12], fill=(255, 255, 255, 165))
    d.text((x, y), txt, font=f, fill=(18, 46, 88, 235))
    d.text((x + 2, y + fh + 1), "NENGHUA POWER", font=f2, fill=(18, 46, 88, 195))
    im.save(p, "WEBP", quality=90, method=6)


def do_brand():
    names = sorted([f[:-5] for f in os.listdir(CUT) if f.endswith(".webp")], key=lambda x: int(x[1:]))
    for n in names:
        brand_one(n)
    print("branded", len(names))


CARD_W, CARD_H = 900, 675


def cut(name):
    return Image.open(os.path.join(CUT, name + ".webp")).convert("RGBA")


def vgrad(size, top, bottom):
    w, h = size
    t = np.linspace(0, 1, h)[:, None]
    arr = np.zeros((h, w, 3), np.float32)
    for i in range(3):
        arr[:, :, i] = top[i] + (bottom[i] - top[i]) * t
    return Image.fromarray(arr.astype(np.uint8))


def radial(size, center, radius, color, strength=1.0):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - center[0]) ** 2 + (yy - center[1]) ** 2) / radius
    a = np.clip(1 - d, 0, 1) ** 2 * strength
    layer = np.zeros((h, w, 4), np.uint8)
    layer[:, :, 0], layer[:, :, 1], layer[:, :, 2] = color
    layer[:, :, 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(layer, "RGBA")


def fit(im, bw, bh):
    s = min(bw / im.width, bh / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def shadow(size, box, blur=28, alpha=90):
    w, h = size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse(box, fill=alpha)
    m = m.filter(ImageFilter.GaussianBlur(blur))
    sh = Image.new("RGBA", (w, h), (18, 36, 62, 0))
    sh.putalpha(m)
    return sh


def card(sid, cutname):
    bg = vgrad((CARD_W, CARD_H), (246, 249, 253), (219, 229, 242))
    bg = Image.alpha_composite(bg.convert("RGBA"), radial((CARD_W, CARD_H), (CARD_W * .5, CARD_H * .42), CARD_W * .62, (255, 255, 255), .95))
    grid = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    for x in range(0, CARD_W, 45):
        d.line([(x, 0), (x, CARD_H)], fill=(110, 140, 178, 20))
    for y in range(0, CARD_H, 45):
        d.line([(0, y), (CARD_W, y)], fill=(110, 140, 178, 20))
    bg = Image.alpha_composite(bg, grid)
    prod = fit(cut(cutname), int(CARD_W * .82), int(CARD_H * .82))
    px, py = (CARD_W - prod.width) // 2, int(CARD_H * .93 - prod.height)
    bg = Image.alpha_composite(bg, shadow((CARD_W, CARD_H),
                                         (px + prod.width * .12, py + prod.height * .93,
                                          px + prod.width * .88, py + prod.height * 1.02), blur=22, alpha=105))
    bg.paste(prod, (px, py), prod)
    bg.convert("RGB").save(os.path.join(OUTP, sid + ".webp"), "WEBP", quality=86, method=6)


def banner(sid, cutname):
    bg = vgrad((CARD_W, CARD_H), (7, 20, 38), (14, 40, 72)).convert("RGBA")
    bg = Image.alpha_composite(bg, radial((CARD_W, CARD_H), (CARD_W * .74, CARD_H * .46), CARD_W * .58, (26, 170, 214), .55))
    grid = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    for x in range(0, CARD_W, 45):
        d.line([(x, 0), (x, CARD_H)], fill=(120, 205, 230, 24))
    for y in range(0, CARD_H, 45):
        d.line([(0, y), (CARD_W, y)], fill=(120, 205, 230, 24))
    bg = Image.alpha_composite(bg, grid)
    prod = fit(cut(cutname), int(CARD_W * .86), int(CARD_H * .86))
    px, py = (CARD_W - prod.width) // 2, int(CARD_H * .95 - prod.height)
    bg = Image.alpha_composite(bg, radial((CARD_W, CARD_H), (px + prod.width // 2, py + prod.height // 2), prod.width * .62, (90, 220, 240), .40))
    bg = Image.alpha_composite(bg, shadow((CARD_W, CARD_H),
                                         (px + prod.width * .10, py + prod.height * .92,
                                          px + prod.width * .90, py + prod.height * 1.01), blur=26, alpha=170))
    bg.paste(prod, (px, py), prod)
    bg.convert("RGB").save(os.path.join(OUTB, sid + ".webp"), "WEBP", quality=86, method=6)


MODELS = {
    "10k": "p6", "20k": "p5", "30k": "p23", "50k": "p18",
    "100k": "p14", "150k": "p19", "200k": "p21", "300k": "p20",
    "accessory": "p22", "rack": "p24", "selection": "p17", "custom": "p4",
}


def compose():
    for sid, c in MODELS.items():
        card(sid, c)
        banner(sid, c)
    # 产品图透明底复制（以 slug 命名，供 banner / 卡片 / 详情页直接引用）
    for sid, c in MODELS.items():
        im = cut(c)
        im.save(os.path.join(ROOT, "assets", "img", "prod-" + sid + ".webp"), "WEBP", quality=90, method=6)
    # 首页 Hero：深蓝工业背景 + 透明产品图
    W, H = 1600, 900
    bg = vgrad((W, H), (6, 18, 34), (12, 34, 62)).convert("RGBA")
    bg = Image.alpha_composite(bg, radial((W, H), (1180, 420), 760, (20, 160, 210), .50))
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(grid)
    for x in range(0, W, 60):
        dd.line([(x, 0), (x, H)], fill=(120, 205, 230, 20))
    for y in range(0, H, 60):
        dd.line([(0, y), (W, y)], fill=(120, 205, 230, 20))
    bg = Image.alpha_composite(bg, grid)
    unit = fit(cut("p20"), 860, 760)
    ux, uy = W - unit.width - 90, H - unit.height - 30
    bg = Image.alpha_composite(bg, shadow((W, H), (ux + 60, uy + unit.height * .93, ux + unit.width - 60, uy + unit.height * 1.02), blur=36, alpha=200))
    bg = Image.alpha_composite(bg, radial((W, H), (ux + unit.width // 2, uy + unit.height // 2), unit.width * .8, (60, 200, 230), .28))
    bg.paste(unit, (ux, uy), unit)
    bg.convert("RGB").save(os.path.join(ROOT, "assets", "img", "hero.webp"), "WEBP", quality=88, method=6)
    # 关于页 / 资讯页配图：机柜队列横图
    W2, H2 = 1600, 760
    bg2 = vgrad((W2, H2), (10, 26, 46), (16, 46, 80)).convert("RGBA")
    bg2 = Image.alpha_composite(bg2, radial((W2, H2), (1300, 300), 700, (24, 170, 214), .45))
    xs = 40
    for i, cn in enumerate(["p7", "p15", "p14", "p19", "p21"]):
        u = fit(cut(cn), 330, 420)
        bg2.paste(u, (xs, H2 - u.height - 20), u)
        xs += u.width + 8
    bg2.convert("RGB").save(os.path.join(ROOT, "assets", "img", "lineup.webp"), "WEBP", quality=86, method=6)
    # 微信二维码（客户文档 image1）
    qr = Image.open(os.path.join(SRC, "image1.jpeg")).convert("RGB")
    qr.save(os.path.join(ROOT, "assets", "img", "wechat-qr.png"))
    print("composed", len(MODELS), "cards/banners + hero + lineup")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg in ("cut", "all"):
        do_cut()
    if arg in ("brand", "all"):
        do_brand()
    if arg in ("compose", "all"):
        compose()
