"""NIVEL OCULTO · DEMOS de tres formatos de reto (14-12, pendientes de revisión del usuario: NO fusionar).

    «Verdadero o falso exprés»          tipo "vf"      afirmación + mapa; botones VERDADERO / FALSO; 3 s para decidir.
    «Adivina la provincia en 3 pistas»  tipo "pistas"  tres pistas de difícil a fácil; mapa en penumbra; revelado.
    «Tu provincia en 3 datos»           tipo "datos3"  una provincia, tres preguntas de «¿más o menos?»/«¿sí o no?»
                                                       con el dato real y un contador al revelar.

Como `retos_nuevos.py`: se añaden a `retos.Video` como métodos nuevos sin tocar `retos.py` ni los formatos que ya
existen (mismo fondo, voz, cuenta atrás, marcador, música, zona segura y revisión).

    python retos_demos.py guion|frames|portada|revisar …   (misma línea de órdenes que retos_extra.py)
"""
from __future__ import annotations

import json
import math
import os
import runpy
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import retos  # noqa: E402  motor de siempre, sin cambios
import retos_extra  # noqa: E402  (instala «falta» y «ordenar»)

TIPOS = ("vf", "pistas", "datos3")


def instalar(R):
    V = R.Video
    COLS = [R.CYAN, (255, 150, 200), (150, 230, 150), (255, 190, 90), (190, 160, 255), R.YEL]

    def color(self, i):
        return COLS[(i - 1) % len(COLS)] if i < len(self.Q) else R.RED

    def mapa_base(self, im, t, qs, alpha=1.0):
        im.alpha_composite(R._fade(self.cached(("big",), lambda: R.capa_mapa(R.PEN, self.big_pr)), R.ease((t - qs) / 0.5) * alpha))

    # ── Verdadero o falso exprés ──
    def f_vf(self, im, i, t):
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        rev = t >= ar
        col = color(self, i)
        R.particulas(im, t, col)
        provs = q.get("provincias") or []
        pr = self.big_pr
        mapa_base(self, im, t, qs, 0.8)
        if provs:
            hl_a = 1.0 if rev else 0.55 + 0.45 * math.sin((t - qs) * 4) ** 2
            c = R.YEL if rev else col
            im.alpha_composite(self.cached(("vf", tuple(provs), rev), lambda: R.capa_mapa(provs, pr, hl=provs, hl_col=c, sombra=False, fill=c, borde=c)) if rev
                               else R.capa_mapa(provs, pr, hl=provs, hl_col=c, hl_a=hl_a, sombra=False, fill=c, borde=c))
        etiqueta = "ÚLTIMA · LA MÁS DIFÍCIL" if i == len(self.Q) else f"AFIRMACIÓN {i} DE {len(self.Q)}"
        R.chip(im, 540, 352, etiqueta, bg=col, sz=40, sc=R.back((t - qs) / 0.35))
        if rev and q.get("dato") and t >= ar + 0.5:
            R.panel(im, "EL DATO", q["dato"], R.YEL, a=R.ease((t - ar - 0.5) / 0.3), sz=48)
        else:
            R.panel(im, None, q["pregunta"], col, a=R.ease((t - qs - 0.05) / 0.3), sz=58 if len(q["pregunta"]) < 44 else 52)
        verdad = q["respuesta"].upper().startswith("V")
        u = R.back((t - qs - 0.2) / 0.4)
        for txt, x, bg, es in (("VERDADERO", 335, R.GREEN, verdad), ("FALSO", 705, R.RED, not verdad)):
            if not rev:
                R.chip(im, x, 1160, txt, bg=bg, fg=R.WHITE, sz=44, sc=max(0.06, min(1.0, u)))
            else:
                g = R.back((t - ar) / 0.35)
                R.chip(im, x, 1160, ("✓ " if es else "") + txt, bg=bg if es else (70, 70, 110), fg=R.WHITE,
                       sz=48 if es else 40, a=1.0 if es else 0.45, sc=max(0.06, min(1.0, g)) if es else 1.0)
        if not rev:
            R.temporizador(im, 540, 1300, qe, ar - qe, t)
        else:
            R.destello(im, t - ar)
            R.confeti(im, t - ar)

    # ── Adivina la provincia en 3 pistas ──
    def f_pistas(self, im, i, t):
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        rev = t >= ar
        col = color(self, i)
        R.particulas(im, t, col)
        n = q["provincia"]
        if rev:
            pr = self.zoom_pr(n, 1.0 + 0.2 * R.ease((t - ar) / 0.6))
            im.alpha_composite(R.capa_mapa(R.PEN, pr))
            im.alpha_composite(R.capa_mapa([n], pr, hl=[n], hl_col=R.YEL, sombra=False, fill=R.YEL, borde=R.YEL))
            R.destello(im, t - ar)
            R.confeti(im, t - ar)
            R.chip(im, 540, 352, f"PROVINCIA {i} · RESUELTA", bg=R.YEL, sz=40)
            R.panel(im, "ERA…", q["respuesta"], R.YEL, a=R.ease((t - ar) / 0.3), sz=72)
            R.chip(im, 540, 1300, q.get("puntos_txt", "¿CON QUÉ PISTA LA SACASTE?"), bg=(40, 38, 104), fg=R.WHITE, sz=34,
                   sc=R.back((t - ar - 0.3) / 0.35))
            return
        mapa_base(self, im, t, qs, 0.35)
        s = 1 + 0.06 * math.sin((t - qs) * 5)
        R.glow_text(im, (540, 1110), "?", R.font("Black", int(170 * s)), col=R.WHITE, glow=col, r=24, a=R.ease((t - qs) / 0.4))
        R.chip(im, 540, 352, f"PROVINCIA {i} DE {len(self.Q)}", bg=col, sz=40, sc=R.back((t - qs) / 0.35))
        # cada pista entra cuando la voz llega a ella (reparto por longitud del texto hablado)
        pistas = q["pistas"]
        largos = [len(p) for p in pistas]
        tot = sum(largos) + 12
        voz = qe - qs
        inicio, acc = [], 12 * 0.6
        for L in largos:
            inicio.append(qs + voz * acc / tot)
            acc += L
        inicio[0] = qs
        d = R.ImageDraw.Draw(im)
        for k, (p, t0) in enumerate(zip(pistas, inicio)):
            if t < t0 - 0.05:
                continue
            a = R.ease((t - t0) / 0.3)
            y = 440 + k * 190
            lay = R.Image.new("RGBA", (R.W, R.H), (0, 0, 0, 0))
            dl = R.ImageDraw.Draw(lay)
            dl.rounded_rectangle([150, y, 845, y + 170], 30, fill=(12, 10, 40, int(225 * a)), outline=col + (int(255 * a),), width=4)
            dl.text((190, y + 30), f"PISTA {k + 1} · {3 - k} PUNTO{'S' if k < 2 else ''}", font=R.font("Black", 28),
                    fill=col + (int(255 * a),), anchor="lm")
            f = R.font("Black", 42)
            lines = R.wrap(d, p.upper(), f, 620)
            if len(lines) > 1:
                f = R.font("Black", 36)
                lines = R.wrap(d, p.upper(), f, 620)
            while len(lines) > 2:
                f = R.font("Black", f.size - 4)
                lines = R.wrap(d, p.upper(), f, 620)
            for j, ln in enumerate(lines):
                dl.text((190, y + (100 if len(lines) == 1 else 82) + j * (f.size + 8)), ln, font=f, fill=(255, 255, 255, int(255 * a)), anchor="lm")
            im.alpha_composite(lay, (0, int((1 - a) * 30)))
        R.temporizador(im, 540, 1300, qe, ar - qe, t)

    # ── Tu provincia en 3 datos ──
    def f_datos3(self, im, i, t):
        q = self.Q[i - 1]
        qs, qe, ar, ae = self.tramos(i)
        rev = t >= ar
        col = color(self, i)
        R.particulas(im, t, col)
        n = self.R["provincia"]
        box = (150, 700, 930, 1090)
        pr = R.fit([n], box)
        im.alpha_composite(self.cached(("d3", n), lambda: R.capa_mapa([n], pr, hl=[n], hl_col=col, sombra=False, fill=tuple(int(v * 0.6) for v in col), borde=col)))
        R.chip(im, 540, 352, f"DATO {i} DE {len(self.Q)} · {n.split('/')[-1].upper()}", bg=col, sz=36, sc=R.back((t - qs) / 0.35))
        if rev and q.get("dato") and t >= ar + 1.2:
            R.panel(im, "EL DATO", q["dato"], R.YEL, a=R.ease((t - ar - 1.2) / 0.3), sz=48)
        else:
            R.panel(im, None, q["pregunta"], col, a=R.ease((t - qs - 0.05) / 0.3), sz=56 if len(q["pregunta"]) < 44 else 50)
        if not rev:
            u = R.back((t - qs - 0.2) / 0.4)
            for txt, x, bg in zip(q["opciones"], (335, 705), (R.CYAN, (255, 150, 200))):
                R.chip(im, x, 1160, txt.upper(), bg=bg, sz=46, sc=max(0.06, min(1.0, u)))
            R.temporizador(im, 540, 1300, qe, ar - qe, t)
        else:
            R.destello(im, t - ar)
            R.confeti(im, t - ar)
            R.chip(im, 540, 1160, q["respuesta"].upper(), sz=56, sc=R.back((t - ar) / 0.35))
            cifra = q.get("cifra")
            if cifra:   # contador: sube hasta el dato real en 0,8 s
                v = int(round(cifra * R.ease((t - ar) / 0.8)))
                R.glow_text(im, (540, 1290), f"{v:,}".replace(",", ".") + (" " + q.get("unidad", "") if q.get("unidad") else ""),
                            R.font("Black", 64), col=R.WHITE, glow=R.YEL, r=16)

    V.f_vf, V.f_pistas, V.f_datos3 = f_vf, f_pistas, f_datos3
    R.SERIES.setdefault("vf", ("VERDADERO O FALSO EXPRÉS", R.GREEN))
    R.SERIES.setdefault("pistas", ("ADIVINA LA PROVINCIA EN 3 PISTAS", R.CYAN))
    R.SERIES.setdefault("datos3", ("TU PROVINCIA EN 3 DATOS", (255, 190, 90)))


instalar(retos)


def portada(reto, out):
    """Portada propia de cada demo (la de `retos.py` dibuja la escalera de niveles, que aquí no corresponde)."""
    R = retos
    tipo = reto["tipo"]
    if tipo not in TIPOS:
        return R.portada(reto, out)
    serie, col = R.SERIES[tipo]
    R.usar_tema(reto.get("tema"))
    im = R.fondo(0.0)
    pr = R.fit(R.PEN, (60, 760, 1020, 1400))
    if tipo == "vf":
        provs = reto["preguntas"][-1].get("provincias") or []
        im.alpha_composite(R.capa_mapa(R.PEN, pr, alpha=0.55))
        if provs:
            im.alpha_composite(R.capa_mapa(provs, pr, hl=provs, hl_col=R.YEL, fill=R.YEL, borde=R.YEL, sombra=False))
        R.chip(im, 335, 1330, "VERDADERO", bg=R.GREEN, fg=R.WHITE, sz=50)
        R.chip(im, 735, 1330, "FALSO", bg=R.RED, fg=R.WHITE, sz=50)
        R.glow_text(im, (540, 1180), "?", R.font("Black", 150), glow=R.YEL, r=20)
    elif tipo == "pistas":
        im.alpha_composite(R.capa_mapa(R.PEN, pr, alpha=0.35))
        for k in range(3):
            y = 800 + k * 170
            R.chip(im, 540, y, f"PISTA {k + 1} · {3 - k} PUNTO{'S' if k < 2 else ''}", bg=(40, 38, 104), fg=R.WHITE, sz=44)
        R.glow_text(im, (540, 1340), "?", R.font("Black", 170), glow=R.CYAN, r=24)
    else:   # datos3: la provincia grande y tres datos por descubrir
        n = reto["provincia"]
        im.alpha_composite(R.capa_mapa([n], R.fit([n], (240, 740, 840, 1240)), hl=[n], hl_col=col, fill=tuple(int(v * 0.6) for v in col), borde=col, sombra=False))
        for k, x in enumerate((300, 540, 780)):
            R.chip(im, x, 1340, f"DATO {k + 1}", bg=col, sz=40)
    d = R.ImageDraw.Draw(im)
    d.rectangle([0, 280, R.W, 372], fill=col)
    d.text((540, 326), serie, font=R.font("Black", 50), fill=R.INK if col not in (R.RED, R.BLUE) else R.WHITE, anchor="mm")
    R.titular(im, reto.get("titulo_portada", reto["gancho"]), -1, 0, y=470, sz=88)
    d.text((540, 1500), "N I V E L   O C U L T O", font=R.font("Bold", 30), fill=(200, 205, 255), anchor="mm")
    im.convert("RGB").save(out, quality=93)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "portada":
        portada(json.load(open(sys.argv[2], encoding="utf-8")), sys.argv[3])
    elif cmd == "guion":
        r = json.load(open(sys.argv[2], encoding="utf-8"))
        json.dump(retos.guion(r), open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    elif cmd == "frames":
        retos_extra.frames(sys.argv[2], sys.argv[3])
    elif cmd == "revisar":
        sys.argv = ["revisar_reto.py"] + sys.argv[2:]
        runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "revisar_reto.py"), run_name="__main__")
    else:
        sys.exit(f"orden desconocida: {cmd}")
