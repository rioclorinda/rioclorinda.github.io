"""Exploración única del sitio del SNIH: guarda el HTML y los scripts públicos para ver
cómo se piden los datos de una estación. Corre en GitHub Actions y deja todo en la rama snih-explorar.
Solo biblioteca estándar."""
import http.cookiejar
import pathlib
import re
import urllib.parse
import urllib.request

BASE = "https://snih.hidricosargentina.gob.ar/"
OUT = pathlib.Path("explorar")
OUT.mkdir(exist_ok=True)
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders = [("User-Agent", "Mozilla/5.0 (rioclorinda.github.io; lectura de la estacion Puerto Pilcomayo)")]


def bajar(url, nombre, data=None):
    try:
        with op.open(url, data=data, timeout=60) as r:
            b = r.read()
            (OUT / nombre).write_bytes(b)
            print("OK", r.status, r.geturl(), len(b), "->", nombre)
            return b.decode("utf-8", "replace"), r.geturl()
    except Exception as e:
        print("ERROR", url, e)
        return "", url


inicio, _ = bajar(BASE, "inicio.html")
filtros, _ = bajar(BASE + "Filtros.aspx", "filtros_sin_sesion.html")

# Scripts referenciados por las dos páginas
srcs = set()
for html in (inicio, filtros):
    srcs.update(re.findall(r'<script[^>]+src="([^"]+)"', html, re.I))
for i, s in enumerate(sorted(srcs)):
    url = urllib.parse.urljoin(BASE, s)
    if "snih.hidricosargentina.gob.ar" not in url:
        continue
    nombre = f"js_{i:02d}_" + re.sub(r"[^A-Za-z0-9_.-]", "_", url.split("/")[-1].split("?")[0])[:60]
    bajar(url, nombre)

# Formulario de aceptación de términos (solo para ver sus campos)
campos = re.findall(r'<input[^>]+>', inicio, re.I)
(OUT / "campos_inicio.txt").write_text("\n".join(campos), encoding="utf-8")
print("cookies:", [c.name for c in cj])
