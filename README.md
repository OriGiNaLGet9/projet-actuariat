# Projet FWI

Outils Python pour calculer le système canadien Fire Weather Index (FWI) à
partir de données météo journalières, tracer une variable météo brute ou un
indice calculé, et télécharger automatiquement les archives SIM annuelles de
Météo-France. Un script R facultatif réalise une décomposition STL/ARIMA.

## Plan du projet

```text
.
├── src/fwi/                 # package Python, organisé par responsabilité
│   ├── cli/                 # commandes terminal
│   ├── ingestion/           # récupération et parsing des données
│   ├── models/              # structures des observations et résultats
│   ├── calculations/        # calculs FWI et orchestration
│   └── plotting/            # lecture de séries et graphiques
├── R/                       # analyse climatique en R
├── docs/                    # guide des modules et du flux de données
├── data/                    # emplacement conseillé pour les données locales
├── outputs/                 # emplacement conseillé pour les résultats
├── pyproject.toml           # paquet, dépendances et commandes CLI
├── requirements.txt         # installation pratique du projet
└── README.md
```

Le dossier `../Bases_de_données/` de l'ancien fonctionnement est conservé,
mais le parcours FWI et les deux tracés ci-dessous ne l'utilisent plus.
Les archives téléchargées sont stockées dans `data/`, et les calculs et
graphiques dans `outputs/`. Ces données locales sont ignorées par Git.

Les articles, le rapport et les notes présents à côté du dépôt sont également
des documents locaux, pas des fichiers source de l'application.
Consulte [docs/structure.md](docs/structure.md) pour un repérage rapide dans
les modules et [docs/fonctionnement_detaille.md](docs/fonctionnement_detaille.md)
pour l'explication détaillée de l'arborescence, des fonctions et des flux de
données. Un [schéma du parcours GPS de `fwi-run-sim`](docs/schema_fwi_run_sim_gps.md)
montre aussi les fichiers traversés et les données échangées.

## Installation

Python 3.10 ou plus récent est nécessaire.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

Tu peux aussi installer le projet avec `python -m pip install -r requirements.txt`.

Les commandes `fwi-run-sim`, `fwi-plot-weather`, `fwi-plot-index` et
`fwi-calculate-csv` sont alors disponibles dans l'environnement activé.

## Calculer le FWI automatiquement

Le parcours normal télécharge l'archive SIM de l'année choisie, demande une
position, sélectionne la maille SAFRAN correspondante et calcule le FWI :

```bash
fwi-run-sim
```

Les données sont prises en charge automatiquement. Consulte
`fwi-run-sim --help` pour lancer le parcours avec des arguments au lieu des
questions interactives. Après chaque calcul, la commande affiche aussi le FWI
maximum de la fenêtre des 7 derniers jours disponibles.
Avec `--date YYYY-MM-DD`, elle affiche plutôt le maximum des 7 jours
calendaires précédant cette date (date de référence exclue).

```bash
fwi-run-sim --year 2025 --latitude 44.874071 --longitude -1.087376 \
  --date 2025-08-16
```

## Tracer les données

Les deux commandes de tracé réutilisent automatiquement l'archive et le
résultat du dernier `fwi-run-sim`. Le tracé météo demande la colonne à afficher
(par défaut `T`) :

```bash
fwi-plot-weather
```

Le tracé d'indice demande lequel afficher (`ffmc`, `dmc`, `dc`, `isi`, `bui`,
`fwi` ou `dsr`; par défaut `fwi`) :

```bash
fwi-plot-index
```

Les graphiques sont enregistrés dans `outputs/`. `fwi-plot-weather` accepte
`--field` et `--fwi-results`; `fwi-plot-index` accepte `--index`. Les deux
acceptent `--input` pour remplacer la sélection automatique et `--output`
pour choisir le chemin du PNG. L'option facultative `--mark-date YYYY-MM-DD`
ajoute une ligne verticale rouge à une date comprise dans la période tracée :

```bash
fwi-plot-index --index fwi --mark-date 2025-08-15
fwi-plot-weather --field T --mark-date 2025-08-15
```

## Utiliser un autre CSV manuellement

Pour un CSV QUOT ou standard fourni séparément, utilise la commande avancée
`fwi-calculate-csv` avec un chemin explicite :

```bash
fwi-calculate-csv \
  --input chemin/vers/mon_fichier.csv \
  --output outputs/mon_calcul_fwi.csv
```

Cette commande affiche également le FWI maximum des 7 derniers jours
disponibles (ou des 7 derniers enregistrements calculés si le CSV ne contient
pas de dates). L'option `--date YYYY-MM-DD` permet de demander le maximum des
7 jours calendaires précédant une date de référence; cette option nécessite
un CSV contenant des dates :

```bash
fwi-calculate-csv --input chemin/vers/mon_fichier_date.csv \
  --date 2025-08-16
```

## Source et cache des données SIM

`fwi-run-sim` utilise les archives annuelles publiques QUOT_SIM2 de
[Météo-France sur data.gouv.fr](https://www.data.gouv.fr/datasets/donnees-changement-climatique-sim-quotidienne),
sans clé d'API. Il conserve l'archive `.csv.gz` complète dans
`data/raw/meteo_france/`. L'archive locale est réutilisée lors des lancements
suivants; `--refresh` force son téléchargement à nouveau.

Le parcours peut aussi être non interactif :

```bash
fwi-run-sim --year 2025 --latitude 43.089 --longitude 2.70178
```

Pour donner directement les coordonnées de la grille, utilise
`--lambx` et `--lamby`. Les résultats FWI sont écrits dans `outputs/`.
Le fichier téléchargé contient toutes les mailles; le calcul ne porte que sur
la maille choisie.

## Analyse R facultative

Cette analyse reste indépendante du parcours automatique FWI et prend encore
un fichier en entrée.
Le script requiert le paquet R `forecast` :

```r
install.packages("forecast")
```

Depuis la racine du dépôt :

```bash
Rscript R/climate_decomposition.R \
  chemin/vers/mon_fichier_meteo.csv \
  outputs/resultats_arima
```

## Développement

Les données, résultats, environnements virtuels et caches sont exclus par
`.gitignore`. Vérifie `git status` avant tout commit pour ne pas ajouter de
données locales ou personnelles.
