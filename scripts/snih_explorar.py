"""Exploración única del SNIH (paso 2): busca la estación de Puerto Pilcomayo y prueba
las consultas de datos actuales y últimos registros. Guarda las respuestas en la rama snih-explorar.
Solo biblioteca estándar."""
import datetime as dt
import json
import pathlib
import urllib.request

BASE = "https://snih.hidricosargentina.gob.ar/"
OUT = pathlib.Path("explorar")
OUT.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (rioclorinda.github.io; lectura de la estacion Puerto Pilcomayo)"


def metodo(ruta, cuerpo):
    req = urllib.request.Request(BASE + ruta, data=(json.dumps(cuerpo) if cuerpo is not None else "").encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA,
                                          "Accept": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def guardar(nombre, obj):
    (OUT / nombre).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


est = metodo("Filtros.aspx/LeerEstaciones", None)
lista = est.get("d") or []
print("estaciones:", len(lista))
if lista:
    print("campos de una estación:", list(lista[0].keys()))
cands = [e for e in lista if "PILCOMAYO" in json.dumps(e, ensure_ascii=False).upper()
         or "CLORINDA" in json.dumps(e, ensure_ascii=False).upper()]
guardar("estaciones_pilcomayo.json", cands)
for e in cands:
    print("CANDIDATA:", json.dumps(e, ensure_ascii=False)[:400])

try:
    cod = metodo("MuestraDatos.aspx/LeerCodigosMedicion", None)
    guardar("codigos_medicion.json", cod)
    print("códigos de medición:", len(cod.get("d") or []))
except Exception as ex:
    print("ERROR códigos", ex)

hoy = dt.date.today()
for e in cands:
    c = str(e.get("Codigo"))
    try:
        act = metodo("MuestraDatos.aspx/LeerDatosActuales", {"estacion": c})
        guardar(f"actuales_{c}.json", act)
        print("ACTUALES", c, json.dumps(act, ensure_ascii=False)[:600])
        for m in ((act.get("d") or {}).get("Mediciones") or []):
            cm = m.get("Codigo")
            try:
                ult = metodo("MuestraDatos.aspx/LeerUltimosRegistros",
                             {"fechaDesde": str(hoy - dt.timedelta(days=3)), "fechaHasta": str(hoy),
                              "estacion": c, "codigo": str(cm)})
                guardar(f"ultimos_{c}_{cm}.json", ult)
                print("ULTIMOS", c, cm, json.dumps(ult, ensure_ascii=False)[:600])
            except Exception as ex:
                print("ERROR últimos", c, cm, ex)
    except Exception as ex:
        print("ERROR actuales", c, ex)
