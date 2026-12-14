"""NIVEL OCULTO · Lanzador de los formatos de reto añadidos después (módulos independientes).

`retos.py` y `revisar_reto.py` no se tocan: este lanzador los carga tal cual, les añade los formatos nuevos de
`retos_nuevos.py` («¿Qué provincia falta?» y «Ordena de mayor a menor») y repite su misma línea de órdenes.

    python retos_extra.py guion   <reto.json> <guion.json>
    python retos_extra.py frames  <voz/> <frames/>
    python retos_extra.py portada <reto.json> <portada.jpg>
    python retos_extra.py revisar <reto.json> [<voz/> --asr --informe x.md]   (= revisar_reto.py con los formatos)

El workflow «Render retos» usa este lanzador solo para los tipos de `TIPOS`; los demás siguen con `retos.py`.
"""
from __future__ import annotations

import json
import os
import runpy
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import retos  # noqa: E402  el motor de siempre, sin cambios
import retos_nuevos  # noqa: E402

retos_nuevos.instalar(retos)
TIPOS = ("falta", "ordenar")


def frames(voz, out):
    """Igual que `retos.py frames`, pero con el módulo ya ampliado (los procesos hijos lo heredan al bifurcarse)."""
    nar = json.load(open(os.path.join(voz, "narracion.json"), encoding="utf-8"))
    v = retos.Video(nar)
    os.makedirs(out, exist_ok=True)
    only = [float(x) for x in os.environ.get("SOLO", "").split(",") if x]
    if only:
        for ts in only:
            v.frame(ts).save(os.path.join(out, f"t{ts:05.1f}.jpg"), quality=90)
        return
    n = int(v.duration * retos.FPS)
    with Pool(4, retos._init, (nar,)) as p:
        for k in p.imap_unordered(retos._render, [(k, out) for k in range(n)], chunksize=8):
            if k % 300 == 0:
                print("frame", k, "/", n, flush=True)
    print("frames listos", n)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "portada":
        retos.portada(json.load(open(sys.argv[2], encoding="utf-8")), sys.argv[3])
    elif cmd == "guion":
        r = json.load(open(sys.argv[2], encoding="utf-8"))
        json.dump(retos.guion(r), open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    elif cmd == "frames":
        frames(sys.argv[2], sys.argv[3])
    elif cmd == "revisar":   # revisar_reto.py importa `retos`: recibe el módulo ya ampliado
        sys.argv = ["revisar_reto.py"] + sys.argv[2:]
        runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "revisar_reto.py"), run_name="__main__")
    else:
        sys.exit(f"orden desconocida: {cmd}")
