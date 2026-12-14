"""NIVEL OCULTO · Formatos de reto en PRUEBA (14-12, pendientes de aprobación del usuario).

    «¿Qué provincia falta?»     tipo "falta"   mapa de España con un hueco; al revelar se rellena y se nombra.
    «Ordena de mayor a menor»   tipo "ordenar" tres provincias a la misma escala; al revelar, 1.º/2.º/3.º con km².

Se añaden a `retos.Video` como métodos nuevos (`f_falta`, `f_ordenar`) sin tocar los formatos que ya existen
(silueta, duelo, niveles): mismo fondo, voz, cuenta atrás, marcador, música, zona segura y revisión.
"""
from __future__ import annotations

import math

from PIL import ImageDraw


def instalar(R):
    """Registra los formatos en el módulo `retos` (R) ya cargado."""
    V = R.Video
    NIV = [("FÁCIL", R.GREEN), ("NORMAL", (130, 215, 120)), ("DIFÍCIL", R.YEL), ("EXPERTO", (255, 140, 60)), ("EXTREMO", R.RED)]

    def ronda(self, i):
        return NIV[min(i, len(NIV)) - 1] if i < len(self.Q) else NIV[-1]

    def cabecera(self, im, i, t, q, qs, ar):
        nombre, col = ronda(self, i)
        R.chip(im, 540, 352, f"RONDA {i} · {nombre}", bg=col, sz=40, sc=R.back((t - qs) / 0.35))
        dato = q.get("dato")
        if t >= ar + 0.5 and dato:
            R.panel(im, "¿SABÍAS QUE…?", dato, R.YEL, a=R.ease((t - ar - 0.5) / 0.3), sz=48)
        else:
            R.panel(im, None, q["pregunta"], col, a=R.ease((t - qs - 0.05) / 0.3), sz=60 if len(q["pregunta"]) < 40 else 54)
        return col

    def f_falta(self, im, i, t):
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        n = q["provincia"]
        rev = t >= ar
        _, col = ronda(self, i)
        R.particulas(im, t, col)
        pr = self.big_pr
        resto = self.cached(("falta-resto", n), lambda: R.capa_mapa([m for m in R.PEN if m != n], pr))
        im.alpha_composite(R._fade(resto, R.ease((t - qs) / 0.5)))
        if not rev:   # el hueco: oscuro, con el borde latiendo para que se vea dónde está
            a = 0.35 + 0.65 * math.sin((t - qs) * 4) ** 2
            im.alpha_composite(R.capa_mapa([n], pr, fill=(8, 6, 22), borde=col, hl_a=a, sombra=False))
        else:
            u = R.ease((t - ar) / 0.4)
            im.alpha_composite(R.capa_mapa([n], pr, hl=[n], hl_col=R.YEL, hl_a=u, fill=R.YEL, borde=R.YEL, sombra=False))
            R.destello(im, t - ar)
            R.confeti(im, t - ar)
        cabecera(self, im, i, t, q, qs, ar)
        if not rev:
            R.temporizador(im, 540, 1300, qe, ar - qe, t)
        else:
            R.chip(im, 540, 1300, q["respuesta"].upper(), sz=62, sc=R.back((t - ar) / 0.35))

    def f_ordenar(self, im, i, t):
        """Tres provincias a la MISMA escala, en fila (dentro de la zona segura); al revelar, puesto y km²."""
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        rev = t >= ar
        _, col = ronda(self, i)
        R.particulas(im, t, col)
        ops = q["opciones"]                      # orden en pantalla (izquierda → derecha)
        orden = q["orden"]                        # de mayor a menor (verificado con fuente)
        km = q["km2"]
        xs = (240, 500, 760)   # chips y cifras dentro de la zona segura (lateral 110, iconos x ≥ 870)
        boxes = [(x - 105, 660, x + 105, 900) for x in xs]
        k = min(R.fit([m], b)[2] for m, b in zip(ops, boxes))
        u = R.back((t - qs) / 0.5)
        d = ImageDraw.Draw(im)
        for j, (m, b, x) in enumerate(zip(ops, boxes, xs)):
            pr = R.fit([m], b, k)
            puesto = orden.index(m) + 1
            c = R.YEL if rev and puesto == 1 else ((200, 200, 230) if rev else (R.CYAN, (255, 150, 200), (150, 230, 150))[j])
            lay = self.cached(("ord", m, rev, puesto == 1), lambda m=m, pr=pr, c=c: R.capa_mapa(
                [m], pr, fill=tuple(int(v * 0.55) for v in c), borde=c, hl=[m] if rev and puesto == 1 else None, hl_col=R.YEL))
            im.alpha_composite(lay, (0, int((1 - min(1, u)) * 120)))
            R.chip(im, x, 625, m.split("/")[-1].upper(), bg=c, fg=R.INK, sz=26 if len(m.split("/")[-1]) <= 8 else 22, a=min(1, max(0, u)))
            if rev:
                g = R.back((t - ar - 0.15 * (puesto - 1)) / 0.35)
                if g > 0.02:
                    R.chip(im, x, 950, f"{puesto}.º", bg=R.YEL if puesto == 1 else (90, 90, 140), fg=R.INK if puesto == 1 else R.WHITE,
                           sz=44, sc=min(1.0, g))
                    d.text((x, 1010), f"{km[m]:,} km²".replace(",", "."), font=R.font("Bold", 30), fill=(230, 230, 255), anchor="mm")
        cabecera(self, im, i, t, q, qs, ar)
        if not rev:
            R.temporizador(im, 540, 1300, qe, ar - qe, t)
        else:
            R.destello(im, t - ar)

    V.f_falta, V.f_ordenar = f_falta, f_ordenar
    R.SERIES.setdefault("falta", ("¿QUÉ PROVINCIA FALTA?", R.YEL))
    R.SERIES.setdefault("ordenar", ("ORDENA DE MAYOR A MENOR", (255, 140, 60)))
