# Eleccions sindicals docents 2026 · resultats

Web de CGT Castelló per a consultar els resultats provisionals de les eleccions sindicals a les juntes de personal docent no universitari de la Comunitat Valenciana (Alacant, Castelló i València).

**Què hi ha:** resultats i participació, com queden les juntes, canvi respecte a les eleccions anteriors, mapa per comarques i municipis amb el detall de cada centre i mesa, vot en col·legis i instituts, mida del centre, implantació de cada sindicat, llindar del 5 % i rànquing de comarques i municipis. Les dades es poden descarregar en CSV a la carpeta `dades/`.

## Fonts

- Resultats: servei de consulta de la Conselleria d'Educació ([ceice.gva.es](https://ceice.gva.es/es/web/educacion/elecciones-sindicales/resultats-provisionals)).
- Centres docents, municipis i comarques: Institut Cartogràfic Valencià (dades obertes de la Generalitat).

## Com actualitzar-la

```bash
python3 descargar_datos_gva.py "DATOS_GVA_$(date +%Y-%m-%d_%H%M)"
python3 generar_web.py DATOS_GVA_AAAA-MM-DD_HHMM
```

El primer ordre descarrega totes les dades de la Conselleria (uns 5 minuts: va mesa a mesa). El segon genera `index.html` i els CSV de `dades/` a partir de `plantilla.html`.

---
[cgtcastello.org](https://cgtcastello.org)
