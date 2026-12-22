"""TU PUEBLO CONQUISTA ESPAÑA · vídeo de un episodio (1080×1920, 30 fps) a partir del estado de la competición.

    python episodio.py guion  <temporada> <ep> <salida.json>        → guion (texto de la voz) generado de los datos
    python episodio.py frames <temporada> <ep> <narracion/> <frames/> → fotogramas
(producir.py lo encadena todo: estado → guion → voz → fotogramas → montaje con música y efectos.)
"""
from __future__ import annotations

import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import conquista  # noqa: E402
import datos  # noqa: E402
import mapa  # noqa: E402

W, H, FPS = 1080, 1920, 30
# ───── maquetación: zona segura común de Reels, TikTok y Shorts (simula/zona_segura.py) ─────
# cabecera 254-330 · marca 360 · contadores 400-540 · mapa completo 620-1240 · TOP 5 740-1310 · subtítulos 1300-1430
# por debajo de y=900 nada pasa de x=862 (iconos de la derecha)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "simula"))
import zona_segura as ZS  # noqa: E402

FULL = (598.0, 1357.0, 0.72)   # cámara que encuadra la Península, Baleares y Canarias dentro de la zona segura
HEADER_Y, BRAND_Y, CHIPS_Y = 292, 362, 470
SUB_X, SUB_W, SUB_BOTTOM = 500, 720, 1405   # subtítulos centrados algo a la izquierda (iconos a la derecha)


def fit_size(d, text, size, maxw, style="Black"):
    """Tamaño de letra más grande (≤ size) con el que `text` cabe en maxw píxeles."""
    while size > 20 and d.textlength(text, font=font(style, size)) > maxw:
        size -= 2
    return size
YEL = (255, 206, 40)
WHITE = (255, 255, 255)
INK = (24, 14, 52)
PINK = (255, 64, 129)
FONTS = "/usr/share/fonts/opentype/inter/"
_fc = {}


def font(style, size):
    k = (style, int(size))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONTS + f"Inter-{style}.otf", max(1, int(size)))
    return _fc[k]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def out3(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def back(x):
    x = clamp(x)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def miles(n):
    return f"{int(n):,}".replace(",", ".")


# ───── números en letra para la voz ─────
_U = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte".split()
_D = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
_C = {100: "ciento", 200: "doscientos", 300: "trescientos", 400: "cuatrocientos", 500: "quinientos", 600: "seiscientos",
      700: "setecientos", 800: "ochocientos", 900: "novecientos"}


def letras_m(n: int) -> str:
    """Número delante de un sustantivo masculino: «treinta y un pueblos», «veintiún votos»."""
    s = letras(n)
    if s.endswith("veintiuno"):
        return s[:-9] + "veintiún"
    if s.endswith("uno"):
        return s[:-3] + "un"
    return s


def letras(n: int) -> str:
    n = int(n)
    if n <= 20:
        return _U[n]
    if n < 30:
        return "veinti" + ["", "uno", "dós", "trés", "cuatro", "cinco", "séis", "siete", "ocho", "nueve"][n - 20]
    if n < 100:
        d, u = divmod(n, 10)
        return _D[d * 10] + ("" if u == 0 else " y " + _U[u])
    if n == 100:
        return "cien"
    if n < 1000:
        c, r = divmod(n, 100)
        return _C[c * 100] + ("" if r == 0 else " " + letras(r))
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        head = "mil" if m == 1 else letras(m).replace("uno", "un") + " mil"
        return head + ("" if r == 0 else " " + letras(r))
    m, r = divmod(n, 1_000_000)
    head = "un millón" if m == 1 else letras(m).replace("uno", "un") + " millones"
    return head + ("" if r == 0 else " " + letras(r))


def top_rows(P, slots=5):
    """Filas del TOP 5: pueblos uno a uno; si un empate no cabe entero, una fila resumen («=2 · 30 pueblos»)."""
    rows, i = [], 0
    while i < len(P) and len(rows) < slots:
        grp = [p for p in P if p["puesto"] == P[i]["puesto"]]
        if len(grp) <= slots - len(rows):
            rows += [("pueblo", p) for p in grp]
        else:
            rows.append(("grupo", P[i]["puesto"], len(grp), P[i]["votos"]))
        i += len(grp)
    return rows


# ───── guion (se genera de los datos; nunca inventa votos) ─────
def V(ep, *opciones):
    """Variedad diaria: cada episodio usa otra forma de contar lo mismo (por número de episodio, reproducible)."""
    return opciones[ep % len(opciones)]


def guion(st):
    ep = st["episodio"]
    P = st["pueblos"]
    sig = ep + 1
    if st["votos_total"] == 0:  # lanzamiento (o episodio sin votos todavía)
        if ep == 1:
            return [
                ("intro", "¿Puede tu pueblo conquistar España?", ["pueblo", "España"]),
                ("vacio", "Este es el mapa de España: más de ocho mil municipios. Y ahora mismo está vacío. Nadie ha conquistado nada.", ["vacío", "nada"]),
                ("reglas", "Aquí mandas tú. Comenta el nombre de tu pueblo y tu provincia. Cada comentario es un voto.", ["comenta", "voto"]),
                ("conquista", "Con cada voto, tu pueblo conquista territorio a su alrededor.", ["conquista", "territorio"]),
                ("choque", "Y si choca con el pueblo de al lado, la frontera se la lleva el que tenga más votos.", ["choca", "más", "votos"]),
                ("top", "Cada episodio: el mapa nuevo, el top cinco y las rivalidades.", ["top", "cinco"]),
                ("cta", f"Escribe ya tu pueblo en los comentarios. En el episodio {letras(sig)}, las primeras conquistas.", ["comentarios", "conquistas"]),
            ]
        return [
            ("intro", f"Episodio {letras(ep)}. El mapa sigue vacío.", ["vacío"]),
            ("reglas", "Comenta tu pueblo y tu provincia: cada comentario es un voto y conquista territorio.", ["comenta", "voto"]),
            ("cta", f"El primer pueblo que comente, empieza ganando. Nos vemos en el episodio {letras(sig)}.", ["primer", "ganando"]),
        ]
    L = []
    nuevos = st["votos_nuevos"]
    if st.get("votos_pendientes"):  # respaldo: no se pudieron leer los comentarios a tiempo (no se inventa nada)
        L.append(("intro", f"Episodio {letras(ep)}. Los votos de ayer se suman en el próximo episodio: hoy, así está el mapa.",
                  ["votos", "mapa"]))
    elif nuevos == 0:  # serie diaria: también hay episodio cuando un día no llegan votos
        L.append(("intro", f"Episodio {letras(ep)}. Hoy el mapa no se ha movido: {letras_m(len(P))} pueblos esperan tu voto.",
                  ["mapa", "voto"]))
    else:
        vn = f"{letras_m(nuevos)} voto{'s' if nuevos != 1 else ''} nuevo{'s' if nuevos != 1 else ''}"
        _e, _d = f"{st['conquistado']:.1f}".split(".")
        pct = f"{letras(int(_e))} coma {letras(int(_d))}" if int(_d) else letras(int(_e))
        L.append(("intro", V(ep,
            f"Episodio {letras(ep)}. {vn.capitalize()}" + (f" y {letras_m(len(P))} pueblos en guerra." if len(P) > 1 else "."),
            f"Episodio {letras(ep)}. Ayer llegaron {vn} y el mapa ha cambiado.",
            f"Episodio {letras(ep)}. Ya hay {letras_m(len(P))} pueblos luchando por España, y hoy suman {vn}.",
            f"Episodio {letras(ep)}. España ya está conquistada al {pct} por ciento. Hoy, {vn}."),
            ["votos", "guerra", "mapa", "luchando", "conquistada"]))
    lid = P[0]
    if lid["puesto_antes"] == 1:
        txt = V(ep, f"{lid['nombre']} sigue en cabeza: {letras_m(lid['votos'])} votos y {letras_m(lid['municipios'])} municipios conquistados.",
                f"Nadie puede con {lid['nombre']}: {letras_m(lid['votos'])} votos y ya manda en {letras_m(lid['municipios'])} municipios.",
                f"El trono sigue siendo de {lid['nombre']}, con {letras_m(lid['votos'])} votos y {letras_m(lid['municipios'])} municipios.",
                f"{lid['nombre']} resiste arriba: {letras_m(lid['votos'])} votos y un imperio de {letras_m(lid['municipios'])} municipios.")
    elif lid["nuevo"]:
        txt = f"Y el primer líder es {lid['nombre']}, con {letras_m(lid['votos'])} votos" + (f": ya controla {letras_m(lid['municipios'])} municipios." if lid["municipios"] > 1 else ".")
    else:
        txt = f"¡{lid['nombre']} toma el liderato! {letras_m(lid['votos']).capitalize()} votos y {letras_m(lid['municipios'])} municipios."
    if lid["domina"]:
        txt += f" Ya domina {lid['domina'][0]}."
    L.append(("lider", txt, [lid["nombre"].split("/")[0].split()[0], "cabeza", "liderato", "domina"]))
    # el gran salto: más votos ganados (que no sea el líder)
    rest = [p for p in P[1:] if p["votos"] > p["votos_antes"]]
    big = max((p["votos"] - p["votos_antes"] for p in rest), default=0)
    if big < 2:  # sin un salto claro: la guerra de provincias (cuántos pueblos mete cada una)
        from collections import Counter
        cnt = Counter(p["provincia"] for p in P)
        top = cnt.most_common()
        if top and top[0][1] >= 2:
            n = top[0][1]
            tied = [pv for pv, c in top if c == n][:3]
            nombres = [pv.split("/")[-1] for pv in tied]
            if len(nombres) == 1:
                txt = f"La provincia con más pueblos en juego es {nombres[0]}: {letras_m(n)}."
            else:
                txt = f"{', '.join(nombres[:-1])} y {nombres[-1]} empatan: {letras_m(n)} pueblos cada una en la guerra."
            L.append(("provincias", txt, [x.split()[0] for x in nombres] + ["empatan", "pueblos"]))
            st["_prov"] = [p["idx"] for p in P if p["provincia"] in tied]
        rest = []
    if rest:
        s = max(rest, key=lambda p: (p["votos"] - p["votos_antes"], -p["puesto"]))
        g = s["votos"] - s["votos_antes"]
        if s["nuevo"]:
            txt = V(ep, f"Entra con fuerza {s['nombre']}: {letras(g)} votos de golpe.",
                    f"Nuevo en el mapa: {s['nombre']} aparece con {letras(g)} votos.",
                    f"Atención a {s['nombre']}: debuta con {letras(g)} votos.")
        elif s["puesto_antes"] and s["puesto_antes"] > s["puesto"]:
            sube = s['puesto_antes'] - s['puesto']
            txt = f"{s['nombre']} sube {'un puesto' if sube == 1 else letras(sube) + ' puestos'} con {letras(g)} votos nuevos."
        else:
            txt = V(ep, f"{s['nombre']} suma {letras(g)} votos más.", f"{s['nombre']} no se rinde: {letras(g)} votos nuevos.",
                    f"Empujón de {s['nombre']}: {letras(g)} votos más.", f"{s['nombre']} aprieta con {letras(g)} votos.")
        L.append(("salto", txt, [s["nombre"].split()[0], "fuerza", "sube"]))
        st["_salto"] = s["idx"]
    if st["invasiones"]:
        inv = st["invasiones"][0]
        a, d = next(p for p in P if p["idx"] == inv["atacante"]), next(p for p in P if p["idx"] == inv["defensor"])
        n = inv["municipios"]
        cuantos = "un municipio" if n == 1 else f"{letras(n)} municipios"
        L.append(("invasion", V(ep, f"¡Invasión! {a['nombre']} le quita {cuantos} a {d['nombre']}.",
                                f"¡Frontera rota! {a['nombre']} le arrebata {cuantos} a {d['nombre']}.",
                                f"¡Ataque! {d['nombre']} pierde {cuantos} a manos de {a['nombre']}."), ["Invasión", "quita", "Frontera", "Ataque", "pierde"]))
        st["_inv"] = (a["idx"], d["idx"])
    # rivalidades vivas: solo si alguno de los dos ha sumado hoy (si no, se repetiría igual cada día)
    vivas = [r for r in st["rivalidades"] if any(p["votos"] > p["votos_antes"] for p in P if p["idx"] in (r["a"], r["b"]))]
    if len(P) >= 2 and 0 <= P[0]["votos"] - P[1]["votos"] <= 3:
        a, b = P[0], P[1]
        dif = a["votos"] - b["votos"]
        L.append(("rivalidad", V(ep, f"Y arriba, duelo a muerte: {a['nombre']} contra {b['nombre']}." + (" ¡Empatados!" if dif == 0 else f" Solo {letras_m(dif)} voto{'s' if dif > 1 else ''} de diferencia."),
                                    f"El liderato está en el aire: {b['nombre']} se queda a {letras_m(dif)} voto{'s' if dif != 1 else ''} de {a['nombre']}." if dif else f"¡Empate en cabeza entre {a['nombre']} y {b['nombre']}!"),
                  ["duelo", "contra", "aire", "Empate", "diferencia"]))
        st["_riv"] = (a["idx"], b["idx"])
    elif vivas:
        r = vivas[0]
        a, b = next(p for p in P if p["idx"] == r["a"]), next(p for p in P if p["idx"] == r["b"])
        if a["votos"] < b["votos"]:
            a, b = b, a
        dif = a["votos"] - b["votos"]
        txt = (f"Y ojo: {a['nombre']} contra {b['nombre']}" + (", vecinos y rivales. " if r["frontera"] else ". ") + ("¡Empate total!" if dif == 0 else f"Solo les separa{'n' if dif > 1 else ''} {letras_m(dif)} voto{'s' if dif > 1 else ''}."))
        L.append(("rivalidad", txt, ["contra", "Empate", "separa", "separan"]))
        st["_riv"] = (a["idx"], b["idx"])
    if len(P) >= 2:
        grp = [r for r in top_rows(P) if r[0] == "grupo"]
        if grp:
            _, puesto, n, v = grp[0]
            arriba = [r[1]["nombre"] for r in top_rows(P) if r[0] == "pueblo"]
            arr = ", ".join(arriba[:-1]) + " y " + arriba[-1] if len(arriba) > 1 else (arriba[0] if arriba else "")
            vv = f"{letras_m(v)} voto{'s' if v != 1 else ''}"
            txt = V(ep, f"Así queda la clasificación: {arr} arriba, y {letras_m(n)} pueblos empatados a {vv}. ¡Un voto más y los adelantas a todos!",
                    f"Arriba mandan {arr}. Detrás, {letras_m(n)} pueblos empatados a {vv}: un solo voto los desempata.",
                    f"Top del día: {arr}. Y ojo, {letras_m(n)} pueblos empatados a {vv} esperan ese voto que los saque del montón.")
            L.append(("top", txt, ["clasificación", "empatados", "adelantas"]))
        else:
            L.append(("top", V(ep, "Así queda el top cinco. ¿Está tu pueblo?", "Este es el top cinco de hoy. ¿Ves el tuyo?",
                                "Top cinco del día. ¿Tu pueblo está dentro o fuera?", "Así está la clasificación. ¿Dónde está tu pueblo?"),
                      ["top", "cinco", "tu", "clasificación"]))
    premio = premio_voz(st)
    pide = V(ep, f"Comenta tu pueblo y tu provincia para sumar votos. ¿Quién conquistará más en el episodio {letras(sig)}?",
             f"Escribe tu pueblo en los comentarios y mañana, en el episodio {letras(sig)}, lo verás en el mapa.",
             f"Cada comentario es un voto. ¿Tu pueblo dará la sorpresa en el episodio {letras(sig)}?",
             f"Defiende tu pueblo en los comentarios. Nos vemos en el episodio {letras(sig)}.")
    L.append(("cta", (premio + " " if premio else "") + pide,
              ["Comenta", "votos", "conquistará"] + (["Novedad", "vídeo", "dedicado", "propio"] if premio else [])))
    return arranque(L, st)


# Dic-2026 (aprobado): la gente ve ~8 s de cada episodio, sea cual sea su duración, y los de ~26 s retienen 9-10 puntos
# más que los de 33-38 s. El episodio empieza con lo más sorprendente del día (el número va en pantalla, no en la voz)
# y dura 24-27 s. Solo cambia el guion: votos, reglas y territorios son los mismos.
SEG_CARACTER, PAUSA_INTRO, PAUSA, COLA = 0.0515, 0.45, 0.3, 1.6   # medido en los episodios 8-10
DURACION_OBJETIVO = (24.0, 27.0)


def duracion_estimada(L):
    return sum(len(t) * SEG_CARACTER + (PAUSA_INTRO if k == "intro" else PAUSA) for k, t, _ in L) + COLA


def _sin_y(txt):
    for pre in ("Y arriba, ", "Y ojo: ", "Y "):
        if txt.startswith(pre):
            txt = txt[len(pre)].upper() + txt[len(pre) + 1:]
    return txt


def _es_titular(k, st):
    """Solo abre el episodio lo que de verdad sorprende: una invasión, un salto de 3 votos o más, o el duelo por el
    liderato. Un empate entre pueblos de 1 voto no es titular (04-12: el ep. 11 abría con Aljaraque-Gibraleón)."""
    P = {p["idx"]: p for p in st["pueblos"]}
    if k == "salto":
        s = P.get(st.get("_salto"))
        return bool(s) and s["votos"] - s["votos_antes"] >= 3
    if k == "rivalidad":
        return st["pueblos"][0]["idx"] in st.get("_riv", ())
    return True


ORDINAL = {1: "primero", 2: "segundo", 3: "tercero", 4: "cuarto", 5: "quinto"}


def _puntos(st, d):
    """14-12 (aprobado): la noticia más importante del día abre el episodio. Cada candidata puntúa por lo que de
    verdad ha pasado: un cambio de líder lo gana todo; un salto vale 3 puntos por voto (+ los puestos que sube y si
    entra en el podio); una invasión, 8 + 2 por municipio. Así, 39 votos de golpe (Monegrillo, ep. 20) ganan a la
    invasión diaria del líder, que abría los episodios 12-20."""
    P = {p["idx"]: p for p in st["pueblos"]}
    lid = st["pueblos"][0]
    c = {}
    if not lid["nuevo"] and lid["puesto_antes"] != 1:
        c["lider"] = 1000
    s = P.get(st.get("_salto"))
    if "salto" in d and s and _es_titular("salto", st):
        sube = 0 if s["nuevo"] else max(0, (s["puesto_antes"] or 99) - s["puesto"])
        c["salto"] = 3 * (s["votos"] - s["votos_antes"]) + 6 * min(sube, 5) + (10 if s["puesto"] <= 3 else 0)
    if "invasion" in d and st["invasiones"]:
        c["invasion"] = 8 + 2 * min(st["invasiones"][0]["municipios"], 10)
    if "rivalidad" in d and _es_titular("rivalidad", st):
        c["rivalidad"] = 40
    return c


def _titular_previo(st):
    """El titular con el que abrió el episodio anterior (se recalcula igual, sin mirar más atrás)."""
    if st.get("_sin_previo") or st["episodio"] <= 1 or not st.get("_ruta"):
        return None
    try:
        prev = conquista.estado(st["_ruta"], st["episodio"] - 1)
    except Exception:  # sin votos del anterior en disco: no hay nada que evitar
        return None
    prev["_sin_previo"] = True
    guion(prev)
    return prev.get("_titular")


def _quien(k, st):
    return {"lider": [st["pueblos"][0]["idx"]], "invasion": list(st.get("_inv", ())), "salto": [st.get("_salto")],
            "rivalidad": list(st.get("_riv", ()))}[k]


def elegir_titular(st, d):
    """La candidata con más puntos; si repite el titular de ayer (mismo tipo y mismos pueblos) vale un tercio, y si
    solo repite el tipo, un 70 %: cada día abre con algo distinto salvo que de verdad sea lo más importante."""
    c = _puntos(st, d)
    prev = _titular_previo(st)
    if prev:
        for k in list(c):
            if k == prev[0]:
                c[k] *= 0.35 if set(_quien(k, st)) & set(prev[1]) else 0.7
    return max(c, key=c.get) if c else "lider"


def _texto_salto(st, ep):
    s = next(p for p in st["pueblos"] if p["idx"] == st["_salto"])
    g, n = s["votos"] - s["votos_antes"], s["nombre"]
    if g < 10:
        return None
    txt = V(ep, f"¡{n} se dispara: {letras(g)} votos en un solo día!", f"¡Bombazo en {n}: {letras(g)} votos de golpe!",
            f"¡{n} arrasa: {letras(g)} votos nuevos de golpe!")
    if not s["nuevo"] and s["puesto"] <= 3 and (s["puesto_antes"] or 99) > s["puesto"]:
        txt += f" Y ya es {ORDINAL[s['puesto']]}."
    return txt, [n.split()[0], "dispara", "Bombazo", "arrasa", "votos"]


def arranque(L, st):
    """Primera frase = la noticia más importante del día (sin repetir la de ayer); después se ajusta a 24-27 s."""
    d = {k: (t, kw) for k, t, kw in L}
    orden = [k for k, _, _ in L]
    ep, nuevos = st["episodio"], st["votos_nuevos"]
    sig = ep + 1
    if st.get("votos_pendientes"):
        d["intro"] = ("Los votos de ayer se suman en el próximo episodio. Así está hoy el mapa.", ["votos", "mapa"])
    elif nuevos == 0:
        d["intro"] = ("¡Hoy el mapa no se ha movido! Tu voto puede cambiarlo todo.", ["mapa", "voto"])
    else:
        stats = d["intro"]
        titular = elegir_titular(st, d)
        quien = _quien(titular, st)
        if all(w is not None for w in quien) and quien:
            st["_titular"] = (titular, quien)
        if titular == "lider":
            d["intro"] = d["lider"]
            pueblos = len(st["pueblos"])
            vn = f"{letras_m(nuevos)} voto{'s' if nuevos != 1 else ''} nuevo{'s' if nuevos != 1 else ''}"
            d["lider"] = (V(ep, f"Hoy llegan {vn} y ya hay {letras_m(pueblos)} pueblos en guerra.",
                            f"{vn.capitalize()} hoy: {letras_m(pueblos)} pueblos luchan por España."), ["votos", "guerra", "luchan"])
        else:
            t, kw = d.pop(titular)
            if titular == "salto" and _texto_salto(st, ep):
                t, kw = _texto_salto(st, ep)
            d["intro"] = (_sin_y(t), kw + stats[1])
            orden.remove(titular)
    # recorte: primero lo secundario; el líder, el top 5 y el «comenta» siempre se quedan
    corto = {"top": V(ep, "Así queda el top cinco. ¿Está tu pueblo?", "Top cinco del día. ¿Ves el tuyo?"),
             "cta": V(ep, f"Comenta tu pueblo y tu provincia. Mañana, en el episodio {letras(sig)}, lo verás en el mapa.",
                      f"Cada comentario es un voto. Comenta tu pueblo y nos vemos en el episodio {letras(sig)}.")}
    lista = lambda: [(k, *d[k]) for k in orden if k in d]
    quitados = {}
    for k in ("provincias", "rivalidad", "salto", "invasion"):
        if duracion_estimada(lista()) <= DURACION_OBJETIVO[1] - 0.5:
            break
        if k in d:
            quitados[k] = d.pop(k)
    for k in ("top", "cta"):
        if duracion_estimada(lista()) > DURACION_OBJETIVO[1] - 0.5 and k in d:
            d[k] = (corto[k], d[k][1])
    # y al revés: si se queda corto (< 24 s), vuelve lo que se quitó y cabe, empezando por lo más importante
    for k in ("invasion", "salto", "rivalidad", "provincias"):
        if duracion_estimada(lista()) >= DURACION_OBJETIVO[0] + 0.3:
            break
        if k in quitados:
            d[k] = quitados.pop(k)
            if duracion_estimada(lista()) > DURACION_OBJETIVO[1] - 0.5:
                quitados[k] = d.pop(k)
    if duracion_estimada(lista()) < DURACION_OBJETIVO[0] + 0.3 and nuevos and st.get("_titular", ("lider",))[0] != "lider":
        vn = f"{letras_m(nuevos)} voto{'s' if nuevos != 1 else ''} nuevo{'s' if nuevos != 1 else ''}"
        t, kw = d["lider"]
        d["lider"] = (t + f" Hoy llegan {vn}.", kw)
    return lista()


def premio_voz(st):
    """Premio de la temporada (config.json → premio): se anuncia en su episodio y se recuerda después. Sin fecha
    final: la temporada termina cuando toda España está conquistada."""
    pr = (st.get("config") or {}).get("premio")
    if not pr or st["episodio"] < pr.get("desde", 10 ** 6):
        return ""
    return pr["voz_anuncio"] if st["episodio"] == pr["desde"] else pr.get("voz_recuerda", "")


# ───── vídeo ─────
class Video:
    def __init__(self, nar, temporada=None, ep=None):
        temporada = temporada or os.environ["CONQ_TEMPORADA"]
        ep = int(ep or os.environ["CONQ_EP"])
        self.st = conquista.estado(temporada, ep)
        self.script = guion(self.st)
        self.kw = {k: kws for k, _, kws in self.script}
        self.nar = nar
        self.L = {l["key"]: l for l in nar["lines"]}
        self.duration = nar["lines"][-1]["end"] + 1.6
        self.scenes = [(0.0 if i == 0 else l["start"] - 0.12, l["key"]) for i, l in enumerate(nar["lines"])]
        munis, provs = datos.load()
        self.N = len(munis)
        self.munis = munis
        self.launch = self.st["votos_total"] == 0
        self._prep()

    # ── preparación ──
    def _prep(self):
        st, munis = self.st, self.munis
        N = self.N
        rng = np.random.default_rng(7)
        self.base = np.zeros((N + 1, 3), np.float32)
        pv = np.array([int(m["prov"]) for m in munis])
        tint = rng.uniform(-1, 1, 60)
        self.base[1:] = np.array([30, 36, 92], np.float32) + np.outer(tint[pv], [5, 6, 12]) + rng.uniform(-3, 3, (N, 1))
        self.noise = rng.uniform(0, 1, N + 1)
        g = conquista.geo()
        self.kx, self.ky = g["x"], g["y"]
        self.wxy = np.array([mapa.proj(m["lon"], m["lat"], m["prov"]) for m in munis])
        order = st["_order"]
        self.order = order
        self.tcol = np.array([conquista.PALETA[k % len(conquista.PALETA)] for k in range(max(1, len(order)))], np.float32)
        self.own_prev = np.concatenate([[-1], st["_owner_prev"]])
        self.own_cur = np.concatenate([[-1], st["_owner_cur"]])
        # momento de conquista de cada municipio (onda desde el pueblo hacia fuera)
        self.tc = np.full(N + 1, -1.0)
        if not self.launch:
            k0 = self.L.get("intro", self.nar["lines"][0])["start"] + 0.6
            dur = 4.2
            chg = np.where(self.own_cur != self.own_prev)[0]
            for m in chg:
                k = self.own_cur[m]
                if k < 0:
                    continue
                t = order[k]
                d = math.hypot(self.kx[m - 1] - self.kx[t], self.ky[m - 1] - self.ky[t])
                r = math.sqrt(max(1, self.st["pueblos"][0]["votos"]) * st["config"]["km2_por_voto"] / math.pi)
                self.tc[m] = k0 + dur * clamp(d / max(r, 1e-6)) + 0.15 * self.noise[m]
        self.camkeys = self._camera_plan()

    def P(self, idx):
        return next(p for p in self.st["pueblos"] if p["idx"] == idx)

    def town_world(self, idx):
        m = self.munis[idx]
        return mapa.proj(m["lon"], m["lat"], m["prov"])

    def territory_view(self, idxs, pad=1.35, zmax=4.2, zmin=1.0):
        """Cámara que encuadra los territorios de esos pueblos."""
        ks = [self.order.index(i) for i in idxs if i in self.order]
        mask = np.isin(self.own_cur[1:], ks)
        pts = self.wxy[mask] if mask.any() else np.array([self.town_world(i) for i in idxs])
        x0, y0 = pts.min(0)
        x1, y1 = pts.max(0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        span = max(x1 - x0, (y1 - y0) * 0.9, 40)
        z = clamp(820 / (span * pad), zmin, zmax)
        return cx, cy, z

    def _camera_plan(self):
        L = self.L
        full = FULL
        fx, fy, fz = FULL
        keys = []
        if self.launch and "conquista" in L:
            dense = mapa.proj(-3.6, 41.7)
            keys += [(0.0, dense[0], dense[1], 5.5), (L["intro"]["end"] + 0.1, *full)]
            keys += [(L["vacio"]["start"], *full), (L["reglas"]["start"], fx, fy + 10, fz * 1.06), (L["reglas"]["end"], *full)]
            self.demo = mapa.proj(-3.2, 39.25)
            keys += [(L["conquista"]["start"] + 0.6, self.demo[0] + 30, self.demo[1], 2.6), (L["choque"]["end"], self.demo[0] + 45, self.demo[1], 2.9)]
            keys += [(L["top"]["start"] + 0.8, *full), (self.duration, fx, fy, fz * 1.04)]
            return keys
        if self.launch:
            return [(0.0, fx, fy, fz * 1.25), (self.duration, *full)]
        st = self.st
        lid = st["pueblos"][0]["idx"]
        if st.get("_titular"):   # el primer fotograma ya enseña lo que cuenta la primera frase
            tv = self.territory_view(st["_titular"][1])
            keys.append((0.0, tv[0], tv[1], tv[2] * 0.92))
            keys.append((L["intro"]["end"], *tv))
        else:
            keys.append((0.0, *full))
            keys.append((L["intro"]["end"], *full))
        lv = self.territory_view([lid])
        keys.append((L["lider"]["start"] + 0.7, *lv))
        keys.append((L["lider"]["end"] + 0.2, lv[0], lv[1], lv[2] * 1.08))
        for key, who in (("provincias", st.get("_prov", [None])), ("salto", [st.get("_salto")]), ("invasion", list(st.get("_inv", ()))), ("rivalidad", list(st.get("_riv", ())))):
            if key in L and all(w is not None for w in who):
                v = self.territory_view(who)
                keys.append((L[key]["start"] + 0.6, *v))
                keys.append((L[key]["end"] + 0.2, v[0], v[1], v[2] * 1.07))
        if "top" in L:
            keys.append((L["top"]["start"] + 0.6, fx, fy + 80, fz * 0.9))
        keys.append((L["cta"]["start"] + 0.5, *full))
        keys.append((self.duration, fx, fy, fz * 1.05))
        return sorted(keys)

    def camera(self, t):
        ks = self.camkeys
        if t <= ks[0][0]:
            k = ks[0]
            return mapa.Camera(k[1], k[2], k[3])
        for a, b in zip(ks, ks[1:]):
            if a[0] <= t <= b[0]:
                u = ease((t - a[0]) / max(1e-3, b[0] - a[0]))
                z = math.exp(math.log(a[3]) * (1 - u) + math.log(b[3]) * u)
                # el centro sigue al zoom para que el movimiento sea natural
                w = (1 / a[3] - 1 / z) / (1 / a[3] - 1 / b[3]) if abs(a[3] - b[3]) > 1e-3 else u
                x = a[1] + (b[1] - a[1]) * w
                y = a[2] + (b[2] - a[2]) * w
                br = 1 + 0.012 * math.sin(t * 0.9)  # respiración: nunca está quieto
                return mapa.Camera(x + 4 * math.sin(t * 0.6), y + 3 * math.cos(t * 0.5), z * br)
        k = ks[-1]
        return mapa.Camera(k[1], k[2], k[3])

    # ── colores del mapa en el instante t ──
    def colors(self, t):
        fill = self.base.copy()
        owner = -np.ones(self.N + 1, int)
        flash = np.zeros(self.N + 1, np.float32)
        if self.launch:
            self._launch_colors(t, fill, owner)
            return fill, owner, self.tcol_launch
        if t >= 0:
            on = (self.tc >= 0) & (t >= self.tc)
            owner = np.where(on, self.own_cur, self.own_prev)
            flash = np.where(on, np.exp(-(t - self.tc) / 0.35), 0).astype(np.float32)
        m = owner >= 0
        col = self.tcol[np.clip(owner, 0, None)]
        # tono más vivo cerca del pueblo, algo más oscuro en los bordes
        shade = 0.82 + 0.18 * self.noise
        fill[m] = col[m] * shade[m, None]
        fill = fill + flash[:, None] * (255 - fill) * 0.85
        # pulso suave del territorio del líder
        if self.order:
            k = self.order.index(self.st["pueblos"][0]["idx"])
            pl = owner == k
            fill[pl] = fill[pl] * (0.92 + 0.08 * math.sin(t * 4))
        return np.clip(fill, 0, 255).astype(np.uint8), owner, self.tcol.astype(np.uint8)

    def _launch_colors(self, t, fill, owner):
        L = self.L
        rng_t = int(t * 10)
        # destellos de «cualquier pueblo puede ser» (intro) y barrido de luz (vacío/cta)
        if "conquista" in L and t < L["vacio"]["start"] + 0.6:
            k = 1 - ease((t - L["intro"]["end"] + 0.3) / 1.2)
            hit = ((self.noise * 97 + rng_t * 0.37) % 1) < 0.08 * k
            pal = np.array(conquista.PALETA, np.float32)
            fill[hit] = pal[(np.arange(self.N + 1)[hit] + rng_t) % len(pal)]
        sweep_scenes = [("vacio", 0.0), ("cta", 0.0)] if "conquista" in L else [("intro", 0.0), ("cta", 0.0)]
        for key, _ in sweep_scenes:
            if key in L:
                t0, t1 = L[key]["start"], L[key]["end"]
                if t0 <= t <= t1 + 0.5:
                    u = (t - t0) / max(0.5, t1 - t0 + 0.5)
                    line = -200 + u * 1700
                    proj_ = self.wxy[:, 0] * 0.55 + self.wxy[:, 1] * 0.85 - 900
                    gl = np.exp(-((proj_ - line) / 70) ** 2)
                    fill[1:] += gl[:, None] * np.array([90, 120, 220], np.float32)
        self.tcol_launch = np.array([(255, 196, 0), (255, 64, 129)], np.uint8)
        if "conquista" in L:  # EJEMPLO ilustrativo (no son votos reales)
            a0, a1 = L["conquista"]["start"] + 0.5, L["choque"]["end"]
            if a0 <= t <= a1 + 0.4:
                wx, wy = self.wxy[:, 0], self.wxy[:, 1]
                ax, ay = self.demo[0] - 30, self.demo[1] + 5
                bx, by = self.demo[0] + 95, self.demo[1] - 15
                c0 = L["choque"]["start"]
                va = 22 * out3((t - a0) / max(0.5, c0 - a0 - 0.3))
                vb = 34 * out3((t - c0 - 0.2) / 2.4) if t > c0 else 0
                self.demo_votes = (int(round(va)), int(round(vb)))
                ra, rb = 10.5 * math.sqrt(max(va, 0.01)), 10.5 * math.sqrt(max(vb, 0.01))
                da = np.hypot(wx - ax, wy - ay) / max(ra, 1e-3)
                db = np.hypot(wx - bx, wy - by) / max(rb, 1e-3) if vb > 0 else np.full_like(da, 9)
                A = (da <= 1) & (da <= db)
                B = (db <= 1) & (db < da)
                own = owner[1:]
                own[A] = 0
                own[B] = 1
                fill[1:][A] = np.array([255, 196, 0], np.float32) * (0.85 + 0.15 * self.noise[1:][A, None])
                fill[1:][B] = np.array([255, 64, 129], np.float32) * (0.85 + 0.15 * self.noise[1:][B, None])
                self.demo_pos = ((ax, ay), (bx, by))

    # ── fondo ──
    def bg(self, t):
        if not hasattr(self, "_grad"):
            y = np.linspace(0, 1, H)[:, None, None]
            top, bot = np.array([16, 10, 44], np.float32), np.array([44, 18, 92], np.float32)
            self._grad = (top * (1 - y) + bot * y) * np.ones((1, W, 1), np.float32)
            self._xx = np.linspace(-1, 1, W)[None, :]
            self._yy = np.linspace(0, 1, H)[:, None]
        img = self._grad.copy()
        for k, (sp, ph, col) in enumerate([(0.3, 0.0, (110, 50, 210)), (0.22, 2.1, (30, 70, 190))]):
            cx = 0.6 * math.sin(t * sp + ph)
            beam = np.exp(-((self._xx - cx - 0.3 * (self._yy - 0.5)) ** 2) / 0.06) * (0.3 + 0.2 * math.sin(t * 0.8 + k))
            img += beam[..., None] * np.array(col, np.float32) * 0.45
        return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

    # ── texto ──
    def text(self, d, xy, s, size, fill=WHITE, style="Black", anchor="mm", stroke=0, stroke_fill=INK):
        d.text(xy, s, font=font(style, size), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)

    def header(self, img, d, t):
        ep = self.st["episodio"]
        a = out3((t - 0.2) / 0.5) if not self.launch else out3((t - (self.L["intro"]["end"] - 0.2)) / 0.5)
        if a <= 0:
            return
        y = HEADER_Y - (1 - a) * 160
        f = font("Black", 36)
        label = "TU PUEBLO CONQUISTA ESPAÑA"
        w = d.textlength(label, font=f)
        x0 = 540 - (w + 170) / 2  # pastilla entera (EP. + título) centrada: 118 ≤ x ≤ 962
        d.rounded_rectangle([x0, y - 36, x0 + w + 170, y + 36], 36, fill=(20, 12, 48, 235), outline=YEL, width=4)
        d.rounded_rectangle([x0 + 4, y - 32, x0 + 132, y + 32], 32, fill=YEL)
        self.text(d, (x0 + 68, y + 1), f"EP.{ep}", 32, INK, "Black")
        self.text(d, (x0 + 150 + w / 2, y + 1), label, 36, WHITE, "Black")

    def caption(self, img, d, t):
        """Subtítulos palabra a palabra (palabras clave en amarillo)."""
        cur = None
        for l in self.nar["lines"]:
            if l["start"] - 0.05 <= t <= l["end"] + 0.35:
                cur = l
        if cur is None:
            return
        kws = [k.lower() for k in self.kw.get(cur["key"], [])]
        words = [w for w in cur["words"] if w[1] <= t + 0.02]
        if not words:
            return
        # bloques de ~5 palabras: se muestra el bloque actual
        allw = cur["words"]
        n = len(words)
        blk = (n - 1) // 6
        show = allw[blk * 6: blk * 6 + 6]
        f = font("Black", 60)
        toks = [w[0] for w in show]
        lines, curl = [], []
        for tk in toks:
            test = " ".join(curl + [tk])
            if d.textlength(test, font=f) * 1.08 > SUB_W and curl:
                lines.append(curl)
                curl = [tk]
            else:
                curl.append(tk)
        lines.append(curl)
        lines = [ln for ln in lines if ln]
        y0 = SUB_BOTTOM - 30 - (len(lines) - 1) * 76
        k = 0
        for li, ln in enumerate(lines):
            tot = sum(d.textlength(tk, font=f) for tk in ln) + d.textlength("  ", font=f) * (len(ln) - 1)
            x = SUB_X - tot / 2
            for tk in ln:
                wi = blk * 6 + k
                k += 1
                if wi >= n:
                    break
                age = t - allw[wi][1]
                sc = 1 + 0.08 * max(0, 1 - age / 0.12)
                clean = tk.strip("¿?¡!.,:;").lower()
                col = YEL if any(clean.startswith(kw.lower()[:5]) for kw in kws if len(kw) > 2) else WHITE
                fs = font("Black", int(60 * sc))
                d.text((x + d.textlength(tk, font=f) / 2, y0 + li * 76), tk, font=fs, fill=col, anchor="mm", stroke_width=7, stroke_fill=INK)
                x += d.textlength(tk, font=f) + d.textlength("  ", font=f)

    # ── etiquetas de pueblos ──
    def labels(self, img, d, t, cam):
        self._etiquetas = []   # cajas dibujadas en este fotograma (las pruebas comprueban que no pisan los rótulos)
        if self.launch or not self.st["pueblos"]:
            return
        if t >= self.L.get("top", self.L["cta"])["start"] + 0.2:
            return  # TOP 5 y llamada final: sin rótulos sobre el mapa
        placed = list(self.reservado(t))
        nres = len(placed)
        # primero los pueblos de los que se está hablando en ese momento
        focus = [self.st["pueblos"][0]["idx"]]
        for key, who in (("rivalidad", self.st.get("_riv", ())), ("invasion", self.st.get("_inv", ())), ("salto", [self.st.get("_salto")]),
                         ("provincias", self.st.get("_prov", ()))):
            if key in self.L and self.L[key]["start"] - 0.3 <= t <= self.L[key]["end"] + 0.4:
                focus = [w for w in who if w is not None] + focus
        byidx = {p["idx"]: p for p in self.st["pueblos"]}
        cand = [byidx[i] for i in dict.fromkeys(focus) if i in byidx] + [p for p in self.st["pueblos"] if p["idx"] not in focus]
        for p in cand:
            if len(placed) - nres >= 12:
                break
            k = self.order.index(p["idx"])
            appear = self.tc[self.own_cur == k]
            t_on = appear.min() if len(appear) and appear.max() >= 0 else -1
            if not p["nuevo"]:
                t_on = -1
            if t < t_on:
                continue
            a = out3((t - t_on) / 0.4) if t_on >= 0 else 1.0
            wx, wy = self.town_world(p["idx"])
            sx, sy = cam.to_screen(wx, wy)
            if not (130 < sx < 950 and 600 < sy < 1290):
                continue
            if ZS.inseguro((sx - 9, sy - 9, sx + 9, sy + 9)):   # el punto del pueblo también, no solo su nombre
                continue                                         # (21-12: punto de Tarazona bajo los iconos)
            size = clamp(30 + 6 * cam.z + 3 * math.log1p(p["votos"]), 30, 66) * (0.6 + 0.4 * a)
            name = p["nombre"].split("/")[-1].upper()
            fw = d.textlength(name, font=font("Black", size))
            while fw > 520 and size > 26:  # nombres largos («Santa Coloma de Gramenet»): más pequeños para que quepan
                size -= 2
                fw = d.textlength(name, font=font("Black", size))
            box = None
            is_focus = p["idx"] in focus[:-1] or p["idx"] == focus[-1]
            offs = [(0, 0)]
            if is_focus:  # si choca o no cabe, se desplaza arriba/abajo o a un lado (con línea al punto)
                d1 = 1.7 * size + 100
                offs += [(0, d1), (0, -d1), (-(fw / 2 + 60), 0), (fw / 2 + 60, 0), (-(fw / 2 + 60), d1), (-(fw / 2 + 60), -d1)]
            for dx, dy in offs:
                corona = (0.35 * size + 20) if p["domina"] else 0   # la corona va encima del nombre
                bx = (sx + dx - fw / 2 - 14, sy + dy - size - 34 - corona, sx + dx + fw / 2 + 14, sy + dy + 30 + size * 0.5)
                if ZS.inseguro(bx) or bx[3] > SUB_BOTTOM - 130:  # dentro de la zona segura y sin tapar subtítulos
                    continue
                if any(not (bx[2] < q[0] or bx[0] > q[2] or bx[3] < q[1] or bx[1] > q[3]) for q in placed):
                    continue
                box, ly, lx = bx, sy + dy, sx + dx
                break
            if box is None:
                continue
            placed.append(box)
            self._etiquetas.append(box)
            col = tuple(conquista.PALETA[k % len(conquista.PALETA)])
            if (lx, ly) != (sx, sy):
                d.line([(sx, sy), (lx, ly)], fill=WHITE, width=3)
            d.ellipse([sx - 9, sy - 9, sx + 9, sy + 9], fill=WHITE, outline=INK, width=3)
            self.text(d, (lx, ly - 26), name, size, WHITE, "Black", "ms", 6, INK)
            # votos animados (cuentan desde los del episodio anterior)
            v0, v1 = p["votos_antes"], p["votos"]
            u = out3((t - max(0.5, t_on)) / 2.5)
            v = int(round(v0 + (v1 - v0) * u))
            vs = f"{miles(v)} VOTO" + ("S" if v != 1 else "")
            fv = font("Black", int(size * 0.55))
            vw = d.textlength(vs, font=fv)
            d.rounded_rectangle([lx - vw / 2 - 12, ly + 14, lx + vw / 2 + 12, ly + 14 + size * 0.7], 12, fill=col)
            d.text((lx, ly + 14 + size * 0.35), vs, font=fv, fill=INK, anchor="mm")
            if p["domina"]:
                self.crown(d, lx, ly - size - 48, size * 0.55)

    def crown(self, d, x, y, s):
        pts = [(x - s, y + s * 0.5), (x - s, y - s * 0.3), (x - s * 0.5, y + s * 0.1), (x, y - s * 0.6), (x + s * 0.5, y + s * 0.1),
               (x + s, y - s * 0.3), (x + s, y + s * 0.5)]
        d.polygon(pts, fill=YEL, outline=INK)

    # ── paneles ──
    def chips(self, img, d, t, items, t0):
        """Contadores grandes animados."""
        n = len(items)
        for i, (val, lab, col) in enumerate(items):
            a = back((t - t0 - i * 0.18) / 0.45)
            if a <= 0.01:
                continue
            cx = 540 + (i - (n - 1) / 2) * 286
            y = CHIPS_Y - (1 - a) * 80
            d.rounded_rectangle([cx - 136, y - 66, cx + 136, y + 66], 26, fill=(18, 10, 44, 230), outline=col, width=4)
            self.text(d, (cx, y - 14), val, fit_size(d, val, 56, 240), col, "Black")
            self.text(d, (cx, y + 38), lab, fit_size(d, lab, 22, 240, "ExtraBold"), (210, 200, 240), "ExtraBold")

    def top5(self, img, d, t, t0):
        P = self.st["pueblos"][:5]
        a = out3((t - t0) / 0.5)
        x0 = 118 - (1 - a) * 40   # entra con un deslizamiento corto: nunca asoma fuera de la zona segura
        y0 = 785  # panel 744×560 entre x=118 y x=862 (iconos a la derecha) e y=695-1255, sin tocar subtítulos
        PW = 744
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(lay)
        dl.rounded_rectangle([x0, y0 - 90, x0 + PW, y0 + 5 * 92 + 10], 34, fill=(16, 9, 40, 235), outline=YEL, width=5)
        img.alpha_composite(lay)
        self.text(d, (x0 + PW / 2, y0 - 45), "TOP 5", 50, YEL, "Black")
        rows = top_rows(self.st["pueblos"])
        for i in range(5):
            b = back((t - t0 - 0.3 - i * 0.14) / 0.4)
            if b <= 0.01:
                continue
            y = y0 + 20 + i * 92 + (1 - b) * 40
            row = rows[i] if i < len(rows) else None
            if row is None and any(r[0] == "grupo" for r in rows):
                continue  # tras un empate múltiple no quedan puestos libres
            if row and row[0] == "grupo":  # empate que no cabe: una fila resumen
                _, puesto, n, v = row
                self.text(d, (x0 + 60, y + 30), f"={puesto}", 46, WHITE, "Black")
                self.text(d, (x0 + 120, y + 18), f"{n} PUEBLOS EMPATADOS", fit_size(d, f"{n} PUEBLOS EMPATADOS", 36, 440), YEL, "Black", "lm")
                self.text(d, (x0 + 120, y + 54), "¡un voto más y los adelantas!", 22, (190, 180, 230), "SemiBold", "lm")
                self.text(d, (x0 + PW - 90, y + 30), miles(v), 42, YEL, "Black", "rm")
                continue
            p = row[1] if row else None
            self.text(d, (x0 + 60, y + 30), f"{p['puesto'] if p else i + 1}", 52, WHITE, "Black")
            if p:
                k = self.order.index(p["idx"])
                col = tuple(conquista.PALETA[k % len(conquista.PALETA)])
                d.ellipse([x0 + 110, y + 12, x0 + 146, y + 48], fill=col)
                name = p["nombre"].split("/")[-1]
                name = name if len(name) < 20 else name[:19] + "…"
                self.text(d, (x0 + 166, y + 18), name, fit_size(d, name, 38, 400), WHITE, "Black", "lm")
                self.text(d, (x0 + 166, y + 54), p["provincia"].split("/")[-1], 22, (190, 180, 230), "SemiBold", "lm")
                self.text(d, (x0 + PW - 90, y + 30), miles(p["votos"]), 42, col, "Black", "rm")
                self.move_icon(d, x0 + PW - 46, y + 30, p)
            else:
                self.text(d, (x0 + 166, y + 30), "¿TU PUEBLO?", 38, (150, 140, 200), "Black", "lm")
                self.text(d, (x0 + PW - 90, y + 30), "0", 42, (150, 140, 200), "Black", "rm")

    def move_icon(self, d, x, y, p):
        if p["nuevo"]:
            self.text(d, (x, y), "NEW", 22, (90, 230, 120), "Black")
            return
        dlt = (p["puesto_antes"] or 99) - p["puesto"]
        if dlt > 0:
            d.polygon([(x - 16, y + 10), (x + 16, y + 10), (x, y - 14)], fill=(90, 230, 120))
        elif dlt < 0:
            d.polygon([(x - 16, y - 10), (x + 16, y - 10), (x, y + 14)], fill=(255, 80, 80))
        else:
            d.rectangle([x - 14, y - 4, x + 14, y + 4], fill=(170, 170, 200))

    def fondo_portada(self):
        """Fondo limpio para la portada: el mapa conquistado al final del episodio, encuadrado entero."""
        t = self.duration - 0.1
        img = self.bg(t)
        fill, owner, ocol = self.colors(t)
        img.alpha_composite(mapa.render(mapa.Camera(*FULL), fill, owner, ocol))
        with ZS.exento():
            mapa.canarias_box(mapa.Camera(*FULL), ImageDraw.Draw(img))
        return img.convert("RGB")

    # ── fotograma ──
    def frame(self, t):
        img = self.bg(t)
        cam = self.camera(t)
        fill, owner, ocol = self.colors(t)
        layer = mapa.render(cam, fill, owner, ocol)
        img.alpha_composite(layer)
        d = ImageDraw.Draw(img)
        with ZS.exento():  # el recuadro de Canarias es parte del mapa: se mueve con la cámara
            mapa.canarias_box(cam, d)
        if self.launch:
            self.launch_overlay(img, d, t, cam)
        else:
            self.labels(img, d, t, cam)
            self.episode_overlay(img, d, t, cam)
        self.header(img, d, t)
        self.caption(img, d, t)
        if not self.launch and 2.0 <= t < self.L["cta"]["start"]:
            self.comenta(d, t)
        else:
            self.text(d, (540, BRAND_Y), "N I V E L   O C U L T O", 24, (190, 170, 240), "ExtraBold")
        return img.convert("RGB")

    def comenta(self, d, t):
        """Dic-2026: «Comenta tu pueblo» visible desde el segundo 2 (la mayoría se va hacia el segundo 8)."""
        a = back((t - 2.0) / 0.35)
        txt = "COMENTA TU PUEBLO Y PROVINCIA"
        f = font("Black", 28)
        w = d.textlength(txt, font=f) * a
        pul = 1 + 0.03 * math.sin(t * 5)
        d.rounded_rectangle([540 - w / 2 - 24 * pul, BRAND_Y - 24, 540 + w / 2 + 24 * pul, BRAND_Y + 24], 24, fill=PINK, outline=WHITE, width=3)
        if a > 0.6:
            self.text(d, (540, BRAND_Y + 1), txt, 28, WHITE, "Black")

    def episode_overlay(self, img, d, t, cam):
        L, st = self.L, self.st
        tit = (st.get("_titular") or ("",))[0]
        if self.rotulo(tit) and t < L["intro"]["end"] + 0.3:
            a = back((t - 0.05) / 0.4)
            txt, col = self.rotulo(tit)
            self.text(d, (540, 520), txt, fit_size(d, txt, int(110 * a) + 1, 700), col, "Black", "mm", 8, INK)
        elif t < L["intro"]["end"] + 0.3:
            self.chips(img, d, t, [(f"+{miles(st['votos_nuevos'])}", "VOTOS NUEVOS", YEL), (miles(len(st["pueblos"])), "PUEBLOS", (120, 220, 255)),
                                   (f"{st['conquistado']:.1f}%".replace(".", ","), "CONQUISTADO", PINK)], 0.4)
        if "provincias" in L and L["provincias"]["start"] - 0.1 <= t <= L["provincias"]["end"] + 0.3:
            from collections import Counter
            cnt = Counter(p["provincia"] for p in st["pueblos"]).most_common()
            n = cnt[0][1]
            items = [(str(c), pv.split("/")[-1].upper(), col) for (pv, c), col in zip([x for x in cnt if x[1] == n][:3], (YEL, (120, 220, 255), PINK))]
            self.chips(img, d, t, items, L["provincias"]["start"])
        for key in ("rivalidad", "invasion"):
            if key in L and L[key]["start"] - 0.1 <= t <= L[key]["end"] + 0.3:
                a = back((t - L[key]["start"]) / 0.4)
                txt, col = self.rotulo(key)
                self.text(d, (540, 520), txt, fit_size(d, txt, int(110 * a) + 1, 700), col, "Black", "mm", 8, INK)
        if "top" in L and L["top"]["start"] <= t <= L["cta"]["start"] - 0.05:
            self.top5(img, d, t, L["top"]["start"])
        if t >= L["cta"]["start"]:
            self.cta(img, d, t, L["cta"]["start"])

    def rotulo(self, key):
        """Rótulo grande de la noticia: el mismo grito que dice la voz (no siempre «¡INVASIÓN!») o los votos del salto."""
        st = self.st
        if key == "rivalidad":
            return "VS", YEL
        if key == "invasion":
            frase = next((t for k, t, _ in self.script if k in ("invasion", "intro") and t.startswith("¡")), "")
            for grito in ("¡Frontera rota!", "¡Ataque!", "¡Invasión!"):
                if frase.startswith(grito):
                    return grito.upper(), (255, 80, 80)
            return "¡INVASIÓN!", (255, 80, 80)
        if key == "salto" and st.get("_salto") is not None:
            s = self.P(st["_salto"])
            return f"+{miles(s['votos'] - s['votos_antes'])} VOTOS", (90, 230, 120)
        return None

    def reservado(self, t):
        """Zonas que ocupan en ese instante los rótulos grandes y los contadores: ahí no se ponen etiquetas de pueblos
        (14-12: «ESTELLA-LIZARRA» y «HARO» quedaban debajo de «¡INVASIÓN!» en el primer segundo)."""
        L, st = self.L, self.st
        cajas = []
        tit = (st.get("_titular") or ("",))[0]
        if t < L["intro"]["end"] + 0.3:
            cajas.append((60, 430, 1020, 610) if self.rotulo(tit) else (90, CHIPS_Y - 90, 990, CHIPS_Y + 90))
        for key in ("rivalidad", "invasion"):
            if key in L and L[key]["start"] - 0.1 <= t <= L[key]["end"] + 0.3:
                cajas.append((60, 430, 1020, 610))
        if "provincias" in L and L["provincias"]["start"] - 0.1 <= t <= L["provincias"]["end"] + 0.3:
            cajas.append((90, CHIPS_Y - 90, 990, CHIPS_Y + 90))
        return cajas

    def cta(self, img, d, t, t0):
        a = back((t - t0) / 0.45)
        if a <= 0.01:
            return
        y = 470
        self.text(d, (540, y), "COMENTA", int(110 * a) + 1, YEL, "Black", "mm", 9, INK)
        self.text(d, (540, y + 100), "TU PUEBLO + PROVINCIA", int(52 * a) + 1, WHITE, "Black", "mm", 7, INK)
        bob = 14 * math.sin(t * 7)
        ay = 690 + bob
        if a > 0.5:
            d.polygon([(500, ay - 30), (580, ay - 30), (580, ay + 10), (620, ay + 10), (540, ay + 70), (460, ay + 10), (500, ay + 10)], fill=YEL, outline=INK)
        nxt = f"EPISODIO {self.st['episodio'] + 1}" + (": LAS PRIMERAS CONQUISTAS" if self.launch else "")
        b = out3((t - t0 - 0.6) / 0.4)
        if b > 0:
            f = font("Black", 36)
            w = d.textlength(nxt, font=f)
            d.rounded_rectangle([540 - w / 2 - 30, 800 - 34, 540 + w / 2 + 30, 800 + 34], 34, fill=PINK)
            self.text(d, (540, 800), nxt, 36, WHITE, "Black")

    def launch_overlay(self, img, d, t, cam):
        L = self.L
        if "conquista" not in L:  # episodio sin votos (no lanzamiento)
            if t >= L["cta"]["start"]:
                self.cta(img, d, t, L["cta"]["start"])
            return
        # título de entrada
        te = L["intro"]["end"]
        if t < te + 0.5:
            a = back((t - 0.15) / 0.45)
            fade = 1 - clamp((t - te) / 0.5)
            if a > 0.01 and fade > 0:
                lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                dl = ImageDraw.Draw(lay)
                dl.text((540, 700), "TU PUEBLO", font=font("Black", int(130 * a) + 1), fill=WHITE + (int(255 * fade),), anchor="mm", stroke_width=10, stroke_fill=INK)
                dl.text((540, 840), "CONQUISTA", font=font("Black", int(112 * a) + 1), fill=YEL + (int(255 * fade),), anchor="mm", stroke_width=10, stroke_fill=INK)
                dl.text((540, 990), "ESPAÑA", font=font("Black", int(130 * a) + 1), fill=YEL + (int(255 * fade),), anchor="mm", stroke_width=10, stroke_fill=INK)
                img.alpha_composite(lay)
        # contadores del mapa vacío
        v0, v1 = L["vacio"]["start"], L["reglas"]["start"]
        if v0 - 0.1 <= t <= v1 + 0.2:
            n = int(8131 * out3((t - v0 - 0.2) / 1.6))
            self.chips(img, d, t, [(miles(n), "MUNICIPIOS", (120, 220, 255)), ("0", "PUEBLOS", WHITE), ("0%", "CONQUISTADO", PINK)], v0 + 0.1)
            if t > v0 + 2.2:
                a = back((t - v0 - 2.2) / 0.35)
                lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                dl = ImageDraw.Draw(lay)
                dl.rounded_rectangle([540 - 270 * a, 1000 - 70 * a, 540 + 270 * a, 1000 + 70 * a], 24, fill=(255, 64, 129, 225), outline=WHITE, width=5)
                img.alpha_composite(lay.rotate(-6, center=(540, 1000)))
                lay2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
                ImageDraw.Draw(lay2).text((540, 1000), "MAPA VACÍO", font=font("Black", int(78 * a) + 1), fill=WHITE, anchor="mm")
                img.alpha_composite(lay2.rotate(-6, center=(540, 1000)))
        # el comentario (cómo se vota)
        r0, r1 = L["reglas"]["start"], L["conquista"]["start"]
        if r0 - 0.1 <= t <= r1 + 0.3:
            a = back((t - r0 - 0.4) / 0.45)
            out = clamp((t - r1) / 0.3)
            y = 1110 + (1 - a) * 500 + out * 600
            if a > 0.01:
                lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                dl = ImageDraw.Draw(lay)
                dl.rounded_rectangle([118, y - 110, 862, y + 110], 40, fill=(250, 248, 255, 245))
                dl.ellipse([142, y - 66, 234, y + 26], fill=(255, 196, 0))
                dl.text((188, y - 20), "TÚ", font=font("Black", 34), fill=INK, anchor="mm")
                dl.text((256, y - 62), "@tu_usuario", font=font("Bold", 28), fill=(120, 110, 150), anchor="lm")
                dl.text((256, y - 5), "Tu pueblo, tu provincia", font=font("Black", 42), fill=INK, anchor="lm")
                dl.text((256, y + 58), "Responder", font=font("SemiBold", 24), fill=(140, 130, 170), anchor="lm")
                # corazón
                hx, hy = 820, y - 10
                dl.ellipse([hx - 26, hy - 22, hx, hy + 4], fill=PINK)
                dl.ellipse([hx - 4, hy - 22, hx + 22, hy + 4], fill=PINK)
                dl.polygon([(hx - 26, hy - 6), (hx + 22, hy - 6), (hx - 2, hy + 26)], fill=PINK)
                img.alpha_composite(lay)
            b = back((t - r0 - 2.0) / 0.4)
            if b > 0.01 and out < 1:
                self.text(d, (540, 800), "1 COMENTARIO = 1 VOTO", int(62 * b) + 1, YEL, "Black", "mm", 8, INK)
                self.text(d, (540, 880), "(1 voto por cuenta y episodio)", int(32 * b) + 1, WHITE, "Bold", "mm", 5, INK)
        # demostración (EJEMPLO, no son votos reales)
        c0, c1 = L["conquista"]["start"] + 0.5, L["choque"]["end"] + 0.4
        if c0 <= t <= c1 and hasattr(self, "demo_pos"):
            badge = out3((t - c0) / 0.3)
            f = font("Black", 40)
            d.rounded_rectangle([540 - 150, 560, 540 + 150, 630], 35, fill=(255, 255, 255, int(235 * badge)))
            self.text(d, (540, 596), "EJEMPLO", 40, INK, "Black")
            (ax, ay), (bx, by) = self.demo_pos
            va, vb = getattr(self, "demo_votes", (0, 0))
            for (wx, wy), name, v, col in (((ax, ay), "TU PUEBLO", va, (255, 196, 0)), ((bx, by), "PUEBLO RIVAL", vb, (255, 64, 129))):
                if v <= 0:
                    continue
                sx, sy = cam.to_screen(wx, wy)
                tw = d.textlength(name, font=font("Black", 52)) + 14
                sx, _ = ZS.clamp_text(sx, sy - 40, tw, 70)  # el rótulo no entra bajo los iconos
                self.text(d, (sx, sy - 30), name, 52, WHITE, "Black", "ms", 7, INK)
                vs = f"{v} VOTOS"
                fv = font("Black", 32)
                vw = d.textlength(vs, font=fv)
                d.rounded_rectangle([sx - vw / 2 - 14, sy - 12, sx + vw / 2 + 14, sy + 34], 14, fill=col)
                d.text((sx, sy + 11), vs, font=fv, fill=INK, anchor="mm")
            # «+1» flotando
            ch = L["choque"]["start"]
            for k in range(14):
                tk = c0 + 0.2 + k * 0.22 if k < 8 else ch + 0.3 + (k - 8) * 0.3
                age = t - tk
                if 0 <= age <= 0.8:
                    src = (ax, ay) if k < 8 else (bx, by)
                    sx, sy = cam.to_screen(*src)
                    ox = ((k * 53) % 160) - 80
                    self.text(d, (sx + ox, sy - 110 - age * 120), "+1", int(48 * back(age / 0.2)) + 1, (255, 196, 0) if k < 8 else (255, 64, 129), "Black", "mm", 6, INK)
            if t >= ch + 1.2:
                a = back((t - ch - 1.2) / 0.4)
                self.text(d, (540, 760), "VS", int(120 * a) + 1, YEL, "Black", "mm", 9, INK)
        # TOP 5 vacío
        if L["top"]["start"] <= t <= L["cta"]["start"] - 0.05:
            self.top5(img, d, t, L["top"]["start"] + 0.2)
        if t >= L["cta"]["start"]:
            self.cta(img, d, t, L["cta"]["start"])

    # ── audio (montaje.py) ──
    def music_plan(self):
        L = self.nar["lines"]
        p = [(0, 0.55)]
        for l in L:
            p.append((l["start"], 0.7 if l["key"] in ("intro", "cta", "choque", "invasion", "rivalidad") else 0.55))
        return p + [(self.duration, 0.4)]

    def sfx_events(self):
        ev = []
        L = self.L
        ev.append((0.15, "boom", 0.6))
        ev.append((0.1, "riser", 0.25))
        if self.launch and "conquista" in L:
            c0 = L["conquista"]["start"] + 0.5
            for k in range(8):
                ev.append((c0 + 0.2 + k * 0.22, "pop", 0.35))
            for k in range(6):
                ev.append((L["choque"]["start"] + 0.3 + k * 0.3, "pop", 0.35))
            ev.append((L["choque"]["start"] + 1.2, "boom", 0.45))
            ev.append((L["vacio"]["start"] + 2.2, "click", 0.5))
            ev.append((L["reglas"]["start"] + 2.0, "shimmer", 0.4))
        if not self.launch:
            ts = sorted(self.tc[self.tc >= 0])
            for k in range(0, len(ts), max(1, len(ts) // 18)):
                ev.append((ts[k], "drip", 0.18))
            for key in ("invasion", "rivalidad"):
                if key in L:
                    ev.append((L[key]["start"], "boom", 0.45))
        if "top" in L:
            for i in range(5):
                ev.append((L["top"]["start"] + 0.5 + i * 0.14, "tick", 0.8))
        ev.append((L["cta"]["start"], "shimmer", 0.5))
        return ev


VIDEO = Video
MOOD = "epico"
BPM = 112

_V = None


def _init(nar, temporada, ep):
    global _V
    _V = Video(nar, temporada, ep)


def _render(args):
    k, out = args
    _V.frame(k / FPS).save(os.path.join(out, f"f{k:05d}.jpg"), quality=92)
    return k


if __name__ == "__main__":
    cmd = sys.argv[1]
    temporada, ep = sys.argv[2], int(sys.argv[3])
    if cmd == "guion":
        st = conquista.estado(temporada, ep)
        g = guion(st)
        json.dump({"guion": [[k, txt] for k, txt, _ in g], "pausas": {k: (0.45 if k in ("intro",) else 0.3) for k, _, _ in g}},
                  open(sys.argv[4], "w"), ensure_ascii=False, indent=1)
        print("\n".join(f"[{k}] {txt}" for k, txt, _ in g))
        sys.exit()
    nard, out = sys.argv[4], sys.argv[5]
    nar = json.load(open(os.path.join(nard, "narracion.json"), encoding="utf-8"))
    os.makedirs(out, exist_ok=True)
    only = [float(x) for x in os.environ.get("SOLO", "").split(",") if x]
    mapa.raster()
    if only:
        v = Video(nar, temporada, ep)
        for ts in only:
            v.frame(ts).save(os.path.join(out, f"t{ts:05.1f}.jpg"), quality=90)
        sys.exit()
    v = Video(nar, temporada, ep)
    n = int(v.duration * FPS)
    with Pool(4, _init, (nar, temporada, ep)) as p:
        for k in p.imap_unordered(_render, [(k, out) for k in range(n)], chunksize=6):
            if k % 300 == 0:
                print("frame", k, "/", n, flush=True)
    print("frames listos", n)
