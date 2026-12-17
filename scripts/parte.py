"""Carga en data/nivel.json un parte de Prefectura enviado como issue de GitHub.

Lee el texto de las variables de entorno TITULO y CUERPO, y la fecha del issue de CREADO.
Ejemplos que entiende:
    PILC. 7.82 C.
    09:00 horas. PILC. 7.82 C.
    7,82 9 h
    7.82 21 hs B
    17/12 21 h 7,90
Si no se indica la hora, usa la hora en que se creó el issue.
Deja el resultado en resultado.json para el comentario de respuesta.
Solo usa la biblioteca estándar de Python.
"""
import datetime as dt
import json
import os
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ARCHIVO = RAIZ / "data" / "nivel.json"
SALIDA = RAIZ / "resultado.json"
AR = dt.timezone(dt.timedelta(hours=-3))


def leer(texto, creado):
    t = " " + texto.replace("\r", " ").replace("\n", " ") + " "
    forzar = re.search(r"\bforzar\b", t, re.I) is not None

    # Fecha explícita dd/mm (opcional)
    fecha = None
    m = re.search(r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)", t)
    if m:
        dia, mes = int(m.group(1)), int(m.group(2))
        if 1 <= dia <= 31 and 1 <= mes <= 12:
            fecha = (dia, mes)
            t = t[:m.start()] + " " + t[m.end():]

    # Hora (opcional): 09:00 / 9.00 hs / 9 h / 21 hs / 21 horas
    hora = None
    for patron in (r"(?<![\d.,])(\d{1,2})[:.](\d{2})\s*(?:h|hs|hrs|horas)?(?![\w])",
                   r"(?<![\d.,])(\d{1,2})\s*(?:h|hs|hrs|horas)\b"):
        for m in re.finditer(patron, t, re.I):
            if not (":" in m.group(0) or re.search(r"h", m.group(0), re.I)):
                continue
            hh = int(m.group(1))
            mm = int(m.group(2)) if m.lastindex and m.lastindex >= 2 else 0
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                hora = (hh, mm)
                t = t[:m.start()] + " " + t[m.end():]
                break
        if hora:
            break

    # Altura: la que sigue a PILC, o el primer número con decimales
    t2 = t.replace(",", ".")
    m = re.search(r"PILC\.?\s*(\d{1,2}\.\d{1,2})", t2, re.I) or re.search(r"(?<![\d.])(\d{1,2}\.\d{1,2})(?![\d.])", t2)
    if not m:
        return None, "No encontré la altura. Escribila con coma o punto, por ejemplo: PILC. 7.82 C. 9 h"
    h = round(float(m.group(1)), 2)
    if not 0 < h < 12:
        return None, f"La altura {h} no parece válida para Puerto Pilcomayo."
    resto = t2[m.end():]

    # Tendencia: C (crece), B (baja), E/ES (estacionario)
    tend = ""
    m = re.match(r"\s*(C|B|E|ES|EST)\b\.?", resto, re.I)
    if m:
        tend = {"C": "C", "B": "B"}.get(m.group(1).upper(), "E")
    elif re.search(r"\bcrec", t, re.I):
        tend = "C"
    elif re.search(r"\bbaj", t, re.I):
        tend = "B"

    # Fecha y hora del parte
    cr = dt.datetime.fromisoformat(creado.replace("Z", "+00:00")).astimezone(AR)
    if fecha:
        base = dt.datetime(cr.year, fecha[1], fecha[0], tzinfo=AR)
    else:
        base = cr.replace(hour=0, minute=0, second=0, microsecond=0)
    if hora:
        cuando = base.replace(hour=hora[0], minute=hora[1])
        if not fecha and cuando > cr + dt.timedelta(hours=1):
            cuando -= dt.timedelta(days=1)  # parte de anoche cargado después de medianoche
    else:
        cuando = cr.replace(minute=0, second=0, microsecond=0)
    return {"at": cuando.strftime("%Y-%m-%dT%H:%M"), "h": h, "t": tend, "forzar": forzar}, None


def main():
    texto = (os.environ.get("TITULO", "") + " " + os.environ.get("CUERPO", "")).strip()
    creado = os.environ.get("CREADO") or dt.datetime.now(dt.timezone.utc).isoformat()
    parte, error = leer(texto, creado)
    if error:
        SALIDA.write_text(json.dumps({"ok": False, "msg": error}, ensure_ascii=False))
        print(error)
        return

    datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    aviso = datos.setdefault("aviso", {})
    partes = [p for p in aviso.get("partes", []) if p["at"] != parte["at"]]
    if partes and not parte["forzar"]:
        ultimo = sorted(partes, key=lambda p: p["at"])[-1]
        if abs(parte["h"] - ultimo["h"]) > 1.0:
            msg = (f"No lo publiqué: {parte['h']:.2f} m está a más de 1 m del parte anterior "
                   f"({ultimo['h']:.2f} m). Si es correcto, volvé a enviarlo agregando la palabra forzar.")
            SALIDA.write_text(json.dumps({"ok": False, "msg": msg}, ensure_ascii=False))
            print(msg)
            return
    partes.append({"at": parte["at"], "h": parte["h"], "t": parte["t"]})
    aviso["partes"] = sorted(partes, key=lambda p: p["at"])[-40:]
    datos["actualizado"] = dt.datetime.now(AR).strftime("%Y-%m-%dT%H:%M")
    ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    f = parte["at"]
    hh = f"{int(f[11:13])}" + (f":{f[14:16]}" if f[14:16] != "00" else "") + " h"
    tend = {"C": ", en ascenso", "B": ", en descenso", "E": ", estacionario"}.get(parte["t"], "")
    msg = (f"Publicado: {parte['h']:.2f} m".replace(".", ",") +
           f"{tend}, parte de las {hh} del {int(f[8:10])}/{int(f[5:7])}. "
           "Aparece en el sitio en 1 o 2 minutos: https://rioclorinda.github.io")
    SALIDA.write_text(json.dumps({"ok": True, "msg": msg}, ensure_ascii=False))
    print(msg)


if __name__ == "__main__":
    main()
