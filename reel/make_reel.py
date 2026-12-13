#!/usr/bin/env python3
"""
Claude Duet - Reel vertical 1080x1920, 30fps, ~60s, H.264.

Todo el dibujo se hace con PIL (frames) y moviepy ensambla/exporta el MP4.
Uso:
    python make_reel.py                 # render completo -> claude_duet_reel.mp4
    python make_reel.py --preview 12.5  # guarda un PNG del instante 12.5s
    python make_reel.py --contact       # hoja de contactos con 1 frame por escena
"""
import math
import re
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ───────────────────────── Config ─────────────────────────
W, H, FPS = 1080, 1920, 30
PAD = 80                      # padding lateral
MAXW = W - 2 * PAD            # ancho útil de texto = 920
FADE = 0.3                    # fade in/out entre escenas

BG = (15, 15, 15)             # #0F0F0F
BLUE = (107, 155, 250)        # #6B9BFA
WHITE = (255, 255, 255)
GRAY = (165, 168, 180)
CARD = (26, 26, 46)           # #1A1A2E
CARD_LINE = (48, 50, 84)
GREEN = (74, 222, 128)

# Escenas: (nombre, inicio, fin)
SCENES = [
    ("hook", 0, 3), ("intro", 3, 7), ("briefing", 7, 14), ("solo", 14, 22),
    ("apps", 22, 30), ("approve", 30, 37), ("memory", 37, 44),
    ("terminal", 44, 50), ("avail", 50, 55), ("cta", 55, 60),
]
DURATION = SCENES[-1][2]

OUT = Path(__file__).with_name("claude_duet_reel.mp4")

# ───────────────────────── Fuentes ─────────────────────────
BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
MONO_CANDIDATES = [
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "C:/Windows/Fonts/consolab.ttf",
]
EMOJI_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
    "/usr/share/fonts/noto/NotoColorEmoji.ttf",
    "/System/Library/Fonts/Apple Color Emoji.ttc",
]


def _first(paths):
    for p in paths:
        if Path(p).exists():
            return p
    raise FileNotFoundError(f"No encontré fuente en: {paths}")


BOLD, MONO, EMOJI = _first(BOLD_CANDIDATES), _first(MONO_CANDIDATES), _first(EMOJI_CANDIDATES)


@lru_cache(None)
def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else BOLD, int(size))


@lru_cache(None)
def emoji_font():
    return ImageFont.truetype(EMOJI, 109)  # Noto Color Emoji solo existe en 109px


# ───────────────────────── Texto con emojis ─────────────────────────
EMOJI_RE = re.compile("([\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55]\uFE0F?)")


@lru_cache(None)
def emoji_img(ch, size):
    ch = ch.replace("\uFE0F", "")
    big = Image.new("RGBA", (160, 140), (0, 0, 0, 0))
    ImageDraw.Draw(big).text((10, 5), ch, font=emoji_font(), embedded_color=True)
    big = big.crop(big.getbbox())
    h = int(size * 1.05)
    w = max(1, int(big.width * h / big.height))
    return big.resize((w, h), Image.LANCZOS)


def _atoms(runs, mono=False):
    """runs=[(texto,color,size)] -> átomos (kind, str, color, size, ancho)."""
    out = []
    for text, color, size in runs:
        for part in EMOJI_RE.split(text):
            if not part:
                continue
            if EMOJI_RE.fullmatch(part):
                out.append(("e", part, color, size, emoji_img(part, size).width + size * 0.12))
                continue
            for w in re.split(r"( )", part):
                if w:
                    out.append(("t", w, color, size, font(size, mono).getlength(w)))
    return out


@lru_cache(maxsize=512)
def text_img(runs, max_w=MAXW, align="center", mono=False, spacing=1.22):
    """Renderiza runs (con wrap) a una imagen RGBA. runs: tuple de (txt,color,size)."""
    atoms = _atoms(runs, mono)
    lines, cur, cur_w = [], [], 0
    for a in atoms:
        if a[1] == "\n":
            lines.append(cur); cur, cur_w = [], 0; continue
        if a[1] == " " and not cur:
            continue
        if cur_w + a[4] > max_w and a[1] != " " and cur:
            while cur and cur[-1][1] == " ":
                cur.pop()
            lines.append(cur); cur, cur_w = [], 0
        cur.append(a); cur_w += a[4]
    while cur and cur[-1][1] == " ":
        cur.pop()
    if cur:
        lines.append(cur)

    if not lines:
        return Image.new("RGBA", (2, 2), (0, 0, 0, 0))

    def lw(l): return sum(a[4] for a in l)
    def lh(l): return max(a[3] for a in l) * spacing
    total_w = int(max(lw(l) for l in lines)) + 8
    total_h = int(sum(lh(l) for l in lines)) + 12
    img = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = 4
    for l in lines:
        h = lh(l); size = max(a[3] for a in l)
        base = y + size * 1.0
        x = {"center": (total_w - lw(l)) / 2, "left": 4, "right": total_w - lw(l) - 4}[align]
        for kind, s, color, sz, w in l:
            if kind == "t":
                d.text((x, base), s, font=font(sz, mono), fill=color + (255,), anchor="ls")
            else:
                e = emoji_img(s, sz)
                img.alpha_composite(e, (int(x), int(base + sz * 0.12 - e.height)))
            x += w
        y += h
    return img


def T(text, color=WHITE, size=60, **kw):
    """Atajo: un solo run. Soporta marcado [[azul]] para acentos."""
    runs = []
    for i, chunk in enumerate(re.split(r"\[\[|\]\]", text)):
        if chunk:
            runs.append((chunk, BLUE if i % 2 else color, size))
    return text_img(tuple(runs), **kw)


def TS(text, color=WHITE, size=60, accent_size=None, **kw):
    """Igual que T pero el acento puede ser más grande."""
    runs = []
    for i, chunk in enumerate(re.split(r"\[\[|\]\]", text)):
        if chunk:
            runs.append((chunk, BLUE if i % 2 else color, (accent_size or size) if i % 2 else size))
    return text_img(tuple(runs), **kw)


# ───────────────────────── Formas ─────────────────────────
@lru_cache(None)
def rrect_img(w, h, r, fill, outline=None, ow=0):
    s = 3
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle(
        (0, 0, w * s - 1, h * s - 1), r * s, fill=fill,
        outline=outline, width=ow * s)
    return im.resize((w, h), Image.LANCZOS)


@lru_cache(None)
def circle_img(d, fill, outline=None, ow=0):
    return rrect_img(d, d, d // 2, fill, outline, ow)


_glow_cache = {}


def glow_of(img, color=BLUE, radius=28, boost=1.6):
    """Halo difuso del alfa de `img` (RGBA). Cacheado por id de imagen."""
    key = (id(img), color, radius, boost)
    if key not in _glow_cache:
        pad = radius * 3
        a = Image.new("L", (img.width + 2 * pad, img.height + 2 * pad), 0)
        a.paste(img.split()[3], (pad, pad))
        a = a.filter(ImageFilter.GaussianBlur(radius))
        a = a.point(lambda v: min(255, int(v * boost)))
        g = Image.new("RGBA", a.size, color + (0,))
        g.putalpha(a)
        _glow_cache[key] = g
    return _glow_cache[key]


def blit(cv, im, cx, cy, alpha=1.0, scale=1.0):
    """Pega `im` (RGBA) centrada en (cx,cy) con opacidad y escala."""
    if alpha <= 0.003 or scale <= 0.01:
        return
    if abs(scale - 1) > 0.003:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    mask = im.split()[3]
    if alpha < 0.999:
        mask = mask.point(lambda v: int(v * alpha))
    cv.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), mask)


def aaline(cv, p0, p1, color, width=4, alpha=1.0):
    """Línea suavizada (supersampling local)."""
    if alpha <= 0.003:
        return
    pad = width + 4
    x0, y0 = int(min(p0[0], p1[0]) - pad), int(min(p0[1], p1[1]) - pad)
    x1, y1 = int(max(p0[0], p1[0]) + pad), int(max(p0[1], p1[1]) + pad)
    s = 3
    layer = Image.new("L", ((x1 - x0) * s, (y1 - y0) * s), 0)
    ImageDraw.Draw(layer).line(
        [((p0[0] - x0) * s, (p0[1] - y0) * s), ((p1[0] - x0) * s, (p1[1] - y0) * s)],
        fill=255, width=int(width * s))
    layer = layer.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    if alpha < 0.999:
        layer = layer.point(lambda v: int(v * alpha))
    cv.paste(Image.new("RGB", layer.size, color), (x0, y0), layer)


def radial_glow(cv, cx, cy, r, color, alpha):
    """Mancha de luz radial suave (barata: capa pequeña escalada)."""
    if alpha <= 0:
        return
    n = 96
    yy, xx = np.mgrid[0:n, 0:n]
    d = np.hypot(xx - n / 2, yy - n / 2) / (n / 2)
    a = np.clip(1 - d, 0, 1) ** 2 * 255 * alpha
    m = Image.fromarray(a.astype("uint8")).resize((int(2 * r), int(2 * r)), Image.BILINEAR)
    cv.paste(Image.new("RGB", m.size, color), (int(cx - r), int(cy - r)), m)


# ───────────────────────── Easing ─────────────────────────
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, t0, dur): return clamp((t - t0) / dur)
def out_cubic(x): return 1 - (1 - x) ** 3
def out_back(x, s=1.9): x -= 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def smooth(x): return x * x * (3 - 2 * x)


def appear(cv, im, cx, cy, t, t0, dur=0.45, rise=40, pop=False):
    """Aparece desde t0: fade + sube `rise` px (o pop con rebote)."""
    p = prog(t, t0, dur)
    if p <= 0:
        return
    if pop:
        blit(cv, im, cx, cy, alpha=clamp(p * 2), scale=max(0.01, 0.4 + 0.6 * out_back(p)))
    else:
        blit(cv, im, cx, cy + (1 - out_cubic(p)) * rise, alpha=out_cubic(p))


def new_canvas(color=BG):
    return Image.new("RGB", (W, H), color)


# ═════════════════════════ ESCENAS ═════════════════════════
# Cada escena: f(t, dur) -> PIL.Image RGB (t = segundos desde el inicio de la escena)

def scene_hook(t, dur):
    cv = new_canvas()
    radial_glow(cv, 540, 1000, 700, (20, 34, 80), 0.9)

    # Notificación push entrando desde arriba (rebote) + vibración
    p = prog(t, 0.15, 0.7)
    y_final = 330
    y = -200 + (y_final + 200) * out_back(p, 1.5)
    shake = math.sin(t * 60) * 5 * clamp(1 - (t - 1.0) / 0.5) if 1.0 < t < 1.5 else 0
    card = rrect_img(920, 190, 44, CARD + (255,), CARD_LINE + (255,), 3)
    blit(cv, card, 540 + shake, y, alpha=clamp(p * 4))
    icon = rrect_img(112, 112, 28, BLUE + (255,))
    blit(cv, icon, 540 - 460 + 40 + 56 + shake, y, alpha=clamp(p * 4))
    blit(cv, T("D", (15, 15, 15), 78), 540 - 460 + 40 + 56 + shake, y - 2, alpha=clamp(p * 4))
    a4 = clamp(p * 4)
    t1 = T("Claude Duet  ·  ahora", GRAY, 30, align="left", max_w=640)
    t2 = T("Buen día 👋 Tienes 3 cosas urgentes", WHITE, 36, align="left", max_w=640)
    lx0 = 540 - 460 + 40 + 112 + 28 + shake
    blit(cv, t1, lx0 + t1.width / 2, y - 38, alpha=a4)
    blit(cv, t2, lx0 + t2.width / 2, y + 20, alpha=a4)

    # Texto principal
    appear(cv, T("Esta IA te escribe", WHITE, 100), 540, 900, t, 0.9, pop=True)
    p2 = prog(t, 1.35, 0.55)
    if p2 > 0:
        im = T("A TI", BLUE, 260)
        blit(cv, glow_of(im, BLUE, 40, 1.2), 540, 1130, alpha=0.8 * clamp(p2 * 2))
        blit(cv, im, 540, 1130, alpha=clamp(p2 * 2), scale=0.3 + 0.7 * out_back(p2, 2.4))
    return cv


def scene_intro(t, dur):
    cv = new_canvas()
    pulse = 0.75 + 0.25 * math.sin(t * 3.2)
    radial_glow(cv, 540, 880, 650, (22, 40, 100), 0.9 * pulse)
    p = prog(t, 0.0, 0.7)
    im = T("Claude Duet", WHITE, 138)
    if p > 0:
        sc = 0.85 + 0.15 * out_cubic(p)
        blit(cv, glow_of(im, BLUE, 46, 1.8), 540, 880, alpha=clamp(p * 1.5) * pulse, scale=sc)
        blit(cv, glow_of(im, BLUE, 16, 1.4), 540, 880, alpha=clamp(p * 1.5) * 0.9, scale=sc)
        blit(cv, im, 540, 880, alpha=clamp(p * 2), scale=sc)
    appear(cv, T("Tu [[jefe de staff]] con IA", GRAY, 58), 540, 1030, t, 0.8, 0.6)
    # línea azul que se dibuja
    w = int(360 * out_cubic(prog(t, 1.2, 0.7)))
    if w > 2:
        cv.paste(Image.new("RGB", (w, 6), BLUE), (540 - w // 2, 1110))
    return cv


def scene_briefing(t, dur):
    cv = new_canvas()
    radial_glow(cv, 540, 800, 700, (18, 22, 52), 0.8)
    appear(cv, T("☀️  Morning briefing · 8:00", GRAY, 38), 540, 330, t, 0.0, 0.5)

    p = prog(t, 0.1, 0.6)
    cw, ch, cy = 920, 760, 840
    blit(cv, rrect_img(cw, ch, 56, CARD + (255,), CARD_LINE + (255,), 3), 540, cy + (1 - out_cubic(p)) * 60, alpha=p)
    rows = [
        "📧  [[3 mails urgentes]] resumidos",
        "📅  Reunión movida a las [[15:00]]",
        "📊  Dashboard de ventas [[listo]]",
        "⚠️  Un cliente respondió con [[dudas]]",
    ]
    for i, r in enumerate(rows):
        t0 = 0.9 + i * 0.6
        q = prog(t, t0, 0.5)
        y = cy - 255 + i * 170
        if q > 0:
            # separador
            if i:
                cv.paste(Image.new("RGB", (800, 2), CARD_LINE), (140, y - 85))
            im = T(r, WHITE, 43, align="left", max_w=800)
            blit(cv, im, 540 - 460 + 50 + im.width / 2 + (1 - out_cubic(q)) * -80, y, alpha=out_cubic(q))
    appear(cv, TS("Cada mañana te llega un resumen de [[TODO]]", WHITE, 62, 76), 540, 1500, t, 3.6, 0.6)
    return cv


def scene_solo(t, dur):
    cv = new_canvas()
    pw, ph, top = 490, 1130, 230
    lx, rx = 40 + pw // 2, 1080 - 40 - pw // 2
    cy = top + ph // 2
    p = prog(t, 0.0, 0.6)
    # panel izquierdo (más claro) y derecho (oscuro con borde azul)
    blit(cv, rrect_img(pw, ph, 50, (58, 60, 76, 255)), lx - (1 - out_cubic(p)) * 80, cy, alpha=p)
    blit(cv, rrect_img(pw, ph, 50, (12, 14, 30, 255), BLUE + (255,), 4), rx + (1 - out_cubic(p)) * 80, cy, alpha=p)

    # izquierda: tú en clase
    appear(cv, T("Tú en clase 📚", WHITE, 50, max_w=pw - 60), lx, top + 110, t, 0.3, 0.5)
    appear(cv, T("🎓", WHITE, 220), lx, cy + 40, t, 0.6, 0.6, pop=True)
    zz = int(t * 1.5) % 4
    blit(cv, T("Z" * zz if zz else " ", (190, 195, 215), 56), lx + 120, cy - 120)
    appear(cv, T("(atendiendo clase)", (200, 204, 222), 32, max_w=pw - 60), lx, cy + 220, t, 1.0, 0.5)

    # derecha: Duet trabajando
    appear(cv, T("Duet trabajando ⚡", BLUE, 50, max_w=pw - 60), rx, top + 110, t, 0.3, 0.5)
    items = ["Mail de seguimiento redactado", "Informe armado", "Datos organizados"]
    for i, it in enumerate(items):
        t0 = 1.6 + i * 1.5
        q = prog(t, t0, 0.5)
        y = top + 330 + i * 250
        if q > 0:
            # "trabajando…" puntitos antes del check
            blit(cv, T("✅", WHITE, 62), rx - pw / 2 + 85, y, alpha=clamp(q * 2), scale=0.3 + 0.7 * out_back(q, 2.6))
            imt = T(it, WHITE, 38, align="left", max_w=pw - 190)
            blit(cv, imt, rx - pw / 2 + 140 + imt.width / 2, y, alpha=out_cubic(q))
        else:
            # placeholder pendiente (punto parpadeante)
            if t > t0 - 1.2:
                a = 0.4 + 0.4 * math.sin(t * 8)
                blit(cv, circle_img(26, (107, 155, 250, 255)), rx - pw / 2 + 85, y, alpha=a)
    # divisor
    appear(cv, TS("Trabaja [[mientras no estás]]", WHITE, 64, 64), 540, 1580, t, 4.2, 0.6)
    return cv


APPS = [
    ("Gmail", "M", (234, 67, 53)),
    ("Calendar", "31", (66, 133, 244)),
    ("Slack", "#", (224, 30, 90)),
    ("Google Docs", "≡", (66, 133, 244)),
    ("Stripe", "S", (99, 91, 255)),
]


def scene_apps(t, dur):
    cv = new_canvas()
    cx, cy, R = 540, 840, 340
    radial_glow(cv, cx, cy, 600, (18, 24, 60), 0.9)
    # anillo tenue
    ring = Image.new("L", (2 * R * 2, 2 * R * 2), 0)
    ImageDraw.Draw(ring).ellipse((2, 2, 4 * R - 2, 4 * R - 2), outline=70, width=4)
    ring = ring.resize((2 * R, 2 * R), Image.LANCZOS)
    cv.paste(Image.new("RGB", ring.size, BLUE), (cx - R, cy - R), ring.point(lambda v: v // 2))

    for i, (name, mark, col) in enumerate(APPS):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        nx, ny = cx + R * math.cos(ang), cy + R * math.sin(ang)
        t0 = 0.6 + i * 0.9
        q = prog(t, t0, 0.55)
        if q <= 0:
            continue
        # línea que viaja del centro al nodo
        lp = out_cubic(prog(t, t0, 0.5))
        aaline(cv, (cx, cy), (cx + (nx - cx) * lp, cy + (ny - cy) * lp), BLUE, 5, 0.9)
        # pulso viajando por la línea
        pp = (t * 0.8 + i * 0.2) % 1
        if lp >= 1:
            px, py = cx + (nx - cx) * pp, cy + (ny - cy) * pp
            blit(cv, circle_img(18, BLUE + (255,)), px, py, alpha=0.9)
        # nodo
        sc = 0.3 + 0.7 * out_back(q, 2.2)
        blit(cv, circle_img(150, col + (60,)), nx, ny, alpha=q, scale=sc * 1.1)
        blit(cv, circle_img(132, CARD + (255,), col + (255,), 5), nx, ny, alpha=q, scale=sc)
        blit(cv, T(mark, col, 66), nx, ny - 2, alpha=q, scale=sc)
        blit(cv, T(name, WHITE, 32, max_w=300), nx, ny + 100, alpha=clamp(q * 1.5), scale=1)

    # centro
    cp = out_back(prog(t, 0.0, 0.6), 2.0)
    dim = T("Duet", WHITE, 92)
    blit(cv, circle_img(230, (20, 30, 70, 255), BLUE + (255,), 6), cx, cy, scale=cp, alpha=clamp(cp))
    blit(cv, glow_of(dim, BLUE, 22, 1.5), cx, cy, scale=cp, alpha=0.7)
    blit(cv, dim, cx, cy, scale=cp)
    # puntitos extra = "+10.000"
    if t > 5.5:
        for k in range(14):
            a = k * 2 * math.pi / 14 + t * 0.25
            r = R + 150 + 10 * math.sin(t * 2 + k)
            blit(cv, circle_img(14, BLUE + (255,)), cx + r * math.cos(a), cy + r * math.sin(a) * 0.9,
                 alpha=0.5 * clamp((t - 5.5) / 0.6))
    appear(cv, TS("Se conecta a [[+10.000]] plugins", WHITE, 62, 70), 540, 1450, t, 5.0, 0.6)
    return cv


def scene_approve(t, dur):
    cv = new_canvas()
    radial_glow(cv, 540, 800, 650, (18, 22, 52), 0.8)
    p = prog(t, 0.0, 0.6)
    cy = 780
    blit(cv, rrect_img(920, 640, 56, CARD + (255,), CARD_LINE + (255,), 3), 540, cy + (1 - out_cubic(p)) * 70, alpha=p)
    if p > 0.5:
        blit(cv, T("🤖  Duet pide tu aprobación", GRAY, 34), 540, cy - 235, alpha=clamp((p - 0.5) * 2))
        blit(cv, T("¿Enviar [[mail de seguimiento]] a cliente?", WHITE, 62, max_w=800), 540, cy - 90, alpha=clamp((p - 0.5) * 2))
    # botones
    bp = out_back(prog(t, 0.9, 0.5), 1.8)
    by = cy + 165
    press = prog(t, 3.2, 0.25)
    rel = prog(t, 3.45, 0.3)
    s_ok = 1 - 0.08 * math.sin(press * math.pi) if t < 3.8 else 1
    ok_fill = (46, 160, 90, 255) if t > 3.3 else (36, 60, 48, 255)
    ok_line = (74, 222, 128, 255)
    if t > 0.9:
        blit(cv, rrect_img(400, 128, 40, ok_fill, ok_line, 4), 540 - 215, by, scale=bp * s_ok, alpha=clamp(bp))
        blit(cv, T("✅ Aprobar", WHITE, 46, max_w=380), 540 - 215, by, scale=bp * s_ok, alpha=clamp(bp))
        dim = 1.0 if t < 3.2 else 1 - 0.65 * rel
        blit(cv, rrect_img(400, 128, 40, (60, 34, 40, 255), (240, 90, 100, 255), 4), 540 + 215, by, scale=bp, alpha=clamp(bp) * dim)
        blit(cv, T("❌ Rechazar", WHITE, 46, max_w=380), 540 + 215, by, scale=bp, alpha=clamp(bp) * dim)
    # "tap": cursor + ondas
    if 2.4 < t < 4.2:
        mp = out_cubic(prog(t, 2.4, 0.8))
        tx, ty = 540 + 900 * (1 - mp) * 0.15 + (-215) + 60 * (1 - mp), by + 300 * (1 - mp) + 55
        blit(cv, circle_img(60, (255, 255, 255, 110), (255, 255, 255, 220), 3), tx, ty,
             scale=1 - 0.2 * math.sin(press * math.pi))
        if t > 3.2:
            rp = prog(t, 3.2, 0.7)
            blit(cv, circle_img(220, (0, 0, 0, 0), (74, 222, 128, 255), 6), 540 - 215, by,
                 scale=0.5 + 0.8 * rp, alpha=0.8 * (1 - rp))
    if t > 3.9:
        appear(cv, T("Enviado ✅", GREEN, 40), 540 - 215, by + 110, t, 3.9, 0.4, rise=15)
    appear(cv, TS("Nada importante pasa sin [[tu permiso]]", WHITE, 62, 66), 540, 1380, t, 4.3, 0.6)
    return cv


def scene_memory(t, dur):
    cv = new_canvas()
    cx, cy = 540, 640
    radial_glow(cv, cx, cy, 560, (24, 40, 110), 0.9)
    nodes = ["Mails", "Notas", "Proyectos", "Clientes", "Agenda", "Archivos"]
    for i, name in enumerate(nodes):
        ang = -math.pi / 2 + i * 2 * math.pi / len(nodes) + 0.3
        rx_, ry_ = 380, 330
        nx, ny = cx + rx_ * math.cos(ang), cy + ry_ * math.sin(ang)
        t0 = 0.5 + i * 0.35
        q = prog(t, t0, 0.5)
        if q <= 0:
            continue
        lp = out_cubic(q)
        aaline(cv, (cx, cy), (cx + (nx - cx) * lp, cy + (ny - cy) * lp), BLUE, 4, 0.75)
        if q >= 1:
            pp = (t * 0.7 + i * 0.17) % 1
            blit(cv, circle_img(16, WHITE + (255,)), cx + (nx - cx) * pp, cy + (ny - cy) * pp, alpha=0.8)
        blit(cv, circle_img(30, BLUE + (255,)), nx, ny, alpha=q, scale=0.4 + 0.6 * out_back(q))
        blit(cv, T(name, WHITE, 34, max_w=300), nx, ny + 46, alpha=q)
    # cerebro
    bp = out_back(prog(t, 0.0, 0.7), 1.8)
    bob = 1 + 0.03 * math.sin(t * 3)
    brain = emoji_img("🧠", 260)
    blit(cv, circle_img(340, (22, 34, 82, 255), BLUE + (255,), 5), cx, cy, scale=bp * bob, alpha=clamp(bp))
    blit(cv, brain, cx, cy + 4, scale=bp * bob, alpha=clamp(bp))
    appear(cv, TS("Usa tu [[memoria]] y [[conexiones]] de Claude", WHITE, 70, 70), 540, 1230, t, 2.6, 0.6)
    appear(cv, T("No tienes que repetirle nada", GRAY, 52), 540, 1480, t, 3.6, 0.6)
    return cv


def scene_terminal(t, dur):
    cv = new_canvas((8, 28, 18))
    radial_glow(cv, 540, 760, 650, (16, 70, 40), 0.7)
    p = prog(t, 0.0, 0.5)
    cy = 760
    ww, wh = 920, 620
    blit(cv, rrect_img(ww, wh, 36, (5, 17, 11, 255), (31, 111, 66, 255), 3), 540, cy + (1 - out_cubic(p)) * 50, alpha=p)
    for k, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        blit(cv, circle_img(26, c + (255,)), 540 - ww // 2 + 50 + k * 42, cy - wh // 2 + 46, alpha=p)
    blit(cv, T("duet@claude ~ status", (120, 190, 150), 28, mono=True), 540, cy - wh // 2 + 46, alpha=p)

    lines = [("modelo", "Claude Opus 5.5"), ("estado", "disponible"), ("costo extra", "$0")]
    typed_total = 0.0
    x0, y0 = 540 - ww // 2 + 50, cy - wh // 2 + 150
    cps = 24  # caracteres/seg
    start = 0.7
    cursor_at = None
    for i, (k, v) in enumerate(lines):
        full = f"> {k}: {v}"
        n = int(clamp((t - start - typed_total) * cps, 0, len(full)))
        typed_total += len(full) / cps + 0.25
        if n <= 0:
            continue
        shown = full[:n]
        head = shown[: min(n, len(f"> {k}: "))]
        tail = shown[len(head):]
        runs = [(head, GREEN, 44)]
        if tail:
            runs.append((tail, BLUE if i != 1 else WHITE, 44))
        im = text_img(tuple(runs), max_w=ww - 100, align="left", mono=True, spacing=1.3)
        y = y0 + i * 130
        blit(cv, im, x0 + im.width / 2 - 4, y)
        cursor_at = (x0 + im.width - 4, y)
    # cursor parpadeante
    if cursor_at and int(t * 2.5) % 2 == 0:
        cv.paste(Image.new("RGB", (20, 48), GREEN), (int(cursor_at[0]) + 6, int(cursor_at[1]) - 26))
    appear(cv, TS("Corre en uno de los modelos [[más avanzados]] de Anthropic", WHITE, 58, 58), 540, 1300, t, 3.4, 0.6)
    return cv


def scene_avail(t, dur):
    cv = new_canvas()
    radial_glow(cv, 540, 900, 650, (18, 22, 52), 0.8)
    blocks = [
        ("🗓️", "Disponible desde el [[10 de diciembre 2026]]"),
        ("🌎", "[[153 países]] · Sin lista de espera"),
        ("💎", "Incluido en [[Pro, Max, Ultra y Team]]"),
    ]
    for i, (ic, txt) in enumerate(blocks):
        t0 = 0.3 + i * 1.3
        q = prog(t, t0, 0.55)
        y = 560 + i * 330
        if q <= 0:
            continue
        blit(cv, rrect_img(920, 260, 48, CARD + (255,), CARD_LINE + (255,), 3), 540, y + (1 - out_cubic(q)) * 50, alpha=out_cubic(q))
        cv.paste(Image.new("RGB", (8, 150), BLUE), (540 - 460 + 30, int(y - 75 + (1 - out_cubic(q)) * 50)),
                 Image.new("L", (8, 150), int(255 * out_cubic(q))))
        im = T(txt, WHITE, 52, max_w=720, align="left")
        blit(cv, T(ic, WHITE, 70), 540 - 460 + 105, y + (1 - out_cubic(q)) * 50, alpha=out_cubic(q))
        blit(cv, im, 540 - 460 + 170 + im.width / 2, y + (1 - out_cubic(q)) * 50, alpha=out_cubic(q))
    return cv


def scene_cta(t, dur):
    cv = new_canvas()
    pulse = 0.8 + 0.2 * math.sin(t * 3)
    radial_glow(cv, 540, 900, 700, (24, 40, 110), 0.8 * pulse)
    appear(cv, TS("¿Lo vas a usar o vas a seguir haciéndolo [[todo solo]]?", WHITE, 84, 92), 540, 840, t, 0.2, 0.7)
    appear(cv, T("[[@tu_usuario]] · Sígueme para más IA", GRAY, 46, max_w=MAXW), 540, 1360, t, 1.5, 0.6)
    # botón "Seguir" pulsando
    q = prog(t, 2.2, 0.5)
    if q > 0:
        s = (0.35 + 0.65 * out_back(q)) * (1 + 0.03 * math.sin(t * 6))
        blit(cv, rrect_img(360, 100, 50, BLUE + (255,)), 540, 1500, scale=s, alpha=clamp(q * 2))
        blit(cv, T("Seguir +", (15, 15, 15), 46), 540, 1500, scale=s, alpha=clamp(q * 2))
    return cv


RENDERERS = {
    "hook": scene_hook, "intro": scene_intro, "briefing": scene_briefing, "solo": scene_solo,
    "apps": scene_apps, "approve": scene_approve, "memory": scene_memory,
    "terminal": scene_terminal, "avail": scene_avail, "cta": scene_cta,
}


# ───────────────────────── Ensamble ─────────────────────────
def frame_at(t):
    t = min(max(t, 0), DURATION - 1e-3)
    for name, a, b in SCENES:
        if a <= t < b:
            break
    lt = t - a
    img = RENDERERS[name](lt, b - a)
    # fade in/out de 0.3 s entre escenas (la primera arranca directa)
    alpha = 1.0
    if a > 0 and lt < FADE:
        alpha = min(alpha, lt / FADE)
    if (b - t) < FADE:
        alpha = min(alpha, (b - t) / FADE)
    if alpha < 1:
        img = Image.blend(Image.new("RGB", (W, H), BG), img, smooth(clamp(alpha)))
    return img


def make_frame(t):
    return np.asarray(frame_at(t))


def main():
    if "--preview" in sys.argv:
        ts = float(sys.argv[sys.argv.index("--preview") + 1])
        out = OUT.with_name(f"preview_{ts:g}s.png")
        frame_at(ts).save(out); print(out); return
    if "--contact" in sys.argv:
        pts = [1.8, 5.5, 11.5, 20.5, 27.5, 34.5, 41.5, 48.0, 53.5, 58.0]
        sheet = Image.new("RGB", (5 * 360, 2 * 640), BG)
        for i, ts in enumerate(pts):
            sheet.paste(frame_at(ts).resize((360, 640), Image.LANCZOS), ((i % 5) * 360, (i // 5) * 640))
        out = OUT.with_name("contact_sheet.png"); sheet.save(out); print(out); return

    from moviepy import VideoClip
    clip = VideoClip(make_frame, duration=DURATION).with_fps(FPS)
    clip.write_videofile(
        str(OUT), fps=FPS, codec="libx264", audio=False, preset="medium",
        ffmpeg_params=["-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart"],
        threads=4,
    )
    print("OK ->", OUT)


if __name__ == "__main__":
    main()
