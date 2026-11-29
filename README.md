# Projet actuariat — calcul de l'indice FWI

Scripts Python pour calculer le système canadien Fire Weather Index (FWI) à
partir de données météorologiques journalières, ainsi que pour produire des
graphiques d'analyse. Un script R complémentaire réalise une décomposition
STL/ARIMA de séries météorologiques.

## Contenu

- `main.py` : calcul FWI à partir d'un fichier météo CSV.
- `station_fwi.py` : sélection d'une maille SAFRAN à partir de coordonnées GPS.
- `plot_*.py` : graphiques FWI/SWI et analyses annuelles.
- `Données_de_changement_climatique.R` : décomposition STL puis ajustement
  ARIMA du résidu (nécessite le paquet R `forecast`).
- `Bases_de_données/` : répertoire local facultatif pour les données d'entrée
  et les résultats. Son contenu n'est pas suivi par Git.

## Installation

Python 3.10 ou plus récent est nécessaire.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
mkdir -p Bases_de_données
```

Place tes propres fichiers de données dans `Bases_de_données/`. Les fichiers
de données météorologiques, résultats et graphiques ne sont pas fournis dans
ce dépôt.

## Calculer le FWI

Le format QUOT SIM2 (colonnes `DATE`, `T`, `HU`, `FF`, `PRELIQ`, et
éventuellement `LAMBX` et `LAMBY`) est pris en charge. Les colonnes météo
standard `month`, `day`, `temperature_c`, `relative_humidity` et `wind_kmh`
sont également acceptées; `rain_mm` est facultative.

```bash
python main.py \
  --input Bases_de_données/mon_fichier_meteo.csv \
  --output Bases_de_données/fwi_results.csv
```

Pour calculer à une position GPS ou sur une maille donnée, ajoute soit
`--latitude` et `--longitude`, soit `--lambx` et `--lamby`. Ces deux modes sont
mutuellement exclusifs. Consulte `python main.py --help` pour les options.

Les scripts de graphiques disposent de leurs propres options (`--help`) ou de
chemins d'entrée définis dans le script. Place les fichiers requis dans
`Bases_de_données/` avant de les lancer.

## Décomposition R facultative

Installe le paquet R requis puis fournis les chemins du fichier d'entrée et du
répertoire de sortie :

```r
install.packages("forecast")
```

```bash
Rscript Données_de_changement_climatique.R \
  Bases_de_données/mon_fichier_meteo.csv \
  Bases_de_données/resultats_arima
```

## Données et confidentialité

Ne place pas de données confidentielles ou personnelles dans Git. Le fichier
`.gitignore` exclut le répertoire `Bases_de_données/`, les environnements
virtuels et les fichiers temporaires usuels. Vérifie les fichiers avec
`git status` avant tout commit.
