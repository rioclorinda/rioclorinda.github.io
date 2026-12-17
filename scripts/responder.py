"""Responde y cierra el issue con el resultado de scripts/parte.py.
Usa el token del propio workflow (variables TOKEN, REPO y NUM). Solo biblioteca estándar."""
import json
import os
import pathlib
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
res = {"ok": False, "msg": "No se pudo procesar el parte. Revisá el formato, por ejemplo: PILC. 7.82 C. 9 h"}
try:
    res = json.loads((RAIZ / "resultado.json").read_text(encoding="utf-8"))
except Exception:
    pass
if res.get("ok") and not (RAIZ / "publicado.ok").exists():
    res = {"ok": False, "msg": "El parte se leyó bien, pero no se pudo guardar en el sitio. Probá enviarlo de nuevo."}


def api(metodo, ruta, cuerpo):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['REPO']}/issues/{os.environ['NUM']}{ruta}",
        data=json.dumps(cuerpo).encode(), method=metodo,
        headers={"Authorization": f"Bearer {os.environ['TOKEN']}", "Accept": "application/vnd.github+json",
                 "User-Agent": "rioclorinda"})
    with urllib.request.urlopen(req, timeout=30) as r:
        r.read()


api("POST", "/comments", {"body": ("✅ " if res.get("ok") else "⚠️ ") + res["msg"]})
api("PATCH", "", {"state": "closed", "state_reason": "completed" if res.get("ok") else "not_planned"})
print(res["msg"])
