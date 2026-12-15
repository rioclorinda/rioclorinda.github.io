"""Genera dem_sur.json: terreno al sur de la zona ya calculada (incluye Riacho Negro).
Corre una sola vez en GitHub Actions. Solo usa la biblioteca estándar de Python.
Mismo formato y misma escala que dem.json: byte = (altura - 50) * 10 - 15.
255 = agua del río, 253 = Paraguay."""
import json, math, urllib.request, urllib.parse, zlib, struct, base64, time

# Grilla actual (index.html)
W0, E0, N0, S0, GW, GH = -57.765, -57.632, -25.243, -25.385, 560, 658
DLA, DLO = (N0 - S0) / GH, (E0 - W0) / GW
UA = {"User-Agent": "rioclorinda.github.io (mapa de crecida, uso comunitario)"}

def http(url, data=None, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:
            print("reintento", k + 1, url[:80], e)
            time.sleep(5 * (k + 1))
    raise SystemExit("no se pudo bajar " + url)

def overpass(q):
    for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]:
        try:
            return json.loads(http(ep, urllib.parse.urlencode({"data": q}).encode(), tries=2))
        except SystemExit:
            continue
    raise SystemExit("Overpass no responde")

# 1) Ubicación de Riacho Negro (OpenStreetMap)
r = overpass('[out:json][timeout:60];(node["name"="Riacho Negro"]["place"](-26.0,-58.3,-25.2,-57.5););out;')
cand = [e for e in r["elements"] if e.get("type") == "node"]
print("candidatos", [(e["lat"], e["lon"], e["tags"].get("place")) for e in cand])
if not cand:
    raise SystemExit("No se encontró Riacho Negro en OpenStreetMap")
rn = min(cand, key=lambda e: abs(e["lat"] + 25.45) + abs(e["lon"] + 57.8))
RLA, RLO = rn["lat"], rn["lon"]

# 2) Grilla nueva, alineada con la actual
N = S0
S = min(RLA - 0.035, S0 - 0.03)
kW = max(0, math.ceil((W0 - (RLO - 0.05)) / DLO))
W = W0 - kW * DLO
E = E0
gh = math.ceil((N - S) / DLA); S = N - gh * DLA
gw = round((E - W) / DLO)
print("grilla", gw, "x", gh, "bbox", W, E, N, S)
if gw * gh > 1_400_000:
    raise SystemExit("zona demasiado grande")

# 3) Terreno: AWS Terrain Tiles (terrarium, z14)
Z = 14
def tx(lo): return (lo + 180) / 360 * 2 ** Z
def ty(la):
    s = math.sin(math.radians(la))
    return (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * 2 ** Z

def png(raw):
    pos, idat, w = 8, b"", 0
    while pos < len(raw):
        ln, = struct.unpack(">I", raw[pos:pos + 4]); t = raw[pos + 4:pos + 8]; d = raw[pos + 8:pos + 8 + ln]
        if t == b"IHDR": w, h, bd, ct = struct.unpack(">IIBB", d[:10])
        elif t == b"IDAT": idat += d
        pos += 12 + ln
    bpp = 4 if ct == 6 else 3
    data = zlib.decompress(idat); st = w * bpp
    out = bytearray(h * st); prev = bytearray(st); p = 0
    for y in range(h):
        f = data[p]; row = bytearray(data[p + 1:p + 1 + st]); p += 1 + st
        if f == 1:
            for i in range(bpp, st): row[i] = (row[i] + row[i - bpp]) & 255
        elif f == 2:
            for i in range(st): row[i] = (row[i] + prev[i]) & 255
        elif f == 3:
            for i in range(st): row[i] = (row[i] + ((row[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif f == 4:
            for i in range(st):
                a = row[i - bpp] if i >= bpp else 0; b = prev[i]; c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out[y * st:(y + 1) * st] = row; prev = row
    return out, w, bpp

tiles = {}
def tile(x, y):
    if (x, y) not in tiles:
        tiles[(x, y)] = png(http("https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png" % (Z, x, y)))
    return tiles[(x, y)]

el = [0.0] * (gw * gh)
for j in range(gh):
    la = N - (j + 0.5) * DLA; py = ty(la)
    for i in range(gw):
        lo = W + (i + 0.5) * DLO; px = tx(lo)
        X, Y = int(px), int(py)
        d, w, bpp = tile(X, Y)
        k = (int((py - Y) * 256) * w + int((px - X) * 256)) * bpp
        el[j * gw + i] = d[k] * 256 + d[k + 1] + d[k + 2] / 256 - 32768
print("teselas", len(tiles))

# 4) Suavizado gaussiano (sigma 1,3 celdas), igual que la grilla actual
ker = [math.exp(-(t * t) / (2 * 1.3 ** 2)) for t in range(-4, 5)]; sk = sum(ker); ker = [k / sk for k in ker]
def blur(a):
    b = [0.0] * len(a)
    for j in range(gh):
        for i in range(gw):
            s = 0.0
            for t, k in enumerate(ker):
                ii = min(gw - 1, max(0, i + t - 4)); s += a[j * gw + ii] * k
            b[j * gw + i] = s
    c = [0.0] * len(a)
    for j in range(gh):
        for i in range(gw):
            s = 0.0
            for t, k in enumerate(ker):
                jj = min(gh - 1, max(0, j + t - 4)); s += b[jj * gw + i] * k
            c[j * gw + i] = s
    return c
sm = blur(el)
g = bytearray(min(252, max(0, round((e - 50) * 10 - 15))) for e in sm)

# 5) Límite con Paraguay (OpenStreetMap, nivel 2)
r = overpass('[out:json][timeout:90];way["boundary"="administrative"]["admin_level"="2"](%f,%f,%f,%f);out geom;' % (S - 0.05, W - 0.05, N + 0.05, E + 0.05))
seg = []
for wy in r["elements"]:
    gm = wy.get("geometry") or []
    for a, b in zip(gm, gm[1:]):
        seg.append((a["lat"], a["lon"], b["lat"], b["lon"]))
print("segmentos de frontera", len(seg))
py_vals = bytearray(len(g))
for j in range(gh):
    la = N - (j + 0.5) * DLA
    xs = sorted(o1 + (o2 - o1) * (la - a1) / (a2 - a1) for a1, o1, a2, o2 in seg if (a1 > la) != (a2 > la))
    for i in range(gw):
        lo = W + (i + 0.5) * DLO
        if sum(1 for x in xs if x < lo) % 2 == 1:
            py_vals[j * gw + i] = g[j * gw + i]; g[j * gw + i] = 253

# 6) Agua del río: terreno muy bajo en manchas grandes (como el cauce del río)
low = [v <= 38 for v in g]
seen = bytearray(len(g))
for s0 in range(len(g)):
    if not low[s0] or seen[s0]: continue
    comp = [s0]; seen[s0] = 1; q = 0
    while q < len(comp):
        c = comp[q]; q += 1; i = c % gw
        for n in (c - 1 if i else -1, c + 1 if i < gw - 1 else -1, c - gw, c + gw):
            if 0 <= n < len(g) and low[n] and not seen[n]:
                seen[n] = 1; comp.append(n)
    if len(comp) >= 40:
        for c in comp: g[c] = 255

# 7) Valor de referencia de Riacho Negro (percentil 10 del terreno a 500 m)
vals = []
for j in range(gh):
    la = N - (j + 0.5) * DLA
    for i in range(gw):
        lo = W + (i + 0.5) * DLO
        if g[j * gw + i] < 253 and math.hypot((la - RLA) * 111.0, (lo - RLO) * 111.0 * math.cos(math.radians(la))) <= 0.5:
            vals.append(g[j * gw + i])
vals.sort()
b_rn = vals[len(vals) // 10] if vals else None
print("Riacho Negro", RLA, RLO, "valor", b_rn, "celdas", len(vals))

json.dump({"W": W, "E": E, "N": N, "S": S, "gw": gw, "gh": gh,
           "g": base64.b64encode(bytes(g)).decode(), "py": base64.b64encode(bytes(py_vals)).decode(),
           "rn": [RLA, RLO], "b_rn": b_rn,
           "fuente": "AWS Terrain Tiles (terrarium z14) y OpenStreetMap"}, open("dem_sur.json", "w"))
print("listo")
