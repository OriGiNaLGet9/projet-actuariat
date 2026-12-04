# Se repérer dans le code

Pour l'explication complète des fonctions, de leurs paramètres et des flux de
données, consulte [fonctionnement_detaille.md](fonctionnement_detaille.md).
Pour le chemin d'exécution détaillé de `fwi-run-sim` avec GPS, consulte
[schema_fwi_run_sim_gps.md](schema_fwi_run_sim_gps.md).

## Organisation de `src/fwi/`

```text
src/fwi/
├── cli/                 # commandes et interprétation des options terminal
├── ingestion/           # récupération, parsing et sélection des données
├── models/              # objets WeatherDay et FWIResult
├── calculations/        # calcul journalier FWI et orchestration d'une série
└── plotting/            # lecture de séries pour tracés et fonctions de graphique
```

### `cli/` — commandes terminal

- `calculate_csv.py` : commande `fwi-calculate-csv`.
- `run_sim.py` : commande `fwi-run-sim`; sélection de l'année et de la
  position, puis orchestration du téléchargement et du calcul.
- `summary.py` : affichage du FWI maximal des 7 derniers jours, ou des 7 jours
  précédant une date de référence.
- `plot_weather.py` et `plot_index.py` : options des deux commandes de tracé.

Les quatre noms de commande sont reliés à leur fonction `main()` dans
`pyproject.toml`.

### `ingestion/` — acquisition et parsing

- `weather_csv.py` : ouverture des CSV normaux ou gzip, parsing des formats
  standard et QUOT, et écriture des résultats CSV.
- `sim_archive.py` : découverte des ressources data.gouv.fr, téléchargement
  et validation des archives annuelles SIM.
- `safran.py` : projection GPS et recherche de la maille SAFRAN la plus proche.

### `models/` — données internes

- `weather_day.py` : observations météo d'une journée (`WeatherDay`).
- `fwi_result.py` : données météo et indices calculés (`FWIResult`).

### `calculations/` — calcul du système FWI

- `workflow.py` : relie la lecture météo, le calcul sur la série et l'écriture
  du résultat; orchestre aussi le calcul pour une position GPS.
- `calculator.py` : orchestre les calculs jour après jour et conserve FFMC,
  DMC et DC entre les jours.
- `ffmc.py`, `dmc.py`, `dc.py` : codes d'humidité.
- `monthly_factors.py` : facteurs saisonniers pour DMC et DC.
- `fire_behavior.py` : ISI, BUI et FWI.
- `daily_severity.py` : DSR.

### `plotting/` — séries et graphiques

- `utils.py` : dernier résultat automatique, contexte de maille/année et date
  repère.
- `weather.py` : lecture d'une variable météo et enregistrement de son graphique.
- `index.py` : lecture d'un indice calculé et enregistrement de son graphique.

`R/climate_decomposition.R` réalise une analyse STL/ARIMA indépendante du
parcours FWI Python.

## Flux du calcul FWI

```text
fwi-run-sim ──→ ingestion/sim_archive.py ──→ archive SIM gzip
      │
      └── GPS ──→ ingestion/safran.py ──→ maille SAFRAN
                            │
fwi-calculate-csv ─────────┴─→ ingestion/weather_csv.py
                                      │
                                      ▼
                                  WeatherDay
                                      │
                         calculations/workflow.py
                                      │
                         calculations/calculator.py
                         ├── FFMC, DMC, DC
                         └── ISI, BUI, FWI, DSR
                                      │
                                  FWIResult
                                      ▼
                            CSV dans outputs/
```

Les graphiques consomment ensuite soit l'archive météo brute, soit le CSV de
résultats. Les commandes de tracé utilisent par défaut le résultat automatique
le plus récent; leurs options `--input` et `--output` permettent de choisir
d'autres fichiers.

## Données locales

`fwi-run-sim` stocke les archives annuelles dans
`data/raw/meteo_france/`; les calculs et graphiques sont écrits dans
`outputs/`. Ces données locales sont ignorées par Git. Une archive SIM déjà
présente est réutilisée; `--refresh` force son téléchargement.
