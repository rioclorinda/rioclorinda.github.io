"""Actualiza data/nivel.json con la altura del río Paraguay en Puerto Pilcomayo.

Fuentes:
  1. Prefectura Naval Argentina: tabla general e historial de 7 días (lecturas cada 3 h).
  2. INA, serie 55: lectura diaria de la escala de Prefectura, de respaldo.
  3. Sistema Nacional de Información Hídrica (SNIH, Nación): estación automática 12606
     "Puerto Pilcomayo", lecturas cada 4 h. Es dato crudo del sensor, sin validar.
Solo usa la biblioteca estándar de Python.
"""
import datetime as dt
import html
import json
import pathlib
import re
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ARCHIVO = RAIZ / "data" / "nivel.json"
PNA = "https://contenidosweb.prefecturanaval.gob.ar/alturas/"
PNA_HIST = PNA + "?page=historico&tiempo=7&id=490"
INA = "https://alerta.ina.gob.ar/a5/obs/puntual/series/55/observaciones"
SNIH = "https://snih.hidricosargentina.gob.ar/MuestraDatos.aspx/"
SNIH_ESTACION, SNIH_ALTURA = "12606", "1"
AR = dt.timezone(dt.timedelta(hours=-3))
MESES = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
MESES.update({"ENE": 1, "ABR": 4, "AGO": 8, "DIC": 12})
ESTACIONES = {"BERMEJO": "Bermejo", "FORMOSA": "Formosa"}


def bajar(url, limite=45):
    """Descarga con tope de tiempo total, para que una fuente lenta no trabe la actualización."""
    import signal

    def cortar(*_):
        raise TimeoutError(f"sin respuesta en {limite} s")

    signal.signal(signal.SIGALRM, cortar)
    signal.alarm(limite)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "rio-clorinda/1.0 (+github pages)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    finally:
        signal.alarm(0)


def limpio(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def num(s):
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def fecha_pna(s):
    """'13/DEC/26 - 1200' -> '2026-12-13T12:00'"""
    m = re.match(r"(\d{2})/([A-Z]{3})/(\d{2})\s*-\s*(\d{2})(\d{2})", s.strip())
    if not m or m.group(2) not in MESES:
        return None
    d, mes, a, hh, mm = m.groups()
    return f"20{a}-{MESES[mes]:02d}-{d}T{hh}:{mm}"


def tabla_pna():
    filas = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", bajar(PNA), re.S):
        celdas = {}
        for etiqueta, valor in re.findall(r'<t[hd][^>]*data-label="([^"]+)"[^>]*>(.*?)</t[hd]>', tr, re.S):
            celdas[etiqueta.rstrip(":").strip()] = limpio(valor)
        puerto = celdas.get("Puerto")
        if puerto and celdas.get("Río") == "PARAGUAY":
            filas[puerto] = celdas
    return filas


def historial_pna():
    obs = []
    patron = r"(\d{4}-\d{2}-\d{2})\s*<i[^>]*></i>\s*(\d{2}:\d{2})</td>\s*<td>\s*([\d.]+)\s*Mts"
    for f, hora, valor in re.findall(patron, bajar(PNA_HIST)):
        obs.append([f"{f}T{hora}", float(valor)])
    return obs


def ina():
    hasta = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    desde = hasta - dt.timedelta(days=12)
    url = f"{INA}?timestart={desde:%Y-%m-%dT00:00:00Z}&timeend={hasta:%Y-%m-%dT00:00:00Z}"
    obs = []
    for o in json.loads(bajar(url)):
        t = dt.datetime.fromisoformat(o["timestart"].replace("Z", "+00:00")).astimezone(AR)
        obs.append([t.strftime("%Y-%m-%dT%H:%M"), round(float(o["valor"]), 2)])
    return obs


def snih():
    """Últimos 7 días de la estación automática de Puerto Pilcomayo (SNIH)."""
    hoy = dt.datetime.now(AR).date()
    cuerpo = json.dumps({"fechaDesde": str(hoy - dt.timedelta(days=7)), "fechaHasta": str(hoy),
                         "estacion": SNIH_ESTACION, "codigo": SNIH_ALTURA}).encode()
    req = urllib.request.Request(SNIH + "LeerUltimosRegistros", data=cuerpo, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8",
                                          "User-Agent": "rio-clorinda/1.0 (+https://rioclorinda.github.io)"})
    import signal

    def cortar(*_):
        raise TimeoutError("SNIH sin respuesta en 45 s")

    signal.signal(signal.SIGALRM, cortar)
    signal.alarm(45)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))["d"]
    finally:
        signal.alarm(0)
    obs = []
    for b in d.get("Mediciones") or []:
        ms = int(re.search(r"-?\d+", b["FechaHora"]).group())
        t = dt.datetime.fromtimestamp(ms / 1000, AR).strftime("%Y-%m-%dT%H:%M")
        for m in b.get("Mediciones") or []:
            v = m.get("Valor")
            if str(m.get("Codigo")) == SNIH_ALTURA and v is not None and 0 < float(v) < 12:
                obs.append([t, round(float(v), 2)])
    obs.sort()
    return obs


def validar_snih(obs, refs, tol=0.6, horas=36):
    """La estación automática puede fallar: el 18/12/2026 pasó de 8,04 m a 1,22 m en 4 horas.
    Se compara cada lectura con el dato más cercano de la escala de Prefectura (serie del INA o
    partes): se admite hasta `tol` m de diferencia si está a menos de `horas` horas, y 30 cm más
    por cada día adicional. Después se descartan los saltos de más de 50 cm entre lecturas."""
    ref = [(dt.datetime.fromisoformat(t), h) for t, h in refs]
    buenas, malas = [], []
    for t, h in obs:
        tt = dt.datetime.fromisoformat(t)
        cerca = sorted((abs((t2 - tt).total_seconds()), h2) for t2, h2 in ref)
        margen = tol + 0.3 * max(0.0, (cerca[0][0] - horas * 3600) / 86400) if cerca else None
        if cerca and abs(h - cerca[0][1]) > margen:
            malas.append([t, h])
        elif buenas and abs(h - buenas[-1][1]) > 0.5:
            malas.append([t, h])
        else:
            buenas.append([t, h])
    return buenas, malas


def main():
    datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    serie = {t: h for t, h in datos["serie"]}
    avisos = []

    try:
        filas = tabla_pna()
        pil = filas.get("PILCOMAYO", {})
        datos["pilcomayo_estado"] = pil.get("Estado", "").rstrip(".") or "sin dato"
        h, t = num(pil.get("Ultimo Registro", "")), fecha_pna(pil.get("Fecha Hora", ""))
        if h is not None and t:
            serie[t] = h
        if num(pil.get("Alerta", "")):
            datos["actual"]["alert"] = num(pil["Alerta"])
        if num(pil.get("Evacuación", "")):
            datos["actual"]["evac"] = num(pil["Evacuación"])
        otras = []
        for clave, nombre in ESTACIONES.items():
            f = filas.get(clave)
            if f and num(f.get("Ultimo Registro", "")) is not None:
                otras.append({"n": nombre, "h": num(f["Ultimo Registro"]), "var": num(f.get("Variacion", "")) or 0,
                              "periodo": int(num(f.get("Periodo", "")) or 0), "estado": f.get("Estado", "").rstrip("."),
                              "alerta": num(f.get("Alerta", "")), "evac": num(f.get("Evacuación", "")),
                              "at": fecha_pna(f.get("Fecha Hora", ""))})
        if otras:
            datos["argentina"] = otras
    except Exception as e:  # la fuente puede fallar: seguimos con las demás
        avisos.append(f"Prefectura (tabla): {e}")

    try:
        for t, h in historial_pna():
            serie[t] = h
    except Exception as e:
        avisos.append(f"Prefectura (historial): {e}")

    try:
        for t, h in ina():
            serie.setdefault(t, h)  # Prefectura tiene prioridad si ya hay dato a esa hora
    except Exception as e:
        avisos.append(f"INA: {e}")

    try:
        crudo = snih()
        partes = (datos.get("aviso") or {}).get("partes") or []
        refs = sorted(serie.items()) + [(p["at"], p["h"]) for p in partes]
        s, malas = validar_snih(crudo, refs)
        previo = datos.get("snih") or {}
        if s:
            datos["snih"] = {"serie": s, "at": s[-1][0], "h": s[-1][1], "estacion": SNIH_ESTACION,
                             "fuente": "Sistema Nacional de Información Hídrica (Nación), estación automática Puerto Pilcomayo. Dato sin validar."}
        if datos.get("snih"):
            ultima = datos["snih"]["at"]
            nuevas = [m for m in malas if m[0] > ultima]
            if nuevas:
                desde, ant = nuevas[0][0], previo.get("falla_desde")
                if ant and ultima < ant < desde:
                    desde = ant
                datos["snih"]["falla_desde"] = desde
                datos["snih"]["falla_h"] = nuevas[-1][1]
            else:
                datos["snih"].pop("falla_desde", None)
                datos["snih"].pop("falla_h", None)
        if malas:
            avisos.append(f"SNIH: {len(malas)} lecturas descartadas, la última {malas[-1]}")
    except Exception as e:
        avisos.append(f"SNIH: {e}")

    lista = sorted(serie.items())
    ult, ant = lista[-1], lista[-2]
    datos["actual"].update({"h": ult[1], "at": ult[0], "prev": ant[1], "before": ant[0]})
    datos["serie"] = [[t, h] for t, h in lista]
    datos["actualizado"] = dt.datetime.now(AR).strftime("%Y-%m-%dT%H:%M")
    datos["fuente"] = "Prefectura Naval Argentina, INA y Sistema Nacional de Información Hídrica"
    ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Último dato:", ult, "· estado PNA:", datos.get("pilcomayo_estado"),
          "· SNIH:", (datos.get("snih") or {}).get("at"), (datos.get("snih") or {}).get("h"))
    for a in avisos:
        print("Aviso:", a)


if __name__ == "__main__":
    main()
