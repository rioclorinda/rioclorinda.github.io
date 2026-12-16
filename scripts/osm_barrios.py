"""Lista los barrios de Clorinda que figuran en OpenStreetMap (nombre y ubicación).
Corre una sola vez en GitHub Actions y guarda osm_barrios.json en la rama datos-osm.
Solo usa la biblioteca estándar de Python."""
import json, urllib.request, urllib.parse, time

BBOX = "-25.43,-57.82,-25.24,-57.62"
Q = f"""[out:json][timeout:90];
(
  node["place"]["name"]({BBOX});
  way["place"]["name"]({BBOX});
  relation["place"]["name"]({BBOX});
  way["landuse"="residential"]["name"]({BBOX});
  relation["landuse"="residential"]["name"]({BBOX});
  relation["boundary"="administrative"]["admin_level"~"^(9|10|11)$"]({BBOX});
  way["highway"]["name"~"Belgrano"]({BBOX});
);
out tags center;"""

def overpass(q):
    for ep in ["https://overpass-api.de/api/interpreter",
               "https://overpass.kumi.systems/api/interpreter",
               "https://overpass.private.coffee/api/interpreter"]:
        for k in range(2):
            try:
                req = urllib.request.Request(ep, data=urllib.parse.urlencode({"data": q}).encode(),
                                             headers={"User-Agent": "rioclorinda.github.io (mapa de crecida)"})
                with urllib.request.urlopen(req, timeout=150) as r:
                    return json.loads(r.read())
            except Exception as e:
                print("reintento", ep, e)
                time.sleep(5)
    raise SystemExit("Overpass no responde")

r = overpass(Q)
out = []
for e in r["elements"]:
    t = e.get("tags", {})
    c = e.get("center") or {"lat": e.get("lat"), "lon": e.get("lon")}
    out.append({"tipo": e["type"], "id": e["id"], "name": t.get("name"),
                "place": t.get("place"), "landuse": t.get("landuse"),
                "admin_level": t.get("admin_level"), "highway": t.get("highway"),
                "lat": c.get("lat"), "lon": c.get("lon")})
out.sort(key=lambda x: (x["name"] or "", x["tipo"]))
json.dump(out, open("osm_barrios.json", "w"), ensure_ascii=False, indent=0)
print(len(out), "elementos")
for x in out:
    print(x["tipo"], x["name"], x["place"] or x["landuse"] or x["admin_level"] or x["highway"], x["lat"], x["lon"])
