"""NIVEL OCULTO · ¿Y si Abascal fuera investido presidente? Así sería el proceso (HIPÓTESIS explicativa, neutral).

No recrea una investidura falsa: explica el procedimiento real y cita el programa electoral real. Rótulo
«HIPÓTESIS · NO HA OCURRIDO» visible durante todo el vídeo. Sin imágenes de personas reales (silueta genérica).

Fuentes: Constitución art. 99 (el Rey consulta y propone candidato; mayoría absoluta, 176 de 350, en la 1.ª votación;
mayoría simple 48 h después; dos meses sin investidura → elecciones), art. 62.d y 100 (nombramiento por el Rey), y la
práctica de la promesa del cargo en el Palacio de la Zarzuela; resultados del 29-11-2026 (Ministerio del Interior):
PP 132 escaños, PSOE 116, Vox 52, resto 50; PP y Vox negocian la investidura de Feijóo (prensa, diciembre de 2026);
programa electoral de Vox 2026 «Es sentido común» (115 medidas): derogar la Ley de Vivienda, bajada general de
impuestos, prohibir las regularizaciones masivas de inmigrantes.
"""
from __future__ import annotations

import math

from caso_base import CARD, GOLD, INK, Caso, back_out, clamp, ease_out, main, mix, smooth  # noqa: F401
from motor import H, W, WHITE

MOOD, BPM = "epico", 96
PP, PSOE, VOX, OTROS = (40, 120, 210), (225, 45, 55), (100, 185, 70), (150, 150, 165)
ACC = (255, 196, 40)
OFF = (44, 50, 86)
SI, NO = (90, 205, 120), (225, 80, 80)


def seats(n=350, rows=12):
    radii = [170 + i * 20 for i in range(rows)]
    tot = sum(radii)
    per = [round(n * r / tot) for r in radii]
    per[-1] += n - sum(per)
    pts = [(math.pi * (1 - j / max(1, k - 1)), r) for r, k in zip(radii, per) for j in range(k)]
    pts.sort(key=lambda p: (-p[0], p[1]))
    return pts


class VIDEO(Caso):
    NAME = "abascal_hipotesis"
    FIN = ("¿QUÉ CAMBIARÍA", "EN ESPAÑA?")
    CARDS = {"rey": ("EL PROCESO", "1"), "votos": ("LA VOTACIÓN", "2"), "programa": ("SU PROGRAMA", "3"), "moncloa": ("LA MONCLOA", "4")}
    KEYWORDS = {"abascal", "presidente", "hipótesis", "pp", "veintinueve", "ciento", "treinta", "dos", "feijóo", "vox", "rey", "candidato",
                "congreso", "setenta", "seis", "cincuenta", "ochenta", "cuatro", "síes", "noes", "vivienda", "impuestos", "regularizaciones",
                "masivas", "zarzuela", "moncloa", "españa", "comentarios", "investido", "programa"}

    def cast(self):
        self.host = None
        self.pts = seats()
        self.cx, self.cy = 540, 1010

    def hud_items(self, t):
        n = 0 if t < self.w("votos", "pp") else 184
        return [("ESCENARIO", "HIPÓTESIS", (255, 110, 110)), ("MAYORÍA ABSOLUTA", "176", ACC), ("VOX + PP", str(n) if n else "—", (120, 220, 255))]

    def build_scenes(self):
        st = self.start
        return [(0.0, "gancho"), (st("realidad") - 0.1, "realidad"), (st("rey") - 0.1, "rey"), (st("votos") - 0.1, "votos"),
                (st("segunda") - 0.1, "segunda"), (st("programa") - 0.1, "programa"), (st("moncloa") - 0.1, "moncloa"), (st("cta") - 0.1, "fin")]

    # ───── plató y piezas ─────
    def studio(self, img, d, t, tint=(26, 20, 56)):
        self.bg_flat(img, (10, 14, 36), tint)
        for i in range(9):  # focos
            x = 60 + i * 120
            sw = 140 * math.sin(t * 0.4 + i)
            self.poly(d, [(x - 20, 0), (x + 20, 0), (x + sw, 1300), (x - sw - 60, 1300)], mix((10, 14, 36), (60, 60, 120), 0.25), 0)

    def hemicycle(self, d, col_fn, r=7.5):
        for i, (a, rr) in enumerate(self.pts):
            self.E(d, self.cx + math.cos(a) * rr, self.cy - math.sin(a) * rr, r, col_fn(i))

    def silhouette(self, d, x, y, s=1.0, col=(16, 18, 34)):
        """Silueta genérica (no representa a nadie): cabeza y hombros tras un atril."""
        self.oell(d, x, y - 210 * s, 62 * s, 74 * s, col, 0)
        self.poly(d, [(x - 150 * s, y + 40 * s), (x - 120 * s, y - 110 * s), (x - 40 * s, y - 140 * s), (x + 40 * s, y - 140 * s),
                      (x + 120 * s, y - 110 * s), (x + 150 * s, y + 40 * s)], col, 0)
        self.poly(d, [(x - 170 * s, y), (x + 170 * s, y), (x + 140 * s, y + 260 * s), (x - 140 * s, y + 260 * s)], (120, 90, 60), 6)
        self.box(d, x - 180 * s, y - 16 * s, x + 180 * s, y + 16 * s, (150, 115, 75), 5, 6)
        self.oell(d, x, y + 110 * s, 46 * s, 46 * s, ACC, 5)  # escudo genérico del atril

    def crown(self, d, x, y, s=1.0):
        pts = [(x - 110 * s, y + 50 * s), (x - 120 * s, y - 60 * s), (x - 60 * s, y), (x, y - 90 * s), (x + 60 * s, y),
               (x + 120 * s, y - 60 * s), (x + 110 * s, y + 50 * s)]
        self.poly(d, pts, GOLD, 6)
        for px, py in pts[1:6:2] + [pts[3]]:
            self.oell(d, px, py, 14 * s, 14 * s, (230, 60, 70), 4)
        self.box(d, x - 115 * s, y + 50 * s, x + 115 * s, y + 80 * s, mix(GOLD, (0, 0, 0), 0.15), 5, 6)

    def bar176(self, img, d, y, k, total, col=ACC):
        self.box(d, 120, y, 860, y + 70, OFF, 5, 20)
        if k > 0.01:
            self.box(d, 120, y, 120 + 740 * total / 350 * k, y + 70, col, 0, 20)
        xm = 120 + 740 * 176 / 350
        self.box(d, xm - 4, y - 30, xm + 4, y + 100, WHITE, 3, 2)

    def palace(self, d, x, y, s=1.0, lights=0.0):
        """Edificio palaciego genérico (fachada de ladrillo y columnas)."""
        self.box(d, x - 330 * s, y - 220 * s, x + 330 * s, y, (176, 92, 70), 6, 6)
        self.poly(d, [(x - 360 * s, y - 220 * s), (x, y - 300 * s), (x + 360 * s, y - 220 * s)], (120, 110, 120), 6)
        self.box(d, x - 130 * s, y - 220 * s, x + 130 * s, y, (226, 220, 206), 6, 0)
        for i in range(5):
            cx = x - 104 * s + i * 52 * s
            self.box(d, cx - 10 * s, y - 200 * s, cx + 10 * s, y - 10 * s, (250, 248, 240), 3, 3)
        for side in (-1, 1):
            for j in range(3):
                wx = x + side * (190 + j * 50) * s
                self.box(d, wx - 16 * s, y - 170 * s, wx + 16 * s, y - 110 * s, mix((60, 80, 110), (255, 220, 120), lights), 3, 3)
                self.box(d, wx - 16 * s, y - 80 * s, wx + 16 * s, y - 20 * s, mix((60, 80, 110), (255, 220, 120), lights), 3, 3)
        self.box(d, x - 46 * s, y - 120 * s, x + 46 * s, y, (90, 60, 40), 4, 6)

    # ───── escenas ─────
    def s_gancho(self, img, d, t, lt, u):
        self.studio(img, d, t, (60, 18, 30))
        self.glow(img, 540, 900, 380, ACC, 90 + 40 * math.sin(t * 3))
        k = back_out((lt + 0.25) / 0.45)
        if k > 0.02:
            self.silhouette(d, 540, 900 + (1 - k) * 400, 1.0)
            self.ot(img, 540, 690 + (1 - k) * 400, "?", 120, ACC, 8, safe=False)
        self.stamp(img, 540, 590, "¿Y SI…?", 130, t, -0.2, ACC, -4)
        kp = back_out((t - self.w("gancho", "presidente")) / 0.35)
        self.label(img, d, 540, 1300, "ABASCAL, PRESIDENTE", 60, kp, CARD, WHITE)
        self.stamp(img, 540, 1420, "HIPÓTESIS", 54, t, self.w("gancho", "hipótesis"), (255, 110, 110), 6)

    def s_realidad(self, img, d, t, lt, u):
        self.studio(img, d, t)
        res = [(PSOE, 116), (OTROS, 50), (VOX, 52), (PP, 132)]
        cols = [c for c, n in res for _ in range(n)]
        k = ease_out(clamp(lt / 1.4))
        hp = smooth(self.w("realidad", "ciento") - 0.1, self.w("realidad", "ciento") + 0.4, t)
        hv = smooth(self.w("realidad", "vox") - 0.1, self.w("realidad", "vox") + 0.4, t)

        def col(i):
            c = cols[i] if i < 350 * k else OFF
            if c == PP:
                return c
            if c == VOX:
                return mix(c, OFF, 0.7 * hp * (1 - hv))
            return mix(c, OFF, 0.7 * hp)
        self.hemicycle(d, col)
        self.label(img, d, 540, 580, "LA REALIDAD HOY", 56, back_out(lt / 0.3), WHITE, INK)
        self.label(img, d, 540, 1030, "PP 132", 70, back_out((t - self.w("realidad", "ciento")) / 0.3), PP, WHITE)
        kv = back_out((t - self.w("realidad", "feijóo")) / 0.35)
        self.label(img, d, 540, 1340, "NEGOCIA CON VOX", 54, kv, VOX, INK)
        self.label(img, d, 540, 1440, "LA INVESTIDURA DE FEIJÓO", 46, kv, WHITE, INK)

    def s_rey(self, img, d, t, lt, u):
        self.studio(img, d, t)
        kc = back_out((lt - 0.2) / 0.4)
        if kc > 0.02:
            self.crown(d, 540, 640, 0.9 * kc)
        kp = smooth(self.w("rey", "partidos") - 0.3, self.w("rey", "partidos") + 0.3, t)
        for i, c in enumerate((PP, PSOE, VOX, OTROS, (200, 60, 150))):
            a = math.pi * (0.15 + 0.7 * i / 4)
            x, y = 540 - math.cos(a) * 340, 820 + math.sin(a) * 120
            if kp > 0.02:
                self.Ln(d, [(540, 720), (540 + (x - 540) * kp, 720 + (y - 720) * kp)], WHITE, 5)
                self.oell(d, x, y, 40 * kp, 40 * kp, c, 5)
        kcand = back_out((t - self.w("rey", "candidato")) / 0.35)
        self.label(img, d, 540, 1000, "PROPONE UN CANDIDATO", 54, kcand, ACC, INK)
        kg = back_out((t - self.w("rey", "congreso")) / 0.4)
        if kg > 0.02:
            self.box(d, 300, 1440 - 140 * kg, 780, 1440, (226, 220, 206), 6, 6)
            self.poly(d, [(280, 1440 - 140 * kg), (540, 1440 - 220 * kg), (800, 1440 - 140 * kg)], (200, 194, 180), 6)
            for i in range(6):
                cx = 340 + i * 80
                self.box(d, cx - 10, 1440 - 125 * kg, cx + 10, 1430, (250, 248, 240), 3, 3)
            self.ot(img, 540, 1385, "CONGRESO", 40, INK, 0)

    def s_votos(self, img, d, t, lt, u):
        self.studio(img, d, t)
        tv, tp = self.w("votos", "cincuenta"), self.w("votos", "pp")
        kv = clamp((t - tv + 0.1) / 0.8)
        kp = clamp((t - tp + 0.1) / 1.0)
        order = sorted(range(350), key=lambda i: -self.pts[i][0])  # de izquierda… se llena desde la derecha

        rank = {i: j for j, i in enumerate(order[::-1])}

        def col(i):
            j = rank[i]
            if j < 52 * kv:
                return VOX
            if 52 <= j < 52 + 132 * kp:
                return PP
            return OFF
        self.hemicycle(d, col)
        n = int(52 * kv + 132 * kp)
        self.ot(img, 540, 960, str(n) if n else "0", 120, VOX if kp < 0.05 else ACC, 8)
        self.ot(img, 540, 1060, "VOTOS A FAVOR", 40, WHITE, 6)
        k1 = smooth(self.start("votos"), self.start("votos") + 0.6, t)
        self.text(img, 540, 580, "1.ª VOTACIÓN: HACEN FALTA 176", 48, WHITE, alpha=k1)
        self.bar176(img, d, 1290, 1.0, n)
        self.ot(img, 120 + 740 * 176 / 350, 1400, "176", 44, WHITE, 6)
        if t > tp + 1.0:
            self.stamp(img, 540, 690, "184 > 176", 70, t, tp + 1.0, SI, -4)

    def s_segunda(self, img, d, t, lt, u):
        self.studio(img, d, t)
        self.label(img, d, 540, 590, "2.ª VOTACIÓN · 48 H DESPUÉS", 52, back_out(lt / 0.3), WHITE, INK)
        k = smooth(self.w("segunda", "basta") - 0.2, self.w("segunda", "noes") + 0.4, t)
        self.box(d, 160, 720, 160 + 600 * k, 840, SI, 6, 20)
        self.box(d, 160, 900, 160 + 470 * k, 1020, NO, 6, 20)
        if k > 0.05:
            self.ot(img, 160 + 600 * k + 70, 780, "SÍ", 64, SI, 6, safe=False)
            self.ot(img, 160 + 470 * k + 70, 960, "NO", 64, NO, 6, safe=False)
        self.stamp(img, 540, 1360, "MÁS SÍES QUE NOES", 66, t, self.w("segunda", "noes"), ACC, -3)

    def s_programa(self, img, d, t, lt, u):
        self.studio(img, d, t, (16, 40, 30))
        self.label(img, d, 540, 580, "PROGRAMA DE VOX 2026", 52, back_out(lt / 0.3), VOX, INK)
        items = (("derogar", "DEROGAR LA LEY DE VIVIENDA", "1"), ("impuestos", "BAJAR IMPUESTOS", "2"),
                 ("regularizaciones", "PROHIBIR REGULARIZACIONES MASIVAS", "3"))
        for j, (frag, txt, n) in enumerate(items):
            kk = back_out((t - self.w("programa", frag) + 0.05) / 0.35)
            if kk <= 0.02:
                continue
            y = 660 + j * 115
            x0 = 130 - (1 - kk) * 900
            self.box(d, x0, y, x0 + 820, y + 100, (250, 248, 236), 6, 22)
            self.oell(d, x0 + 70, y + 50, 36, 36, VOX, 5)
            self.ot(img, x0 + 70, y + 50, n, 46, WHITE, 5, safe=False)
            fs = 44 if len(txt) < 26 else 38
            self.ot(img, x0 + 130, y + 50, txt, fs, INK, 0, anchor="lm", safe=False)
        self.text(img, 540, 1330, "Fuente: programa electoral «Es sentido común»", 30, (210, 220, 230), alpha=clamp(lt / 0.6))

    def s_moncloa(self, img, d, t, lt, u):
        sky = smooth(0, 1, u)
        self.bg_flat(img, mix((120, 170, 230), (20, 26, 60), sky), mix((250, 210, 170), (60, 40, 80), sky))
        self.box(d, -10, 1180, W + 10, H + 20, (70, 110, 70), 0)
        for i, (frag, txt) in enumerate((("nombra", "REAL DECRETO"), ("zarzuela", "PROMESA · ZARZUELA"), ("moncloa", "LA MONCLOA"))):
            kk = back_out((t - self.w("moncloa", frag) + 0.05) / 0.3)
            on = t >= self.w("moncloa", frag)
            self.label(img, d, 540, 590 + i * 92, f"{i + 1}. {txt}", 46, kk, ACC if on and i == 2 else WHITE, INK)
        kb = back_out((t - self.w("moncloa", "moncloa") + 0.3) / 0.5)
        if kb > 0.02:
            self.palace(d, 540, 1180 + (1 - kb) * 300, 1.0, sky)
        kc = clamp((t - self.w("moncloa", "moncloa")) / 1.8)
        if kc > 0:  # coche oficial genérico que llega
            x = -200 + 640 * ease_out(kc)
            self.box(d, x - 110, 1300, x + 110, 1360, (20, 22, 30), 5, 18)
            self.box(d, x - 70, 1262, x + 60, 1305, (40, 44, 60), 5, 14)
            for wx in (x - 65, x + 65):
                self.oell(d, wx, 1365, 24, 24, (30, 30, 34), 4)

    def overlay(self, ov, d, t, name, lt, u):
        super().overlay(ov, d, t, name, lt, u)
        # rótulo fijo durante TODO el vídeo: es una hipótesis, no un hecho
        self.box(d, 300, 412, 780, 462, (200, 30, 40), 4, 25)
        self.ot(ov, 540, 437, "HIPÓTESIS · NO HA OCURRIDO", 32, WHITE, 3, safe=False)
        return True

    def sfx_events(self):
        st = self.start
        ev = [(0.0, "boom", 0.7), (0.15, "riser", 0.5), (self.w("gancho", "presidente"), "pop", 0.5), (self.w("gancho", "hipótesis"), "boom", 0.5)]
        ev += [(st(k) - 0.1, "whoosh", 0.6) for k in ("realidad", "rey", "votos", "segunda", "programa", "moncloa")]
        ev += [(self.w("realidad", "ciento"), "pop", 0.5), (self.w("rey", "candidato"), "pop", 0.5), (self.w("votos", "cincuenta"), "tick", 0.6),
               (self.w("votos", "pp"), "riser", 0.5), (self.w("votos", "pp") + 1.0, "boom", 0.6), (self.w("segunda", "noes"), "pop", 0.5)]
        ev += [(self.w("programa", f), "click", 0.6) for f in ("derogar", "impuestos", "regularizaciones")]
        ev += [(self.w("moncloa", "zarzuela"), "shimmer", 0.5), (self.w("moncloa", "moncloa"), "boom", 0.5), (st("cta"), "pop", 0.6)]
        return ev

    def music_plan(self):
        st = self.start
        return [(0, 0.9), (st("realidad"), 0.6), (st("votos"), 0.85), (st("programa"), 0.7), (st("moncloa"), 1.0), (st("cta"), 0.45),
                (self.duration, 0.3)]


if __name__ == "__main__":
    main(VIDEO)
