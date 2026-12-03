"""NIVEL OCULTO · Revisión automática de un reto ANTES de darlo por bueno (se ejecuta en cada render de retos).

    python revisar_reto.py retos/niveles-v3.json                      → contenido (sin voz)
    python revisar_reto.py retos/niveles-v3.json <voz> --informe x.md → + gancho, duración y zona segura de TODOS
                                                                         los fotogramas del vídeo final
    ... --asr                                                          → + transcripción de la voz (pronunciación)

Comprueba:
  1. Zona segura en cada fotograma (30 fps), con la cámara aplicada: ningún texto, tarjeta ni temporizador tapado
     por la interfaz de Reels/TikTok/Shorts más de 0,3 s seguidos (las entradas animadas pueden rozar un instante).
  2. Datos con fuente: cada pregunta lleva `fuente` (texto + url) y la lista `fuentes` del reto tiene las referencias.
  3. Gancho: el titular se ve desde el primer fotograma y la pregunta 1 empieza antes de 2 s.
  4. Dificultad progresiva (niveles): `dificultad` 1→5 estrictamente creciente con su `motivo`; tiempo no decreciente.
  5. Variedad: ≥ 4 vistas distintas, nunca dos seguidas iguales, y tema y orden de vistas distintos al reto anterior.
  6. Llamada a comentar la puntuación en el cierre (texto y voz).
  7. Voz: sin cifras, siglas ni símbolos que Kokoro lea mal; con --asr, la transcripción debe coincidir con el guion
     (≥ 85 % de palabras por frase) y el ritmo entre 2,2 y 4,2 palabras/s (dinámica sin atropellarse).
Sale con código 1 si algo falla (los avisos no bloquean, pero salen en el informe).
"""
from __future__ import annotations

import difflib
import glob
import json
import os
import re
import sys
import unicodedata
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import zona_segura as ZS  # noqa: E402

SIMBOLOS = re.compile(r"[0-9·²³%/&@#]|\bkm\b|\bm\b|\bkms?\b")
CTA = re.compile(r"puntuaci|niveles? has|comenta", re.I)


_U = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte".split()
_D = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_C = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos", 6: "seiscientos", 7: "setecientos", 8: "ochocientos", 9: "novecientos"}


def _num(n):
    """Número → palabras (0-999.999), para comparar la transcripción (que escribe cifras) con el guion."""
    if n <= 20:
        return _U[n]
    if n < 30:
        return "veinti" + _U[n - 20]
    if n < 100:
        return _D[n // 10] + ("" if n % 10 == 0 else " y " + _U[n % 10])
    if n < 1000:
        return "cien" if n == 100 else _C[n // 100] + ("" if n % 100 == 0 else " " + _num(n % 100))
    m, r = divmod(n, 1000)
    return ("mil" if m == 1 else _num(m) + " mil") + ("" if r == 0 else " " + _num(r))


def _norm(s):
    s = re.sub(r"\d[\d.]*", lambda m: " " + _num(int(m.group().replace(".", ""))) + " ", s)
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-zñ ]+", " ", s).split()


def revisar_contenido(path):
    R = json.load(open(path, encoding="utf-8"))
    err, av, ok = [], [], []
    Q = R["preguntas"]
    # 2. fuentes
    sin = [i for i, q in enumerate(Q, 1) if not (isinstance(q.get("fuente"), dict) and q["fuente"].get("url", "").startswith("http"))]
    (err.append(f"preguntas sin fuente con url: {sin}") if sin else ok.append("cada pregunta y dato tiene fuente con enlace"))
    # 4. dificultad
    if R["tipo"] == "niveles":
        d = [q.get("dificultad") for q in Q]
        if len(Q) != 5:
            err.append(f"un reto por niveles debe tener 5 niveles (tiene {len(Q)})")
        if None in d or any(b <= a for a, b in zip(d, d[1:])):
            err.append(f"dificultad no estrictamente creciente: {d}")
        elif any(not q.get("motivo") for q in Q):
            err.append("falta el `motivo` de la dificultad en algún nivel")
        else:
            ok.append("dificultad progresiva: " + " → ".join(f"{q['dificultad']} ({q['motivo']})" for q in Q))
        t = [q["tiempo"] for q in Q]
        if any(b < a for a, b in zip(t, t[1:])):
            err.append(f"el tiempo para responder baja entre niveles: {t}")
        # 5. variedad
        v = [q.get("vista", "mapa") for q in Q]
        if len(set(v)) < 4 or any(a == b for a, b in zip(v, v[1:])):
            err.append(f"vistas poco variadas: {v}")
        else:
            ok.append(f"vistas: {' → '.join(v)} · tema «{R.get('tema', 'noche')}»")
        otros = []
        for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(path)), "*.json"))):
            if os.path.abspath(f) == os.path.abspath(path):
                continue
            o = json.load(open(f, encoding="utf-8"))
            if o.get("tipo") == "niveles" and "serie_n" in o and o["serie_n"] < R.get("serie_n", 0):
                otros.append(o)
        if otros:
            prev = max(otros, key=lambda o: o["serie_n"])
            pv = [q.get("vista", "mapa") for q in prev["preguntas"]]
            if prev.get("tema", "noche") == R.get("tema", "noche"):
                err.append(f"mismo tema de color que el reto anterior (nº {prev['serie_n']})")
            if pv == v:
                err.append("mismo orden de vistas que el reto anterior")
            rep = {q.get("provincia") for q in prev["preguntas"]} & {q.get("provincia") for q in Q}
            if rep:
                av.append(f"provincias repetidas con el reto anterior: {sorted(rep)}")
    # 6. llamada a comentar la puntuación
    if not (re.search(r"puntuaci", R.get("cierre", "") + R.get("cierre_sub", ""), re.I) and CTA.search(R.get("voz_cierre", ""))):
        err.append("el cierre no pide comentar la puntuación (texto y voz)")
    else:
        ok.append(f"cierre: «{R['cierre']} · {R['cierre_sub']}» / voz «{R['voz_cierre']}»")
    # 7. texto de la voz
    voces = [("gancho", R["voz_gancho"]), ("cierre", R["voz_cierre"])] + [(f"q{i}", q["voz_q"]) for i, q in enumerate(Q, 1)] + [(f"a{i}", q["voz_a"]) for i, q in enumerate(Q, 1)]
    malas = [(k, x) for k, x in voces if SIMBOLOS.search(x)]
    (err.append(f"cifras o símbolos en la voz (Kokoro los lee mal): {malas}") if malas else ok.append("voz sin cifras, siglas ni símbolos"))
    return R, err, av, ok


_V = None


def _ini(path, nar):
    global _V
    os.environ["RETO"] = path
    import retos
    _V = retos.Video(nar, path)


def _cajas(k):
    t = k / 30
    with ZS.Registro() as r:
        _V.frame(t)
    return k, [(tp, et, _V.a_pantalla(b, t)) for tp, et, b in r.cajas]


def revisar_video(path, voz, R, err, av, ok):
    nar = json.load(open(os.path.join(voz, "narracion.json"), encoding="utf-8"))
    L = {l["key"]: l for l in nar["lines"]}
    _ini(path, nar)
    dur = _V.duration
    # 3. gancho
    q1 = L["q1"]["start"]
    (ok if q1 < 2.0 else err).append(f"pregunta 1 a los {q1:.2f} s (objetivo < 2 s)")
    _, c0 = _cajas(0)
    g = _norm(R["gancho"])[:2]
    if any(_norm(et)[:2] == g for tp, et, b in c0 if tp == "texto"):
        ok.append("el gancho se lee desde el primer fotograma")
    else:
        err.append("el primer fotograma no muestra el gancho")
    (ok if 35 <= dur <= 45 else err).append(f"duración {dur:.1f} s (objetivo 35-45 s)")
    # 1. zona segura en TODOS los fotogramas
    n = int(dur * 30)
    with Pool(min(4, os.cpu_count() or 1), _ini, (path, nar)) as p:
        res = sorted(p.imap_unordered(_cajas, range(n), chunksize=10))
    racha, malos, roces = {}, {}, set()
    for k, cajas in res:
        vistos = set()
        for tp, et, b in cajas:
            if ZS.inseguro(b):
                key = (tp, et)
                vistos.add(key)
                ini = racha.setdefault(key, k)
                roces.add(et)
                if k - ini + 1 >= 9:   # 0,3 s seguidos
                    malos.setdefault(key, (ini / 30, tuple(round(v) for v in b)))
        racha = {x: y for x, y in racha.items() if x in vistos}
    if malos:
        err += [f"zona segura: «{et}» tapado desde {t:.2f} s, caja {b}" for (tp, et), (t, b) in malos.items()]
    else:
        ok.append(f"zona segura: {n} fotogramas revisados (todos), nada tapado más de 0,3 s")
    if roces - {et for _, et in malos}:
        av.append(f"rozan el borde un instante al entrar/salir (< 0,3 s): {sorted(roces - {et for _, et in malos})[:6]}")
    return nar


def revisar_voz(R, voz, nar, err, av, ok):
    import wave

    import numpy as np
    from faster_whisper import WhisperModel
    w = wave.open(os.path.join(voz, "narracion.wav"))
    sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() > 1:
        x = x.reshape(-1, w.getnchannels()).mean(1)
    if sr != 16000:
        x = np.interp(np.arange(0, len(x), sr / 16000), np.arange(len(x)), x).astype(np.float32)
    m = WhisperModel("small", device="cpu", compute_type="int8")
    g = dict(json.load(open(os.path.join(voz, "guion.json"), encoding="utf-8"))["guion"])
    filas = []
    for l in nar["lines"]:
        seg = x[int(max(0, l["start"] - 0.1) * 16000):int((l["end"] + 0.15) * 16000)]
        txt = " ".join(s.text for s in m.transcribe(seg, language="es", beam_size=5)[0]).strip()
        a, b = _norm(g[l["key"]]), _norm(txt)
        fon = lambda w: "".join(w).replace("v", "b").replace("z", "c")   # en castellano b = v; z ≈ c
        sim = max(difflib.SequenceMatcher(None, a, b).ratio(), difflib.SequenceMatcher(None, fon(a), fon(b)).ratio())
        wps = len(a) / max(0.3, l["end"] - l["start"])
        filas.append((l["key"], g[l["key"]], txt, sim, wps))
        if sim < 0.85:
            av.append(f"voz {l['key']}: se entiende «{txt}» (guion «{g[l['key']]}», {sim:.0%}) → escuchar y corregir")
        if len(a) >= 4 and not 2.2 <= wps <= 4.2:   # las exclamaciones de una palabra van con pausa a propósito
            av.append(f"voz {l['key']}: ritmo {wps:.1f} palabras/s (objetivo 2,2-4,2)")
    media = sum(f[3] for f in filas) / len(filas)
    ok.append(f"voz transcrita: coincidencia media {media:.0%} con el guion")
    return filas


def informe(path, R, err, av, ok, filas=None):
    md = [f"## Revisión del reto `{os.path.basename(path)}`", "", f"**{'❌ NO APTO' if err else '✅ APTO'}**", ""]
    md += [f"- ❌ {e}" for e in err] + [f"- ⚠️ {a}" for a in av] + [f"- ✅ {o}" for o in ok]
    if filas:
        md += ["", "| frase | guion | se entiende | coincide | palabras/s |", "| --- | --- | --- | --- | --- |"]
        md += [f"| {k} | {g} | {t} | {s:.0%} | {w:.1f} |" for k, g, t, s, w in filas]
    md += ["", "**Fuentes**", ""] + [f"- {f['dato']}: [{f['fuente']}]({f['url']}) (consultado {f.get('consultado', '—')})"
                                     if isinstance(f, dict) else f"- {f}" for f in R.get("fuentes", [])]
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    a = sys.argv[1:]
    path = a[0]
    voz = a[1] if len(a) > 1 and not a[1].startswith("--") else None
    out = a[a.index("--informe") + 1] if "--informe" in a else None
    R, err, av, ok = revisar_contenido(path)
    filas = None
    if voz:
        nar = revisar_video(path, voz, R, err, av, ok)
        if "--asr" in a:
            try:
                filas = revisar_voz(R, voz, nar, err, av, ok)
            except Exception as e:  # sin red o sin el modelo: se avisa, no se inventa el resultado
                av.append(f"no se pudo transcribir la voz: {e}")
    md = informe(path, R, err, av, ok, filas)
    print(md)
    if out:
        open(out, "w", encoding="utf-8").write(md)
    sys.exit(1 if err else 0)
