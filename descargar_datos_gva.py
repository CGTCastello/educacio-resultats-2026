import csv, json, os, sys, time, urllib.request, urllib.parse, datetime

B = "https://gesmilerconsultas-backend.gva.es/gesmilerconsultas-backend/api/v1"
OUT = sys.argv[1]
RAW = os.path.join(OUT, "json_original")
os.makedirs(RAW, exist_ok=True)
PROV = {"03": "ALICANTE", "12": "CASTELLÓN", "46": "VALENCIA"}


def get(path, **q):
    url = f"{B}/{path}?" + urllib.parse.urlencode(q)
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "descarga-resultados/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    raise RuntimeError(url)


def dump(name, data):
    with open(os.path.join(RAW, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def write(name, rows, cols):
    with open(os.path.join(OUT, name + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


part = get("datosParticipacion/participacion", idioma="es"); dump("participacion", part)
write("01_participacion", part, ["provincia", "mesas", "asignados", "blancos", "nulos", "totales", "participacion"])

sind, comp, reps, centros = [], [], [], []
for p, n in PROV.items():
    s = get("votos/sindicato", codProvincia=p) or []; dump(f"votos_sindicato_{p}", s)
    sind += [{"provincia": n, **x} for x in s]
    c = get("anterioresElecciones/comparativa", provincia=p) or []; dump(f"comparativa_{p}", c)
    comp += [{"provincia": n, **x} for x in c]
    for x in s:
        if not x.get("representantes"):
            continue
        try:
            r = get("representar/representantes", codProvincia=p, descSindicato=x["sindicato"]) or []
        except RuntimeError:
            r = []
        reps += [{"provincia_nombre": n, "sindicato": x["sindicato"], **y} for y in r]
        time.sleep(0.2)
    ce = get("comun/centros", codProvincia=p) or []; dump(f"centros_{p}", ce)
    centros += [{"provincia_nombre": n, **x} for x in ce]
dump("representantes", reps)
write("02_votos_por_sindicato_provincia", sind, ["provincia", "codEnte", "sindicato", "votos", "representantes"])
write("03_comparativa_elecciones_anteriores", comp, ["provincia", "sindicato", "votosActual", "repreActual", "votosAnterior", "repreAnterior", "presentaActual", "presentaPasada", "sindicatoAnterior"])
write("04_representantes_electos", reps, ["provincia_nombre", "sindicato", "orden", "nombre", "apellido1", "apellido2"])
write("05_mesas_y_centros", centros, ["provincia_nombre", "codigoMesa", "codigoCentro", "desCentro", "localidad", "codigoPostal"])

largo, ancho, sindicatos, fallos = [], [], [], []
for i, c in enumerate(centros):
    try:
        v = get("votos/mesaElectoral", codProvincia=c["provincia"], codMesa=c["codigoMesa"], codCentro=c["codigoCentro"]) or []
    except RuntimeError:
        fallos.append(c["codigoMesa"]); continue
    base = {k: c[k] for k in ["provincia_nombre", "codigoMesa", "codigoCentro", "desCentro", "localidad", "codigoPostal"]}
    fila = dict(base)
    for x in v:
        largo.append({**base, "sindicato": x["sindicato"], "votos": x["votos"]})
        fila[x["sindicato"]] = x["votos"]
        if x["sindicato"] not in sindicatos:
            sindicatos.append(x["sindicato"])
    fila["TOTAL"] = sum(x["votos"] for x in v)
    ancho.append(fila)
    if i % 100 == 0:
        print(f"{i}/{len(centros)}", flush=True)
    time.sleep(0.15)
dump("votos_por_mesa", largo)
orden = [s for s in sindicatos if s not in ("BLANCS", "NULS")] + [s for s in ("BLANCS", "NULS") if s in sindicatos]
base_cols = ["provincia_nombre", "codigoMesa", "codigoCentro", "desCentro", "localidad", "codigoPostal"]
for f in ancho:
    for s in orden:
        f.setdefault(s, "")
write("06_votos_por_mesa", ancho, base_cols + orden + ["TOTAL"])
write("07_votos_por_mesa_formato_largo", largo, base_cols + ["sindicato", "votos"])
print("OK mesas:", len(ancho), "fallos:", fallos, "fecha:", datetime.datetime.now().isoformat(timespec="minutes"))
