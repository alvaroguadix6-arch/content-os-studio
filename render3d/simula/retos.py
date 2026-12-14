"""NIVEL OCULTO · Retos geográficos 2D (diciembre): silueta, duelo de comunidades y preguntas por niveles.

Estética de concurso: fondo con focos, mapas grandes con relieve y brillo, poco a la vez en pantalla. Sin
introducción: el gancho y la primera pregunta desde el primer segundo. Mínimo 5 s para responder, más según el nivel.

    python retos.py guion  retos/silueta-1.json  guion.json          (para gravedad/voz.py)
    RETO=retos/silueta-1.json python retos.py frames <voz> <frames>
    RETO=retos/silueta-1.json python montaje.py retos --narracion <voz> --frames <frames> --out x.mp4
Datos de cada reto con fuente en su JSON (puerta de hechos). Solo PIL + numpy; gratis.
"""
from __future__ import annotations

import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from zona_segura import exento

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
MOOD, BPM = "epico", 96
YEL, CYAN, WHITE, INK = (255, 206, 60), (120, 225, 255), (255, 255, 255), (16, 12, 44)
BLUE, RED, GREEN = (72, 142, 255), (255, 88, 98), (60, 220, 140)
FD = "/usr/share/fonts/opentype/inter/"
_fc = {}


def font(st, sz):
    k = (st, int(sz))
    if k not in _fc:
        try:
            _fc[k] = ImageFont.truetype(FD + f"InterDisplay-{st}.otf", int(sz))
        except OSError:
            _fc[k] = ImageFont.truetype(FD + f"Inter-{st}.otf", int(sz))
    return _fc[k]


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def back(x):
    x = min(1.0, max(0.0, x))
    c = 1.7
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


GEO = json.load(open(os.path.join(HERE, "quizzes", "provincias.geojson"), encoding="utf-8"))
P = {}
for _f in GEO["features"]:
    _g = _f["geometry"]
    _polys = _g["coordinates"] if _g["type"] == "MultiPolygon" else [_g["coordinates"]]
    P[_f["properties"]["name"]] = [np.array(p[0], float) for p in _polys if len(p[0]) > 3]
PEN = [n for n in P if n not in ("Las Palmas", "Santa Cruz De Tenerife", "Ceuta", "Melilla")]
CXF = math.cos(math.radians(40))


def bbox(names):
    pts = np.concatenate([r for n in names for r in P[n]])
    x, y = pts[:, 0] * CXF, -pts[:, 1]
    return x.min(), y.min(), x.max(), y.max()


def fit(names, box, k=None):
    """Proyección (ox, oy, k) que encaja `names` en `box`; con k fijo, solo centra (escalas comparables)."""
    x0, y0, x1, y1 = bbox(names)
    bx0, by0, bx1, by1 = box
    if k is None:
        k = min((bx1 - bx0) / (x1 - x0), (by1 - by0) / (y1 - y0))
    return ((bx0 + bx1) / 2 - (x0 + x1) / 2 * k, (by0 + by1) / 2 - (y0 + y1) / 2 * k, k)


def lerp_pr(a, b, u):
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(3))


def pts(r, pr, s=1):
    ox, oy, k = pr
    return list(zip(((ox + r[:, 0] * CXF * k) * s).tolist(), ((oy - r[:, 1] * k) * s).tolist()))


# ───── fondo de plató (fijo, se calcula una vez) ─────
def _fondo():
    with exento():
        return _fondo_()


# Temas de color (variedad entre vídeos de la misma serie; cada reto elige uno con "tema")
TEMAS = {
    "noche": dict(top=(14, 12, 46), bot=(44, 20, 88), luz=(150, 170, 255), mapa=(46, 58, 150), borde=(120, 225, 255)),
    "oceano": dict(top=(4, 22, 44), bot=(8, 64, 86), luz=(120, 220, 255), mapa=(26, 84, 128), borde=(140, 240, 230)),
    "volcan": dict(top=(26, 8, 18), bot=(84, 22, 30), luz=(255, 150, 110), mapa=(104, 40, 64), borde=(255, 190, 120)),
    "bosque": dict(top=(6, 26, 20), bot=(18, 66, 48), luz=(150, 255, 190), mapa=(30, 92, 74), borde=(170, 255, 200)),
}
TEMA = TEMAS["noche"]


def usar_tema(nombre):
    global TEMA, FONDO
    TEMA, FONDO = TEMAS.get(nombre or "noche", TEMAS["noche"]), None


def _fondo_():
    y = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array(TEMA["top"]), np.array(TEMA["bot"])
    img = (top + (bot - top) * y) * np.ones((1, W, 1))
    im = Image.fromarray(img.astype(np.uint8)).convert("RGBA")
    luz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(luz)
    for x in (170, 910):
        d.polygon([(x - 40, -40), (x + 40, -40), (540 + (x - 540) * 0.25 + 280, 1550), (540 + (x - 540) * 0.25 - 280, 1550)], fill=TEMA["luz"] + (46,))
    im.alpha_composite(luz.filter(ImageFilter.GaussianBlur(70)))
    v = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(v).ellipse([-400, 1250, 1480, 2500], fill=(0, 0, 0, 130))
    im.alpha_composite(v.filter(ImageFilter.GaussianBlur(130)))
    return im


FONDO = None


def fondo(t):
    global FONDO
    if FONDO is None:
        FONDO = _fondo()
    im = FONDO.copy()
    # destello lento de los focos (vida sin distraer)
    a = int(18 + 14 * math.sin(t * 1.3))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([240, 520, 840, 1120], fill=(120, 140, 255, a))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
    return im


def glow_text(im, xy, txt, f, col=WHITE, glow=YEL, r=14, a=1.0):
    if a <= 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text(xy, txt, font=f, fill=glow + (int(200 * a),), anchor="mm")
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(r)))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text(xy, txt, font=f, fill=col + (int(255 * a),), anchor="mm", stroke_width=3, stroke_fill=INK + (int(255 * a),))
    im.alpha_composite(lay)


def chip(im, cx, cy, txt, bg=YEL, fg=INK, sz=40, a=1.0, sc=1.0):
    if a <= 0 or sc <= 0.05:
        return
    f = font("Black", sz * sc)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    w = d.textlength(txt, font=f)
    h = sz * 0.82 * sc
    d.rounded_rectangle([cx - w / 2 - 28 * sc, cy - h, cx + w / 2 + 28 * sc, cy + h], int(h), fill=bg + (int(255 * a),))
    d.text((cx, cy), txt, font=f, fill=fg + (int(255 * a),), anchor="mm")
    im.alpha_composite(lay)


def wrap(d, txt, f, maxw):
    out, cur = [], ""
    for w in txt.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            out.append(cur)
            cur = w
    return out + ([cur] if cur else [])


def titular(im, txt, t0, t, y=250, sz=64):
    """Gancho/pregunta arriba: entra con un pequeño rebote. Devuelve la y de debajo del texto."""
    u = back((t - t0) / 0.45)
    d = ImageDraw.Draw(im)
    if u <= 0:
        return y + len(wrap(d, txt.upper(), font("Black", sz), 820)) * (sz + 10)
    f = font("Black", sz)
    lines = wrap(d, txt.upper(), f, 820)
    for i, ln in enumerate(lines):
        glow_text(im, (540, y + i * (sz + 10) - (1 - u) * 40), ln, f, a=min(1, u))
    return y + len(lines) * (sz + 10)


def temporizador(im, cx, cy, t0, dur, t):
    """Anillo que se vacía; los últimos 2 s late en rojo."""
    if not (t0 <= t <= t0 + dur + 0.25):
        return
    rest = max(0.0, t0 + dur - t)
    frac = rest / dur
    n = math.ceil(rest - 1e-6)
    urg = rest <= 2.0
    pulse = 1 + (0.06 * math.sin((t - t0) * 2 * math.pi) if urg else 0)
    r = 74 * pulse
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(18, 16, 56, 235), outline=(70, 70, 140, 255), width=9)
    d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * frac, fill=(RED if urg else YEL) + (255,), width=12)
    d.text((cx, cy + 2), str(max(n, 0)), font=font("Black", max(8, 78 * pulse)), fill=WHITE, anchor="mm")
    im.alpha_composite(lay)


def marcador(im, i_act, n, y, t_reveal, t):
    """Fila discreta de 5 casillas (la actual en amarillo; las pasadas en verde)."""
    d = ImageDraw.Draw(im)
    for i in range(n):
        x = 540 + (i - (n - 1) / 2) * 56
        done = i < i_act or (i == i_act and t >= t_reveal)
        col = GREEN if done else (YEL if i == i_act else (64, 64, 116))
        d.rounded_rectangle([x - 20, y - 20, x + 20, y + 20], 9, fill=col)


# ───── capas de mapa ─────
def capa_mapa(names, pr, fill=None, borde=None, hl=None, hl_col=YEL, hl_a=1.0, alpha=1.0, sombra=True, sil=False):
    fill, borde = fill or TEMA["mapa"], borde or TEMA["borde"]
    S = 2
    big = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    lines = Image.new("RGBA", big.size, (0, 0, 0, 0))
    dl = ImageDraw.Draw(lines)
    for n in names:
        for r in P[n]:
            p = pts(r, pr, S)
            d.polygon(p, fill=(8, 8, 24, 255) if sil else fill + (255,))
            dl.line(p + [p[0]], fill=(YEL if sil else borde) + (235,), width=(5 if sil else 2) * S, joint="curve")
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    if sombra:
        sh = big.split()[3].filter(ImageFilter.GaussianBlur(16 * S))
        out.paste((0, 0, 20, 190), (0, 16 * S), sh)
    out.alpha_composite(big)
    g = lines.filter(ImageFilter.GaussianBlur((16 if sil else 6) * S))
    out.alpha_composite(g)
    if sil:
        out.alpha_composite(g)
    out.alpha_composite(lines)
    if hl:
        h = Image.new("RGBA", big.size, (0, 0, 0, 0))
        dh = ImageDraw.Draw(h)
        for r in [r for n in hl for r in P[n]]:
            p = pts(r, pr, S)
            dh.polygon(p, fill=hl_col + (int(255 * hl_a),))
            dh.line(p + [p[0]], fill=(255, 250, 225, int(255 * hl_a)), width=3 * S)
        gg = h.filter(ImageFilter.GaussianBlur(14 * S))
        out.alpha_composite(gg)
        out.alpha_composite(h)
    out = out.resize((W, H), Image.LANCZOS)
    if alpha < 1:
        a = out.split()[3].point(lambda v: int(v * alpha))
        out.putalpha(a)
    return out


# ───── vídeo ─────
class Video:
    def __init__(self, nar, reto=None):
        path = reto or os.environ["RETO"]
        self.R = json.load(open(path if os.path.isabs(path) else os.path.join(HERE, path), encoding="utf-8"))
        self.tipo = self.R["tipo"]
        usar_tema(self.R.get("tema"))
        self.Q = self.R["preguntas"]
        self.L = {l["key"]: l for l in nar["lines"]}
        self.duration = self.L["outro"]["end"] + (0.7 if self.tipo == "niveles" else 1.3)   # cierre corto: bucle
        self.scenes = [(0.0, "gancho")] + [(self.L[f"q{i}"]["start"] - 0.1, f"q{i}") for i in range(1, len(self.Q) + 1)] + [(self.L["outro"]["start"] - 0.1, "outro")]
        self._cache = {}
        self.full_pr = fit(PEN, (115, 500, 965, 1140))
        self.big_pr = fit(PEN, (60, 560, 1020, 1250))   # ~20 % más grande (el mapa puede rozar los bordes; los textos no)

    # tiempos de cada pregunta: aparece con su línea q, cuenta atrás tras la voz, revela con la línea a
    def tramos(self, i):
        q, a = self.L[f"q{i}"], self.L[f"a{i}"]
        return q["start"], q["end"], a["start"], a["end"]

    def actual(self, t):
        cur = 0
        for i in range(1, len(self.Q) + 1):
            if t >= self.L[f"q{i}"]["start"] - 0.1:
                cur = i
        return cur

    # audio
    def music_plan(self):
        p = [(0, 0.55)]
        for i in range(1, len(self.Q) + 1):
            qs, qe, ar, ae = self.tramos(i)
            p += [(qs, 0.5), (qe, 0.75), (ar - 0.05, 0.9), (ar + 0.4, 0.45)]
        return p + [(self.duration, 0.35)]

    def sfx_events(self):
        ev = [(0.05, "boom", 0.5)]
        for i in range(1, len(self.Q) + 1):
            qs, qe, ar, ae = self.tramos(i)
            ev.append((max(0.0, qs - 0.12), "whoosh", 0.35))
            k = qe + 0.5
            while k < ar - 0.3:  # tic suave cada segundo de la cuenta atrás; los dos últimos con pitido
                ev.append((k, "tick", 0.55))
                if ar - k <= 2.2:
                    ev.append((k, "beep", 0.12))
                k += 1.0
            ev += [(ar - 0.08, "shimmer", 0.45), (ar, "pop", 0.6), (ar + 0.02, "boom", 0.25 if i < len(self.Q) else 0.5)]
            ev.append((qs - 0.05, "riser", 0.18))
            if self.tipo == "niveles" and i > 1:   # cambio de nivel con impacto; el extremo con retumbo
                ev += [(qs - 0.1, "whoosh", 0.5), (qs + 0.12, "boom", 0.35)]
                if i == len(self.Q):
                    ev.append((qs, "rumble", 0.35))
            if self.tipo == "niveles":
                ev.append((ar + 0.25, "shimmer", 0.3))
        ev.append((self.L["outro"]["start"] - 0.1, "riser", 0.3))
        return ev

    # fotograma
    def frame(self, t):
        im = fondo(t)
        d = ImageDraw.Draw(im)
        d.text((540, 298), "N I V E L   O C U L T O", font=font("Bold", 26), fill=(200, 205, 255), anchor="mm")
        i = self.actual(t)
        if i == 0:  # gancho (0-2 s): titular grande + adelanto de la primera pregunta
            self.preview(im, t)
            yb = titular(im, self.R["gancho"], -0.45, t, y=378, sz=68)
            chip(im, 540, yb + 25, self.R["sub"], bg=YEL, fg=INK, sz=32, a=min(1, max(0, (t + 0.1) / 0.3)))
        elif t < self.L["outro"]["start"] - 0.1:
            getattr(self, "f_" + self.tipo)(im, i, t)
            qs, qe, ar, ae = self.tramos(i)
            marcador(im, i - 1, len(self.Q), 1388, ar, t)
        else:
            self.outro(im, t)
        return self.camara(im, t).convert("RGB")

    def camara_params(self, t):
        """(zoom, desplazamiento vertical) de la cámara en t: zoom lento que avanza durante cada pregunta y vuelve en
        el revelado, más un leve balanceo (como mucho un 4 %)."""
        i = self.actual(t)
        if i == 0 or t >= self.L["outro"]["start"] - 0.1:
            return 1.0 + 0.02 * min(1.0, max(0.0, t) / 2.0), 0.0
        qs, qe, ar, ae = self.tramos(i)
        if t < ar:
            z = 1.0 + 0.04 * ease((t - qs) / max(0.5, ar - qs))
        else:
            z = 1.04 - 0.04 * ease((t - ar) / 0.6)
        return z, 6 * math.sin(t * 1.1)

    def a_pantalla(self, box, t):
        """Caja dibujada en el lienzo → caja que se ve en pantalla tras la cámara (para la zona segura)."""
        z, dy = self.camara_params(t)
        x0, y0 = (W - W / z) / 2, (H - H / z) / 2 + dy
        return ((box[0] - x0) * z, (box[1] - y0) * z, (box[2] - x0) * z, (box[3] - y0) * z)

    def camara(self, im, t):
        """Movimiento continuo (evita planos congelados en la cuenta atrás)."""
        z, dy = self.camara_params(t)
        if z <= 1.0005 and abs(dy) < 0.5:
            return im
        w, h = W / z, H / z
        x0, y0 = (W - w) / 2, (H - h) / 2 + dy
        return im.transform((W, H), Image.EXTENT, (x0, y0, x0 + w, y0 + h), Image.BICUBIC)

    def preview(self, im, t):
        u = ease((t + 0.3) / 0.6)
        if self.tipo == "silueta":
            pr = fit([self.Q[0]["provincia"]], (240, 640, 840, 1240))
            im.alpha_composite(self.cached(("sil", self.Q[0]["provincia"]), lambda: capa_mapa([self.Q[0]["provincia"]], pr, sil=True, sombra=False)), (0, int((1 - u) * 60)))
        elif self.tipo == "niveles":
            im.alpha_composite(self.cached(("big",), lambda: capa_mapa(PEN, self.big_pr)), (0, int((1 - u) * 40)))
        else:
            im.alpha_composite(self.cached(("full",), lambda: capa_mapa(PEN, self.full_pr)), (0, 90 + int((1 - u) * 60)))

    def cached(self, k, fn):
        if k not in self._cache:
            self._cache[k] = fn()
        return self._cache[k]

    # ── formato 1: silueta ──
    def f_silueta(self, im, i, t):
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        n = q["provincia"]
        titular(im, f"NIVEL {i} · ¿QUÉ PROVINCIA ES?", qs, t, y=405, sz=54)   # bajo la marca (y=298)
        p_sil = fit([n], (220, 500, 860, 1080))
        p_map = self.full_pr
        if t < ar:
            u = back((t - qs) / 0.5)
            sc = 0.6 + 0.4 * u
            lay = self.cached(("sil", n), lambda: capa_mapa([n], p_sil, sil=True, sombra=False))
            if sc < 0.999:
                w2, h2 = int(W * sc), int(H * sc)
                lay = lay.resize((w2, h2), Image.BILINEAR)
                cx, cy = 540, 900
                im.alpha_composite(lay, (int(cx - cx * sc), int(cy - cy * sc)))
            else:
                im.alpha_composite(lay)
            if q.get("pista") and t >= qe + (q["tiempo"] * 0.5):
                chip(im, 540, 1135, "PISTA: " + q["pista"].upper(), bg=(40, 38, 104), fg=WHITE, sz=30,
                     a=min(1, (t - qe - q["tiempo"] * 0.5) / 0.3))
            temporizador(im, 540, 1255, qe, ar - qe, t)
        else:  # revelado: el mapa aparece y la silueta vuela a su sitio, en amarillo
            u = ease((t - ar) / 0.9)
            im.alpha_composite(self.cached(("full_dim",), lambda: capa_mapa(PEN, p_map, alpha=1.0)).copy() if u >= 1 else
                               _fade(self.cached(("full_dim",), lambda: capa_mapa(PEN, p_map)), u))
            pr = lerp_pr(p_sil, p_map, u)
            im.alpha_composite(capa_mapa([n], pr, hl=[n], fill=YEL, borde=YEL, sombra=False))
            chip(im, 540, 1250, q["respuesta"].upper(), sz=56, sc=back((t - ar - 0.25) / 0.4), a=min(1, max(0, (t - ar - 0.2) / 0.2)))

    # ── formato 2: duelo de comunidades (misma escala para las dos) ──
    def f_duelo(self, im, i, t):
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        titular(im, q["pregunta"], qs, t, y=405, sz=52)
        A, B = q["a"], q["b"]
        boxA, boxB = (115, 590, 520, 970), (560, 590, 965, 970)   # bajo el título (que va bajo la marca)
        kA, kB = fit(A["provincias"], boxA)[2], fit(B["provincias"], boxB)[2]
        k = min(kA, kB)  # escala común: tamaños comparables de verdad
        prA, prB = fit(A["provincias"], boxA, k), fit(B["provincias"], boxB, k)
        u = back((t - qs) / 0.5)
        rev = t >= ar
        win = q["ganador"]
        for side, (C, pr, col, x) in enumerate(((A, prA, BLUE, 320), (B, prB, RED, 740))):
            dim = rev and ((win == "a") != (side == 0))
            key = ("duelo", i, side, dim)
            lay = self.cached(key, lambda C=C, pr=pr, col=col, dim=dim: capa_mapa(
                C["provincias"], pr, fill=tuple(int(c * (0.3 if dim else 0.6)) for c in col), borde=(90, 90, 130) if dim else col,
                hl=None if dim or not rev else C["provincias"], hl_col=col))
            dx = int((1 - min(1, u)) * (-200 if side == 0 else 200))
            im.alpha_composite(lay, (dx, 0))
            chip(im, x, 545, C["nombre"].upper(), bg=(70, 70, 110) if dim else col, fg=WHITE, sz=28, a=min(1, max(0, u)))
        if not rev:
            glow_text(im, (540, 780), "VS", font("Black", max(8, 120 * max(0.2, min(1.2, u)))), col=YEL, glow=(255, 80, 140), r=20)
            temporizador(im, 540, 1170, qe, ar - qe, t)
        else:  # barras con los datos verificados
            g = ease((t - ar) / 0.8)
            va, vb = q["a"]["valor"], q["b"]["valor"]
            m = max(va, vb)
            for side, (v, col, x, txt) in enumerate(((va, BLUE, 320, q["a"]["texto"]), (vb, RED, 740, q["b"]["texto"]))):
                dim = (win == "a") != (side == 0)
                h = 150 * v / m * g
                ImageDraw.Draw(im).rounded_rectangle([x - 90, 1300 - h, x + 90, 1300], 22, fill=(80, 80, 120) if dim else col)
                glow_text(im, (x, 1300 - h - 34), txt, font("Black", 36), glow=(col if not dim else (80, 80, 120)), r=8, a=g)
            if t >= ar + 0.6:
                chip(im, 540, 780, ("GANA " + (A if win == "a" else B)["nombre"]).upper(), sz=40, sc=back((t - ar - 0.6) / 0.4))

    # ── formato 3: preguntas por niveles ──
    def zoom_pr(self, n, z):
        """Proyección del mapa ampliada z veces hacia la provincia n (centro de la zona segura del mapa)."""
        ox, oy, k = self.big_pr
        x0, y0, x1, y1 = bbox([n])
        cx, cy = ox + (x0 + x1) / 2 * k, oy + (y0 + y1) / 2 * k
        tx, ty = 540 + (cx - 540) * 0.35, 900 + (cy - 900) * 0.35   # la provincia se acerca al centro sin salirse
        return (tx - (cx - ox) * z, ty - (cy - oy) * z, k * z)

    NIV = [("FÁCIL", GREEN), ("NORMAL", (130, 215, 120)), ("DIFÍCIL", YEL), ("EXPERTO", (255, 140, 60)), ("EXTREMO", RED)]

    def nivel(self, i):
        return self.NIV[min(i, len(self.NIV)) - 1] if i < len(self.Q) else self.NIV[-1]

    def vecinas(self, n):
        x0, y0, x1, y1 = bbox([n])
        mx, my = (x1 - x0) * 0.45, (y1 - y0) * 0.45
        out = []
        for m in PEN:
            a0, b0, a1, b1 = bbox([m])
            if a1 >= x0 - mx and a0 <= x1 + mx and b1 >= y0 - my and b0 <= y1 + my:
                out.append(m)
        return out

    def f_niveles(self, im, i, t):
        """v3: cada nivel con una vista distinta (mapa, silueta, región, pregunta, comparación), panel grande con la
        pregunta, transición de nivel, partículas, revelado con destello y dato curioso en el panel."""
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        nombre, col = self.nivel(i)
        rev = t >= ar
        n = q.get("provincia")
        vista = q.get("vista") or ("mapa" if q.get("mostrar", True) else "pregunta")
        extremo = i == len(self.Q)
        if extremo:   # ambiente de nivel extremo: halo rojo que late
            a = int(60 + 40 * math.sin(t * 5))
            v = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(v).rectangle([0, 0, W, H], outline=(255, 40, 60, a), width=120)
            im.alpha_composite(v.filter(ImageFilter.GaussianBlur(60)))
        particulas(im, t, col)
        if vista == "silueta":
            self.v_silueta(im, q, n, qs, ar, t)
        elif vista == "region":
            box = (110, 640, 970, 1220)
            vec = self.vecinas(n)
            pr = fit(vec, box)
            u = ease((t - qs) / 0.6)
            im.alpha_composite(_fade(self.cached(("reg", n), lambda: capa_mapa(vec, pr)), u))
            hl_a = 1.0 if rev else 0.5 + 0.5 * math.sin((t - qs) * 4) ** 2
            c = YEL if rev else col
            im.alpha_composite(capa_mapa([n], pr, hl=[n], hl_col=c, hl_a=hl_a, sombra=False, fill=c, borde=c))
        elif vista == "comparar":
            self.v_comparar(im, q, qs, ar, t)
        else:   # mapa (provincia iluminada) o pregunta (mapa en penumbra con «?»; la respuesta aparece al revelar)
            mostrar = vista == "mapa"
            z = 1.0 + 0.22 * ease((t - qs) / 1.2) + (0.08 * ease((t - ar) / 0.5) if rev else 0)
            if n and (mostrar or rev):
                pr = self.zoom_pr(n, z if mostrar else 1.0 + 0.3 * ease((t - ar) / 0.6))
            else:
                ox, oy, k = self.big_pr
                zz = 1.0 + 0.06 * ease((t - qs) / 3)
                pr = (540 - (540 - ox) * zz, 890 - (890 - oy) * zz, k * zz)
            im.alpha_composite(capa_mapa(PEN, pr, alpha=1.0 if (mostrar or rev) else 0.45))
            if n and (mostrar or rev):
                c = YEL if rev else col
                hl_a = 1.0 if rev else 0.55 + 0.45 * math.sin((t - qs) * 4) ** 2
                im.alpha_composite(capa_mapa([n], pr, hl=[n], hl_col=c, hl_a=hl_a, sombra=False, fill=c, borde=c))
            if not rev and not mostrar:
                s = 1 + 0.08 * math.sin((t - qs) * 5)
                glow_text(im, (540, 930), "?", font("Black", int(300 * s)), col=WHITE, glow=col, r=30, a=ease((t - qs) / 0.4))
        if rev:
            destello(im, t - ar)
            confeti(im, t - ar)
        # cabecera: nivel + panel con la pregunta (o el dato curioso tras el revelado)
        chip(im, 540, 352, f"NIVEL {i} · {nombre}", bg=col, sz=40, sc=back((t - qs) / 0.35))
        dato = q.get("dato")
        if rev and dato and t >= ar + 0.5:
            panel(im, "¿SABÍAS QUE…?", dato, YEL, a=ease((t - ar - 0.5) / 0.3), sz=48)
        else:
            panel(im, None, q["pregunta"], col, a=ease((t - qs - 0.05) / 0.3), sz=60 if len(q["pregunta"]) < 40 else 54)
        if not rev:
            temporizador(im, 540, 1300, qe, ar - qe, t)
        else:
            chip(im, 540, 1300, q["respuesta"].upper(), sz=62, sc=back((t - ar) / 0.35))
            if t >= ar + 0.25 and t < ar + 1.3:   # «NIVEL SUPERADO» breve
                u = (t - ar - 0.25) / 1.05
                glow_text(im, (540, 1218), "NIVEL SUPERADO" if not extremo else "¡NIVEL EXTREMO SUPERADO!",
                          font("Black", 40), col=GREEN, glow=GREEN, r=10, a=min(1, u * 4, (1 - u) * 3))
        transicion(im, i, nombre, col, t - (qs - 0.1))

    def v_silueta(self, im, q, n, qs, ar, t):
        p_sil = fit([n], (200, 640, 880, 1200))
        if t < ar:
            u = back((t - qs) / 0.5)
            lay = self.cached(("sil", n), lambda: capa_mapa([n], p_sil, sil=True, sombra=False))
            sc = 0.6 + 0.4 * u
            if sc < 0.999:
                lay = lay.resize((int(W * sc), int(H * sc)), Image.BILINEAR)
                im.alpha_composite(lay, (int(540 - 540 * sc), int(920 - 920 * sc)))
            else:
                im.alpha_composite(lay)
        else:   # la silueta vuela a su sitio en el mapa
            u = ease((t - ar) / 0.9)
            im.alpha_composite(_fade(self.cached(("big",), lambda: capa_mapa(PEN, self.big_pr)), u))
            im.alpha_composite(capa_mapa([n], lerp_pr(p_sil, self.big_pr, u), hl=[n], fill=YEL, borde=YEL, sombra=False))

    def v_comparar(self, im, q, qs, ar, t):
        """Dos provincias a la MISMA escala (A a la izquierda, B a la derecha); al revelar, la ganadora en amarillo."""
        A, B = q["opciones"]
        boxA, boxB = (110, 640, 525, 1100), (555, 640, 970, 1100)
        k = min(fit([A], boxA)[2], fit([B], boxB)[2])
        prA, prB = fit([A], boxA, k), fit([B], boxB, k)
        rev = t >= ar
        u = back((t - qs) / 0.5)
        for side, (m, pr, x) in enumerate(((A, prA, 330), (B, prB, 730))):
            win = m == q["provincia"]
            c = YEL if rev and win else ((70, 70, 110) if rev else (CYAN if side == 0 else (255, 150, 200)))
            lay = self.cached(("cmp", m, rev, win), lambda m=m, pr=pr, c=c: capa_mapa([m], pr, fill=tuple(int(v * 0.55) for v in c), borde=c,
                                                                                     hl=[m] if rev and win else None, hl_col=YEL))
            im.alpha_composite(lay, (int((1 - min(1, u)) * (-220 if side == 0 else 220)), 0))
            chip(im, x, 1140, m.upper(), bg=c, fg=INK if c != (70, 70, 110) else WHITE, sz=27, a=min(1, max(0, u)))
        if not rev:
            glow_text(im, (540, 900), "VS", font("Black", max(8, int(110 * max(0.2, min(1.2, u))))), col=YEL, glow=(255, 80, 140), r=18)

    def outro(self, im, t):
        o = self.L["outro"]["start"] - 0.1
        if self.tipo == "niveles":   # bucle: el final se parece al primer fotograma
            im.alpha_composite(self.cached(("big",), lambda: capa_mapa(PEN, self.big_pr)))
        else:
            im.alpha_composite(_fade(self.cached(("full",), lambda: capa_mapa(PEN, self.full_pr)), 0.3), (0, 220))
        yb = titular(im, self.R["cierre"], o, t, y=470, sz=66)
        chip(im, 540, yb + 40, self.R["cierre_sub"], bg=YEL, fg=INK, sz=36, a=min(1, max(0, (t - o - 0.4) / 0.3)))


def panel(im, titulo, txt, col, a=1.0, sz=60):
    """Panel grande y legible bajo el nivel (y 370-620): texto blanco con contorno sobre fondo oscuro con borde de color."""
    if a <= 0:
        return
    d = ImageDraw.Draw(im)
    f = font("Black", sz)
    lines = wrap(d, txt.upper(), f, 740)
    while len(lines) > 3 and sz > 36:
        sz -= 4
        f = font("Black", sz)
        lines = wrap(d, txt.upper(), f, 740)
    th = 40 if titulo else 0
    hgt = th + len(lines) * (sz + 8) + 40
    y0 = 402
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lay)
    dl.rounded_rectangle([135, y0, 945, y0 + hgt], 34, fill=(12, 10, 40, int(225 * a)), outline=col + (int(255 * a),), width=5)
    if titulo:
        dl.text((540, y0 + 34), titulo, font=font("Black", 30), fill=col + (int(255 * a),), anchor="mm")
    for k, ln in enumerate(lines):
        dl.text((540, y0 + 20 + th + k * (sz + 8) + sz / 2), ln, font=f, fill=(255, 255, 255, int(255 * a)), anchor="mm",
                stroke_width=2, stroke_fill=INK + (int(255 * a),))
    im.alpha_composite(lay)


_RNG = np.random.default_rng(7)
_PX, _PY, _PV, _PS = _RNG.uniform(0, W, 46), _RNG.uniform(0, H, 46), _RNG.uniform(20, 70, 46), _RNG.uniform(2, 5, 46)
_CA, _CV, _CC = _RNG.uniform(0, 2 * math.pi, 70), _RNG.uniform(500, 1400, 70), _RNG.integers(0, 4, 70)


def particulas(im, t, col):
    with exento():
        _particulas(im, t, col)


def _particulas(im, t, col):
    """Motas de luz que suben despacio (sensación de videojuego, sin distraer)."""
    d = ImageDraw.Draw(im)
    for x, y, v, s in zip(_PX, _PY, _PV, _PS):
        yy = (y - v * t) % H
        a = int(90 + 60 * math.sin(t * 2 + x))
        d.ellipse([x - s, yy - s, x + s, yy + s], fill=col + (a,))


def confeti(im, dt):
    with exento():
        _confeti(im, dt)


def _confeti(im, dt):
    """Estallido al acertar: confeti que sale del centro y cae."""
    if dt > 1.2:
        return
    d = ImageDraw.Draw(im)
    cols = (YEL, GREEN, CYAN, (255, 120, 200))
    for ang, v, c in zip(_CA, _CV, _CC):
        x = 540 + math.cos(ang) * v * dt
        y = 900 + math.sin(ang) * v * dt + 900 * dt * dt
        s = 9 * (1 - dt / 1.2) + 2
        d.rectangle([x - s, y - s / 2, x + s, y + s / 2], fill=cols[c] + (int(255 * (1 - dt / 1.2)),))


def transicion(im, i, nombre, col, dt):
    """Cambio de nivel (0,55 s): barrido diagonal del color del nivel con «NIVEL N» enorme."""
    if dt < 0 or dt > 0.55 or i == 1:
        return
    u = dt / 0.55
    x = -1400 + 3200 * ease(u)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    with exento():
        d.polygon([(x, 0), (x + 900, 0), (x + 500, H), (x - 400, H)], fill=col + (235,))
        d.polygon([(x + 920, 0), (x + 980, 0), (x + 580, H), (x + 520, H)], fill=(255, 255, 255, 200))
    im.alpha_composite(lay)
    a = min(1, u * 5, (1 - u) * 4)
    glow_text(im, (540, 860), f"NIVEL {i}", font("Black", 150), col=WHITE, glow=col, r=24, a=a)
    glow_text(im, (540, 1000), nombre, font("Black", 70), col=INK if col != RED else WHITE, glow=WHITE, r=10, a=a)


def destello(im, dt):
    with exento():
        _destello(im, dt)


def _destello(im, dt):
    """Revelado con impacto: destello blanco breve y un anillo de luz que se expande."""
    if dt < 0.35:
        a = int(120 * (1 - dt / 0.35))
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, a)))
    if dt < 0.7:
        r = 80 + 900 * ease(dt / 0.7)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(lay).ellipse([540 - r, 880 - r, 540 + r, 880 + r], outline=YEL + (int(200 * (1 - dt / 0.7)),), width=14)
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4)))


def _fade(lay, a):
    out = lay.copy()
    out.putalpha(lay.split()[3].point(lambda v: int(v * max(0.0, min(1.0, a)))))
    return out


VIDEO = Video

SERIES = {"niveles": ("RETO POR NIVELES", RED), "silueta": ("ADIVINA LA SILUETA", CYAN), "duelo": ("DUELO DE COMUNIDADES", BLUE)}


def portada(reto, out):
    """Portada reconocible por serie: banda con el nombre de la serie, titular enorme y el motivo de la serie."""
    tipo = reto["tipo"]
    serie, col = SERIES.get(tipo, ("NIVEL OCULTO", YEL))
    usar_tema(reto.get("tema"))
    im = fondo(0.0)
    pr = fit(PEN, (60, 760, 1020, 1400))
    if tipo == "silueta":
        n = reto["preguntas"][0]["provincia"]
        im.alpha_composite(capa_mapa([n], fit([n], (240, 780, 840, 1360)), sil=True, sombra=False))
        glow_text(im, (540, 1060), "?", font("Black", 260), glow=CYAN, r=30)
    elif tipo == "duelo":
        q = reto["preguntas"][0]
        im.alpha_composite(capa_mapa(q["a"]["provincias"], fit(q["a"]["provincias"], (90, 820, 520, 1300)), fill=(30, 60, 140), borde=BLUE))
        im.alpha_composite(capa_mapa(q["b"]["provincias"], fit(q["b"]["provincias"], (560, 820, 990, 1300)), fill=(140, 40, 50), borde=RED))
        glow_text(im, (540, 1060), "VS", font("Black", 160), col=YEL, glow=(255, 80, 140), r=22)
    else:   # escalera de niveles sobre el mapa
        im.alpha_composite(capa_mapa(PEN, pr, alpha=0.55))
        for k, (nom, c) in enumerate(Video.NIV):
            y = 1330 - k * 118
            w = 470 + k * 70
            chip(im, 540, y, f"{k + 1} · {nom}", bg=c, fg=INK if c != RED else WHITE, sz=40 + k * 3)
            if k == 4:
                glow_text(im, (540 + w / 2 + 40, y), "?", font("Black", 90), glow=RED, r=16)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 280, W, 372], fill=col)
    d.text((540, 326), serie, font=font("Black", 50), fill=INK if col != RED and col != BLUE else WHITE, anchor="mm")
    titular(im, reto.get("titulo_portada", reto["gancho"]), -1, 0, y=470, sz=88)
    d.text((540, 1500), "N I V E L   O C U L T O", font=font("Bold", 30), fill=(200, 205, 255), anchor="mm")
    im.convert("RGB").save(out, quality=93)



def guion(reto):
    """Guion para la voz: gancho corto, pregunta, pausa = tiempo para responder (mín. 5 s), respuesta y cierre."""
    g, p = [["gancho", reto["voz_gancho"]]], {"gancho": 0.05 if reto.get("tipo") == "niveles" else 0.1}
    for i, q in enumerate(reto["preguntas"], 1):
        g += [[f"q{i}", q["voz_q"]], [f"a{i}", q["voz_a"]]]
        p[f"q{i}"] = max(3.0, float(q["tiempo"]))
        p[f"a{i}"] = float(q.get("pausa_a", 0.55))
    g.append(["outro", reto["voz_cierre"]])
    p["outro"] = 0.0
    return {"guion": g, "pausas": p}


_V = None


def _init(nar):
    global _V
    _V = Video(nar)


def _render(args):
    k, out = args
    _V.frame(k / FPS).save(os.path.join(out, f"f{k:05d}.jpg"), quality=92)
    return k


import retos_nuevos  # noqa: E402  formatos en prueba (14-12): solo añaden f_falta y f_ordenar
retos_nuevos.instalar(sys.modules[__name__])

if __name__ == "__main__":
    if sys.argv[1] == "portada":
        portada(json.load(open(sys.argv[2], encoding="utf-8")), sys.argv[3])
        sys.exit()
    if sys.argv[1] == "guion":
        r = json.load(open(sys.argv[2], encoding="utf-8"))
        json.dump(guion(r), open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        sys.exit()
    voz, out = sys.argv[2], sys.argv[3]
    nar = json.load(open(os.path.join(voz, "narracion.json"), encoding="utf-8"))
    v = Video(nar)
    os.makedirs(out, exist_ok=True)
    only = [float(x) for x in os.environ.get("SOLO", "").split(",") if x]
    if only:
        for ts in only:
            v.frame(ts).save(os.path.join(out, f"t{ts:05.1f}.jpg"), quality=90)
        sys.exit()
    n = int(v.duration * FPS)
    with Pool(4, _init, (nar,)) as p:
        for k in p.imap_unordered(_render, [(k, out) for k in range(n)], chunksize=8):
            if k % 300 == 0:
                print("frame", k, "/", n, flush=True)
    print("frames listos", n)
