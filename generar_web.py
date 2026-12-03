"""Genera index.html i la carpeta dades/ a partir d'una carpeta DATOS_GVA_* descarregada amb descargar_datos_gva.py.

Ús:  python3 generar_web.py ../DATOS_GVA_2026-12-03_2009

Necessita, a la carpeta fonts_geo/ (es descarreguen soles si no hi són):
  - centres docents amb coordenades (ICV, CentrosDocentesRegimen)
  - límits de municipis i comarques (ICV, 0105_Delimitaciones)
"""
import csv, json, os, re, sys, urllib.request
from collections import defaultdict

csv.field_size_limit(10**9)
AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.abspath(sys.argv[1])
GEO = os.path.join(AQUI, "fonts_geo")
PROV = ["ALICANTE", "CASTELLÓN", "VALENCIA"]
PROV_GEO = {"Alacant/Alicante": 0, "Castelló/Castellón": 1, "València/Valencia": 2}
JUNTA = {"ALICANTE": 75, "CASTELLÓN": 41, "VALENCIA": 75}
WFS = {
    "centres.csv": "https://terramapas.icv.gva.es/12_Centros_wfs?request=GetFeature&service=WFS&version=2.0.0&typename=CentrosDocentesRegimen&outputformat=csv",
    "municipis.csv": "https://terramapas.icv.gva.es/0105_Delimitaciones?request=GetFeature&service=WFS&version=2.0.0&typename=ICV.Municipios&outputformat=csv&srsName=EPSG:4326",
    "comarques.csv": "https://terramapas.icv.gva.es/0105_Delimitaciones?request=GetFeature&service=WFS&version=2.0.0&typename=ICV.Comarcas&outputformat=csv&srsName=EPSG:4326",
}
os.makedirs(GEO, exist_ok=True)
for nom, url in WFS.items():
    if not os.path.exists(os.path.join(GEO, nom)):
        print("Descarregant", nom)
        urllib.request.urlretrieve(url, os.path.join(GEO, nom))


def leer(path, delim=";"):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=delim))


part = {r["provincia"]: r for r in leer(os.path.join(DATOS, "01_participacion.csv"))}
sind = leer(os.path.join(DATOS, "02_votos_por_sindicato_provincia.csv"))
comp = leer(os.path.join(DATOS, "03_comparativa_elecciones_anteriores.csv"))
mesas = leer(os.path.join(DATOS, "06_votos_por_mesa.csv"))

tot = defaultdict(int)
for r in sind:
    tot[r["sindicato"]] += int(r["votos"])
orden = sorted([s for s in tot if s not in ("BLANCS", "NULS")], key=lambda s: -tot[s]) + ["BLANCS", "NULS"]

# ---------- geometria: WKT -> polígons simplificats ----------
def simplifica(pts, tol):
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    pila = [(0, len(pts) - 1)]
    while pila:
        a, b = pila.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1; n = (dx * dx + dy * dy) ** .5 or 1e-12
        dmax, idx = 0, None
        for i in range(a + 1, b):
            d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / n
            if d > dmax:
                dmax, idx = d, i
        if idx is not None and dmax > tol:
            keep[idx] = True; pila += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def wkt_a_poligons(wkt, tol):
    polis = []
    for poli in re.findall(r"\(\(.*?\)\)", wkt):
        anells = []
        for anell in re.findall(r"\(([^()]+)\)", poli):
            pts = [tuple(map(float, p.split())) for p in anell.split(",")]
            # anell tancat: es parteix pel punt més llunyà del primer perquè el segment inicial no siga nul
            k = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
            s = simplifica(pts[:k + 1], tol)[:-1] + simplifica(pts[k:], tol)
            if len(s) >= 4:
                anells.append([[round(x, 4), round(y, 4)] for x, y in s])
        if anells:
            polis.append(anells)
    return polis


municipis = []
for r in leer(os.path.join(GEO, "municipis.csv"), ","):
    municipis.append({"c": r["cod_ine_mun"], "n": r["nom_mun"], "co": r["comarca"], "p": PROV_GEO.get(r["provincia"], -1),
                      "g": wkt_a_poligons(r["WKT"], 0.0025)})
comarques = []
for r in leer(os.path.join(GEO, "comarques.csv"), ","):
    comarques.append({"n": r["comarca"], "p": PROV_GEO.get(r["provincia"], -1), "g": wkt_a_poligons(r["WKT"], 0.003)})
mun_nom = {m["c"]: m for m in municipis}

# ---------- centres: coordenades i municipi ----------
geo, ine = {}, {}
for r in leer(os.path.join(GEO, "centres.csv"), ","):
    try:
        geo[r["codcen"]] = (round(float(r["latitud"]), 5), round(float(r["longitud"]), 5))
    except (ValueError, KeyError):
        pass
    if r.get("cod_ine_mun"):
        ine[r["codcen"]] = r["cod_ine_mun"]
per_loc, ine_loc = defaultdict(list), {}
for m in mesas:
    k = (m["provincia_nombre"], m["localidad"])
    if m["codigoCentro"] in geo:
        per_loc[k].append(geo[m["codigoCentro"]])
    if m["codigoCentro"] in ine:
        ine_loc.setdefault(k, ine[m["codigoCentro"]])

def dins(x, y, anell):
    d = False
    for (x1, y1), (x2, y2) in zip(anell, anell[1:] + anell[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            d = not d
    return d


def punt_municipi(x, y):
    for mu in municipis:
        for poli in mu["g"]:
            if dins(x, y, poli[0]) and not any(dins(x, y, forat) for forat in poli[1:]):
                return mu["c"]
    return None


TIPOS = ["Col·legis", "Instituts", "FP", "Altres"]


def tipo(nombre):
    n = nombre.strip().upper()
    if n.startswith(("COLEGIO", "ESCUELA INFANTIL")):
        return 0
    if n.startswith(("INSTITUTO DE EDUCACIÓN SECUNDARIA", "SECCIÓN DE EDUCACIÓN SECUNDARIA")):
        return 1
    if n.startswith("CENTRO INTEGRADO PÚBLICO DE FORMACIÓN PROFESIONAL"):
        return 2
    return 3


filas, aprox, sense_mun = [], 0, 0
for m in mesas:
    k = (m["provincia_nombre"], m["localidad"])
    c, a = geo.get(m["codigoCentro"]), 0
    if not c and per_loc.get(k):
        pts = per_loc[k]; c = (round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5)); a = 1; aprox += 1
    cod = ine.get(m["codigoCentro"]) or ine_loc.get(k) or ""
    if cod not in mun_nom and c:
        cod = punt_municipi(c[1], c[0]) or cod
    if cod not in mun_nom:
        sense_mun += 1
    filas.append([PROV.index(m["provincia_nombre"]), m["codigoMesa"], m["desCentro"].strip(), m["localidad"],
                  c[0] if c else None, c[1] if c else None, a, [int(m.get(s) or 0) for s in orden], tipo(m["desCentro"]), cod])

provs = []
for p in PROV:
    v = {r["sindicato"]: int(r["votos"]) for r in sind if r["provincia"] == p}
    rp = {r["sindicato"]: int(r["representantes"]) for r in sind if r["provincia"] == p}
    ant = {r["sindicato"]: [int(r["votosAnterior"]), int(r["repreAnterior"]), r["presentaPasada"], r["presentaActual"]] for r in comp if r["provincia"] == p}
    pa = part[p]
    provs.append({"n": p, "junta": JUNTA[p], "votos": v, "rep": rp, "ant": ant,
                  "part": {k: float(pa[k]) if k == "participacion" else int(pa[k]) for k in ["mesas", "asignados", "blancos", "nulos", "totales", "participacion"]}})

# ---------- CSV descarregables ----------
DADES = os.path.join(AQUI, "dades")
os.makedirs(DADES, exist_ok=True)
PN = ["Alacant", "Castelló", "València"]


def escriu(nom, cap, files_):
    with open(os.path.join(DADES, nom), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(cap); w.writerows(files_)


escriu("vots_per_mesa.csv", ["provincia", "mesa", "centre", "localitat", "municipi", "comarca", "tipus", "latitud", "longitud"] + orden,
       [[PN[x[0]], x[1], x[2], x[3], mun_nom.get(x[9], {}).get("n", ""), mun_nom.get(x[9], {}).get("co", ""), TIPOS[x[8]], x[4], x[5]] + x[7] for x in filas])
for nom, clau in (("vots_per_tipus_centre.csv", lambda x: (PN[x[0]], TIPOS[x[8]])),
                  ("vots_per_comarca.csv", lambda x: (PN[x[0]], mun_nom.get(x[9], {}).get("co", "sense comarca"))),
                  ("vots_per_municipi.csv", lambda x: (PN[x[0]], mun_nom.get(x[9], {}).get("co", ""), mun_nom.get(x[9], {}).get("n", x[3])))):
    acc = defaultdict(lambda: [0] * (len(orden) + 1))
    for x in filas:
        a = acc[clau(x)]; a[0] += 1
        for i, v in enumerate(x[7]):
            a[i + 1] += v
    n = len(next(iter(acc)))
    cap = {"vots_per_tipus_centre.csv": ["provincia", "tipus"], "vots_per_comarca.csv": ["provincia", "comarca"], "vots_per_municipi.csv": ["provincia", "comarca", "municipi"]}[nom]
    escriu(nom, cap + ["meses"] + orden, [list(k) + v for k, v in sorted(acc.items())])

stamp = os.path.basename(DATOS).replace("DATOS_GVA_", "")
datos = {"fecha": stamp, "tipos": TIPOS, "sind": orden, "prov": provs, "mesas": filas, "aprox": aprox}
limits = {"mun": municipis, "com": comarques}
with open(os.path.join(AQUI, "plantilla.html"), encoding="utf-8") as f:
    html = f.read()
j = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
html = html.replace("/*__DATOS__*/null", j(datos)).replace("/*__LIMITS__*/null", j(limits))
for marca, fich in (("/*__LEAFLET_CSS__*/", "leaflet.css"), ("/*__LEAFLET_JS__*/", "leaflet.js")):
    with open(os.path.join(AQUI, "lib", fich), encoding="utf-8") as g:
        html = html.replace(marca, g.read().replace("</script", "<\\/script"))
with open(os.path.join(AQUI, "index.html"), "w", encoding="utf-8") as f:
    f.write(html)
print(f"index.html: {len(filas)} meses ({aprox} amb posició aproximada, {sense_mun} sense municipi), "
      f"{len(municipis)} municipis, {len(comarques)} comarques, {len(html)//1024} KB, dades {stamp}")
