# Fonctionnement détaillé du projet

Ce document décrit le code présent dans `src/fwi/` et `R/` : son organisation,
le cheminement des données, le rôle et les paramètres des fonctions, ainsi que
les fichiers produits. Il explique les traitements sans recopier leur
implémentation ligne par ligne.

## 1. Vue d'ensemble

Le projet contient deux parcours d'analyse, indépendants l'un de l'autre :

1. **Le parcours Python FWI** lit un CSV météo (ou une archive SIM QUOT
   compressée), construit une observation par jour, calcule successivement
   les indices du système canadien FWI et écrit les résultats. Le parcours
   SIM peut télécharger et mettre en cache une archive annuelle, puis choisir
   une maille SAFRAN à partir de coordonnées GPS.
2. **Le script R STL/ARIMA** lit un CSV QUOT fourni en argument, calcule la
   moyenne journalière de la température sur toutes les coordonnées, sépare
   cette série en tendance, saisonnalité hebdomadaire et résidu STL, puis
   ajuste un modèle ARIMA au résidu.

Le calcul Python est séquentiel : les trois codes d'humidité du jour
deviennent les valeurs de départ du lendemain. Le script R, lui, ne calcule
pas de FWI et n'est pas appelé par les commandes Python.

```text
CSV météo / archive SIM
        │
        ├── parcours manuel : fwi-calculate-csv
        │
        └── parcours SIM : fwi-run-sim
                 ├── téléchargement/cache QUOT_SIM2
                 └── choix d'une maille SAFRAN
        │
        ▼
read_weather_csv → WeatherDay → FWICalculator
                                   ├── FFMC, DMC, DC
                                   └── ISI, BUI, FWI, DSR
        ▼
CSV de résultats FWI ──→ fwi-plot-index ──→ PNG
Archive météo ─────────→ fwi-plot-weather ─→ PNG

CSV QUOT ──→ R/climate_decomposition.R ──→ CSV, résumé texte et PNG
```

## 2. Arborescence et rôle des fichiers

| Emplacement | Rôle |
|---|---|
| `src/fwi/` | Package Python : lecture des données, calculs, sélection de mailles et commandes de tracé. |
| `src/fwi/main.py` | Point d'entrée de `fwi-calculate-csv`, le calcul à partir d'un chemin CSV explicite. |
| `src/fwi/download_sim_data.py` | Point d'entrée de `fwi-run-sim` : découverte des archives, téléchargement/cache et calcul d'une année. |
| `src/fwi/csv_utilisation.py` | Ouverture et interprétation des CSV météo, conversion des lignes en objets journaliers et écriture des résultats. |
| `src/fwi/class_weather_day.py` | Structure immuable des observations météo d'une journée. |
| `src/fwi/class_fwi_result.py` | Structure immuable et aplatie d'un résultat journalier, observations comprises. |
| `src/fwi/FWI_calculator_class.py` | Enchaînement journalier des calculs et conservation des codes d'humidité. |
| `src/fwi/FFMC_calculation.py` | Calcul du code d'humidité des combustibles fins FFMC. |
| `src/fwi/DMC_calculations.py` | Calcul du code d'humidité de la litière/couche organique superficielle DMC. |
| `src/fwi/DC_calculation.py` | Calcul du code de sécheresse de la couche organique profonde DC. |
| `src/fwi/Monthly_factors.py` | Facteurs de longueur du jour mensuels utilisés par DMC et DC. |
| `src/fwi/fire_behavior_index.py` | Calcul des indices de comportement ISI, BUI et FWI à partir de FFMC, DMC, DC et vent. |
| `src/fwi/daily_severity.py` | Conversion du FWI en indice quotidien de sévérité DSR. |
| `src/fwi/station_fwi.py` | Projection GPS → Lambert II étendu, recherche de la maille SAFRAN la plus proche et calcul associé. |
| `src/fwi/plot_utils.py` | Fonctions communes aux tracés : date repère, découverte du dernier calcul automatique et lecture de son contexte. |
| `src/fwi/plot_weather.py` | Lecture et tracé d'une variable météo brute. |
| `src/fwi/plot_fwi_index.py` | Lecture et tracé d'un indice dans un CSV de résultats FWI. |
| `src/fwi/__init__.py` | Marque `fwi` comme package Python et en fournit la courte description. |
| `R/climate_decomposition.R` | Analyse distincte de température par décomposition STL puis ajustement ARIMA. |
| `tests/test_sim_gzip.py` | Tests ciblés sur les archives gzip, la maille, le téléchargement, les dates de tracé et le contexte d'un calcul automatique. |
| `data/raw/meteo_france/` | Emplacement du cache local des archives SIM annuelles compressées. |
| `outputs/` | Emplacement des CSV de résultats et des graphiques. |
| `pyproject.toml` | Métadonnées du paquet, dépendances et association des commandes terminal à leurs fonctions `main`. |
| `requirements.txt` | Installation pratique du projet en mode éditable. |
| `README.md` | Installation et exemples de commandes. |

Les dossiers `data/` et `outputs/` contiennent des données et résultats
locaux, et non le code de calcul. Des fichiers `.pyc` ou `*.egg-info` peuvent
également apparaître après l'exécution ou l'installation : ce sont des
artefacts Python générés, pas des modules supplémentaires à maintenir.

## 3. Données météo en entrée

### 3.1 Formats acceptés par le calculateur

`open_weather_csv(path)` ouvre un fichier texte CSV normal ou, si son suffixe
est `.gz`, un CSV compressé gzip. L'encodage `utf-8-sig` permet aussi de
tolérer un éventuel marqueur BOM au début du fichier. Le séparateur est choisi
en comparant le nombre de points-virgules et de virgules dans la première
ligne.

`read_weather_csv(path, lambx=None, lamby=None)` reconnaît deux familles de
fichiers :

* **CSV standard** : colonnes obligatoires `month`, `day`, `temperature_c`,
  `relative_humidity`, `wind_kmh`, et colonne facultative `rain_mm`. Une pluie
  absente ou vide devient 0. Les colonnes de coordonnées ne sont pas
  nécessaires. Ce format ne prend pas en charge une sélection de maille.
* **QUOT SIM2** : colonnes obligatoires `DATE`, `T`, `HU`, `FF`, `PRELIQ`.
  `DATE` doit être au format `YYYYMMDD`; les valeurs représentent
  respectivement date, température, humidité relative, vent et précipitations
  liquides. `FF`, exprimé en m/s dans le fichier, est converti en km/h par
  multiplication par 3,6. Les autres variables sont utilisées sans
  conversion.

Pour QUOT, les coordonnées `LAMBX` et `LAMBY` sont optionnelles si aucune
maille n'est demandée. Dans ce cas, chaque variable météo est moyennée
séparément entre les lignes disponibles pour une même date : le calcul produit
donc une série spatiale moyenne journalière. Les lignes sont ensuite ordonnées
par date.

Si `lambx` et `lamby` sont tous deux fournis, ils doivent être finis et le
fichier doit être QUOT avec ses deux colonnes de coordonnées. Seules les lignes
de cette maille sont retenues, par égalité exacte des valeurs numériques.
Chaque date sélectionnée doit être unique et les dates doivent être
consécutives ; les dates absentes provoquent une erreur plutôt qu'une série
silencieusement incomplète. Aucune ligne correspondante est aussi une erreur.
Les colonnes météo retenues doivent chacune contenir une valeur pour chaque
date.

Dans les deux formats, les erreurs de conversion indiquent l'enregistrement
concerné. Le calculateur vérifie aussi le mois (1–12), le jour (1–31),
l'humidité relative (0–100 %) et l'absence de vent ou de pluie négatifs. Le
jour est contrôlé comme un numéro de 1 à 31, sans validation calendaire
complète dans le format standard.

### 3.2 Objets échangés entre les étapes

`WeatherDay` est une dataclass immuable contenant :

* `month`, `day` : mois et jour nécessaires aux facteurs saisonniers;
* `temperature_c` : température en °C;
* `relative_humidity` : humidité relative en pourcentage;
* `wind_kmh` : vent en km/h;
* `rain_mm` : précipitations en mm, facultatif et égal à 0 par défaut;
* `date` : date ISO `YYYY-MM-DD` si elle vient du QUOT, sinon `None`;
* `lambx`, `lamby` : coordonnées de la maille lorsqu'une maille QUOT a été
  sélectionnée, sinon `None`.

`FWIResult` est également immuable. Il aplatit dans un seul objet les variables
météo et les valeurs `ffmc`, `dmc`, `dc`, `isi`, `bui`, `fwi`, `dsr`, ainsi que
la date et les coordonnées éventuellement connues. Le CSV est écrit à partir
des champs de cette dataclass.

### 3.3 Lecture et écriture communes

* `open_weather_csv(path)` : `path` est un chemin chaîne ou `Path`. Renvoie un
  flux texte à fermer par le code appelant; sélectionne gzip d'après le suffixe.
* `read_weather_csv(path, lambx, lamby)` : renvoie une liste de `WeatherDay`.
  Les deux coordonnées sont soit absentes, soit données ensemble. Le contenu
  de l'en-tête détermine si le parseur suit le format QUOT ou standard.
* `_read_quot_weather(reader, selected_lambx, selected_lamby)` : parseur interne
  QUOT. Il effectue le filtrage de maille, regroupe les lignes par date,
  calcule les moyennes par champ en mode sans maille, convertit le vent et
  contrôle les doublons/gaps en mode maille. `reader` est un
  `csv.DictReader`; les deux coordonnées sont facultatives mais appariées.
* `write_results_csv(results, path)` : transforme chaque `FWIResult` en
  dictionnaire de champs et écrit l'en-tête suivi des lignes. Une liste vide
  est refusée : un fichier vide ne serait pas un calcul réussi.
* `calculate_from_csv(input_path, output_path, initial_ffmc=85.0,
  initial_dmc=6.0, initial_dc=15.0, lambx=None, lamby=None)` : coordonne la
  lecture, l'initialisation du calculateur, le calcul de toute la série et
  l'écriture. Les états initiaux sont les hypothèses pour la veille du premier
  jour fourni. La fonction renvoie aussi la liste de résultats, utile aux
  appels Python.

## 4. Calcul quotidien du système FWI

### 4.1 Ordre de calcul et état du calculateur

`FWICalculator(initial_ffmc=85.0, initial_dmc=6.0, initial_dc=15.0)` garde en
mémoire les dernières valeurs FFMC, DMC et DC. Les valeurs par défaut sont
celles du programme de référence F-32; elles initialisent le premier jour et
non chaque jour de la série.

`calculate_day(weather)` valide l'observation, calcule les trois codes
d'humidité à partir de leurs valeurs de la veille, calcule les indices de
comportement à partir des codes du jour et du vent, puis dérive le DSR du FWI.
Il met ensuite à jour l'état interne avec les valeurs non arrondies. Le
résultat quotidien conserve les données météo d'origine et toutes les valeurs
calculées.

`calculate_season(weather_days)` prend un itérable ordonné de `WeatherDay` et
appelle `calculate_day` dans cet ordre. Il renvoie une liste. Il ne trie pas
les observations : la chronologie doit donc être correcte à l'entrée.

`_validate_weather(weather)` contrôle les limites du mois, du numéro de jour,
de l'humidité relative et les valeurs négatives de vent/pluie. Les
températures et les valeurs initiales des indices ne font pas l'objet de
contrôles de plage supplémentaires.

### 4.2 FFMC — combustibles fins

`fine_fuel_moisture_code(previous_ffmc, temperature_c,
relative_humidity, wind_kmh, rain_mm)` estime l'humidité de combustibles fins,
puis la reconvertit en FFMC.

1. Il traduit le FFMC de la veille en teneur en eau du combustible.
2. Au-delà de 0,5 mm de pluie, il retranche ce seuil et ajoute l'effet de la
   pluie à la teneur en eau. Une correction supplémentaire s'applique lorsque
   le combustible est déjà très humide; l'humidité est plafonnée à 250.
3. La température et l'humidité déterminent deux teneurs d'équilibre, l'une
   en régime de séchage (`ed`), l'autre en régime d'humidification (`ew`).
4. Si l'humidité est au-dessus de `ed`, la formule de séchage dépend de
   l'humidité, du vent et de la température. Si elle est sous `ew`, la formule
   d'humidification dépend aussi du vent et de la température. Entre les deux,
   la teneur reste inchangée.
5. La teneur finale est reconvertie en FFMC et le résultat est borné entre 0
   et 101 pour respecter la sortie du programme F-32.

Les paramètres sont les codes de la veille et les observations quotidiennes
dans les unités indiquées plus haut. La fonction ne vérifie pas elle-même
toutes les plages des entrées; cette validation est assurée principalement
par `FWICalculator`.

### 4.3 DMC — couche organique superficielle

`duff_moisture_code(previous_dmc, temperature_c, relative_humidity,
rain_mm, month)` traite séparément l'humidification par pluie et le séchage.

* La température utilisée ne descend pas sous -1,1 °C. Le mois indexe le
  facteur `DMC_DAY_LENGTH`.
* Au-dessus de 1,5 mm de pluie, une pluie efficace est calculée. Le DMC
  précédent est converti en humidité initiale; un coefficient `b`, choisi
  selon le niveau du DMC, règle la réponse à la pluie. L'humidité après pluie
  est ensuite reconvertie en DMC, borné au minimum à zéro.
* Une augmentation de séchage dépend de la température plancher, de
  l'humidité relative et du facteur mensuel. Cette augmentation est ajoutée au
  DMC après pluie.

Le mois attendu est compris entre 1 et 12; la classe calculatrice le garantit
avant l'appel. `DMC_DAY_LENGTH` contient une valeur pour chaque mois de janvier
à décembre.

### 4.4 DC — couche organique profonde

`drought_code(previous_dc, temperature_c, rain_mm, month)` commence par
conserver le DC antérieur. Si les précipitations dépassent 2,8 mm, il calcule
une pluie efficace et réduit la sécheresse selon la quantité d'eau
précédemment stockée, représentée par une décroissance exponentielle du DC.
Une conversion logarithmique donne le DC après pluie, sans valeur négative.

La température utilisée est plafonnée par le bas à -2,8 °C. Elle est combinée
au facteur mensuel `DC_DAY_LENGTH` pour former le facteur quotidien `v`, lui
aussi borné à zéro; la moitié de ce facteur est ajoutée au DC après pluie.
Les facteurs DC mensuels peuvent être négatifs en hiver, ce qui réduit le
séchage. Le mois est fourni sous forme 1–12 par le calculateur.

### 4.5 Facteurs saisonniers

`DMC_DAY_LENGTH` et `DC_DAY_LENGTH` sont des tuples de 12 facteurs, dans
l'ordre janvier–décembre. Ils codent l'effet saisonnier de la durée du jour
dans les équations de DMC et DC. Ils ne sont pas calculés à partir de la
latitude ou de la date exacte.

### 4.6 ISI, BUI et FWI — comportement du feu

`fire_behavior_indices(ffmc, dmc, dc, wind_kmh)` renvoie le tuple
`(isi, bui, fwi)` dans cet ordre.

* **ISI** : le FFMC est reconverti en humidité des combustibles fins. Une
  fonction de cette humidité décrit leur facilité d'inflammation; une fonction
  exponentielle du vent décrit l'effet du vent. Leur combinaison donne l'ISI.
* **BUI** : le DMC et le DC sont combinés. Deux régimes mathématiques sont
  utilisés selon que le DMC est inférieur ou égal à 0,4 ou supérieur à ce
  seuil; le cas limite du dénominateur nul est protégé.
* **FWI** : le BUI devient un facteur de disponibilité du combustible par
  deux formules selon qu'il est inférieur ou égal à 80 ou supérieur à 80. Ce
  facteur est combiné à l'ISI. Pour une combinaison supérieure à 1, une
  transformation puissance/logarithme est appliquée; sinon, cette combinaison
  constitue directement le FWI.

La fonction attend des codes déjà calculés pour le jour considéré; elle ne
gère ni les dates, ni les pluies, ni l'état entre deux jours.

### 4.7 DSR — sévérité quotidienne

`daily_severity_rating(fwi)` transforme le FWI en DSR par une puissance de
1,77 multipliée par un coefficient fixe. Le DSR reflète la sévérité
quotidienne associée au niveau de FWI; il n'est pas utilisé pour calculer les
jours suivants.

## 5. Parcours SIM et sélection d'une maille

### 5.1 Trouver l'archive annuelle

`get_annual_resources()` interroge l'API dataset data.gouv.fr définie par
`DATASET_API_URL`, avec un en-tête demandant du JSON et un délai d'attente de
30 secondes. Il ne conserve que les ressources dont le titre commence par
`QUOT_SIM2_`, dont la suite est une année de quatre chiffres, dont le format
annoncé est `csv.gz`, et qui ont une URL. Le résultat est un dictionnaire
`année → URL`. Les problèmes HTTP, réseau, JSON invalide ou absence de
ressources sont signalés comme erreurs.

`REQUIRED_QUOT_COLUMNS` est l'ensemble des colonnes que le programme exige
pour ses opérations : données journalières et coordonnées de grille.

### 5.2 Cache et intégrité du téléchargement

`validate_archive(path)` ouvre le gzip, lit son en-tête, détermine son
séparateur et vérifie que toutes les colonnes QUOT requises sont présentes.
Cela valide l'intégrité de l'enveloppe gzip et de l'en-tête, pas chaque valeur
de toutes les lignes; les lignes pertinentes seront contrôlées à la lecture
du calcul.

`download_archive(url, archive_path)` crée le dossier parent puis télécharge
l'archive dans un fichier temporaire suffixé `.part`. Il refuse un fichier
vide, valide son gzip et son en-tête, puis ne le renomme à son nom définitif
qu'après validation. Le fichier temporaire est supprimé dans tous les cas.
Le délai réseau est de 120 secondes; les erreurs HTTP et réseau sont
converties en messages explicites.

Au lancement, `main()` réutilise un fichier annuel présent dans
`data/raw/meteo_france/` après l'avoir revalidé. `--refresh` force un nouveau
téléchargement. Le fichier téléchargé est l'archive annuelle complète, pas
une extraction limitée à la maille.

### 5.3 Conversion GPS → grille SAFRAN

`SafranGridCell` contient les coordonnées `lambx`, `lamby` de la maille et
sa distance en kilomètres au point GPS demandé.

`find_nearest_safran_cell(latitude, longitude, csv_path,
max_distance_km=8.0)` :

1. vérifie les plages et la finitude des coordonnées GPS ainsi que la limite de
   distance, si elle est activée;
2. projette longitude/latitude de WGS84 (`EPSG:4326`) en Lambert II étendu
   (`EPSG:27572`) via `pyproj`, en respectant l'ordre longitude puis latitude;
3. parcourt le CSV et extrait les couples uniques `LAMBX`, `LAMBY`;
4. interprète ces coordonnées SAFRAN en hectomètres (unité de grille de
   100 mètres), puis prend la maille à distance euclidienne projetée minimale;
5. convertit la distance en kilomètres et refuse par défaut une maille située
   à plus de 8 km.

La limite peut être désactivée par un appel Python avec `None` (la commande
`fwi-run-sim` exige une limite positive via son option CLI). Cette sélection
cherche parmi les mailles effectivement présentes dans le fichier fourni.

`calculate_fwi_for_gps_station(latitude, longitude, input_path, output_path,
max_distance_km=8.0, initial_ffmc=85.0, initial_dmc=6.0, initial_dc=15.0)`
enchaîne la recherche de maille et `calculate_from_csv` filtré sur ses deux
coordonnées. Elle renvoie le couple `(SafranGridCell, résultats)`.

### 5.4 Commande `fwi-run-sim`

La fonction `main()` de `download_sim_data.py` définit le parcours interactif
et non interactif. Les options sont :

| Option | Rôle |
|---|---|
| `--year` | Année de l'archive; si omise, demande interactive. |
| `--latitude`, `--longitude` | Position GPS; ces deux options sont indissociables. |
| `--lambx`, `--lamby` | Coordonnées SAFRAN; elles doivent être fournies ensemble et ne peuvent pas accompagner GPS. |
| `--max-distance-km` | Distance GPS maximale à la maille, 8 km par défaut. |
| `--refresh` | Re-télécharge même si l'archive est déjà en cache. |

Sans coordonnées en ligne de commande, `prompt_coordinates()` demande le type
(`gps` ou maille SAFRAN), puis les deux nombres. Sans année, `prompt_year()`
présente l'intervalle et le nombre d'années trouvées. Ces deux fonctions
refusent de solliciter une entrée si le processus n'a pas de terminal
interactif.

Le programme vérifie que l'année existe dans les ressources publiées et que
les coordonnées sont cohérentes. Il place ensuite l'archive dans
`data/raw/meteo_france/QUOT_SIM2_<année>.csv.gz`, calcule soit la maille la
plus proche du GPS, soit la maille explicite, puis écrit le CSV dans
`outputs/`. Les noms automatiques sont respectivement
`fwi_<année>_gps_<latitude>_<longitude>.csv` et
`fwi_<année>_grid_<lambx>_<lamby>.csv`.

## 6. Commande de calcul CSV manuel

`main()` dans `src/fwi/main.py` expose `fwi-calculate-csv`. Elle requiert
`--input`; `--output` est facultatif. On peut sélectionner exactement une
maille QUOT via `--lambx` et `--lamby`, ou demander la sélection GPS via
`--latitude` et `--longitude`. Les deux coordonnées de chaque paire doivent
être présentes ensemble; GPS et grille ne peuvent pas être combinés.

Sans sortie explicite, le fichier est créé sous `outputs/` avec un nom
`fwi_results.csv`, `fwi_results_<lambx>_<lamby>.csv` ou
`fwi_results_gps_<latitude>_<longitude>.csv`. Dans le cas GPS, le programme
appelle `calculate_fwi_for_gps_station` et affiche la maille retenue et sa
distance. Sinon, il appelle directement `calculate_from_csv`. Le dossier
parent de sortie est créé avant l'écriture.

Cette commande accepte un CSV standard ou un QUOT, et son `--input` n'est pas
restreint à une archive SIM téléchargée par le projet. La sélection GPS
nécessite les colonnes de grille QUOT et la dépendance `pyproj`.

## 7. Tracés Python

### 7.1 Utilitaires communs

* `parse_plot_date(value)` analyse strictement `YYYY-MM-DD` et produit une
  `datetime`; le format doit être exactement celui demandé. En ligne de
  commande, les erreurs sont présentées comme erreurs d'argument.
* `validate_plot_date(dates, marker_date)` ne fait rien sans date repère.
  Sinon, elle vérifie que la date est comprise entre la première et la dernière
  date tracées inclusivement.
* `add_plot_date_marker(ax, marker_date)` ajoute, si nécessaire, une ligne
  rouge verticale en pointillés avec légende.
* `latest_fwi_results(output_dir)` cherche uniquement les noms de résultats
  automatiques `fwi_<année>_gps_*.csv` et `fwi_<année>_grid_*.csv`, puis prend
  le fichier modifié le plus récemment. Les résultats manuels nommés
  `fwi_results...` ne sont pas candidats.
* `read_fwi_run_context(path)` lit la première ligne de résultats automatiques
  et en tire l'année, `lambx`, `lamby`. Ces métadonnées permettent au tracé
  météo de retrouver l'archive et la maille associées.

### 7.2 Tracé météo brut

`read_series(path, field, year, lambx, lamby)` dans `plot_weather.py` lit une
colonne de l'archive météo, regroupe les valeurs par date et renvoie deux
listes ordonnées : dates et moyennes. Quand les coordonnées sont fournies,
seule la maille choisie est retenue. Sans filtre, les lignes de plusieurs
mailles sont moyennées par date. Les dates peuvent venir d'une colonne `DATE`
en format `YYYYMMDD` ou `YYYY-MM-DD`; à défaut, le code combine `month` et
`day` avec l'année passée au paramètre. Les cellules vides sont ignorées et
la colonne doit contenir des valeurs numériques.

`available_fields(path)` lit l'en-tête pour aider le mode interactif; elle
retire `DATE`, `LAMBX` et `LAMBY` de la liste des colonnes à tracer.

`main()` expose `fwi-plot-weather` :

* `--input` remplace l'archive déduite automatiquement;
* `--fwi-results` désigne le calcul automatique dont l'année et la maille
  servent de contexte;
* `--field` est la colonne météo à afficher; sans cette option, une invite est
  affichée dans un terminal;
* `--year` ne sert que si la source a `month`/`day` sans `DATE` (2000 par
  défaut);
* `--lambx` et `--lamby` peuvent remplacer la maille du résultat de référence;
* `--mark-date` ajoute une date repère comprise dans la période;
* `--output` choisit le PNG de destination.

Sans `--input`, le script trouve le dernier résultat automatique, en extrait
l'année et la maille, puis lit l'archive gzip correspondante sous
`data/raw/meteo_france/`. Le tracé représente la série brute retenue, sans
recalcul FWI ni interpolation. Le PNG par défaut est enregistré dans
`outputs/weather_<résultat>_<champ>.png`.

### 7.3 Tracé des indices calculés

`FWI_INDICES` définit les colonnes autorisées : `ffmc`, `dmc`, `dc`, `isi`,
`bui`, `fwi` et `dsr`.

`read_series(path, index, year)` dans `plot_fwi_index.py` vérifie la présence
de la colonne demandée, lit les dates de la colonne ISO `date` ou reconstitue
la date avec `year`, `month` et `day`, convertit les valeurs en nombres et
trie les points chronologiquement.

`main()` expose `fwi-plot-index`. `--input` permet d'indiquer un CSV de
résultats; sans lui, le fichier automatique le plus récemment modifié est
utilisé. `--index` choisit l'indice, `--year` fournit l'année de repli quand
il n'y a pas de colonne `date`, `--mark-date` ajoute la ligne repère et
`--output` choisit le PNG. Les invites interactives pour l'indice sont
réservées aux terminaux; la valeur proposée par défaut est `fwi`. Le fichier
PNG par défaut s'appelle `<nom-du-CSV>_<indice>.png` dans `outputs/`.

Les deux commandes utilisent Matplotlib, une figure de 12 × 5 pouces, des
graduations de dates automatiques, une grille discrète et une résolution de
160 dpi. Elles ferment la figure après son enregistrement.

## 8. Analyse indépendante en R

`R/climate_decomposition.R` accepte jusqu'à deux arguments positionnels :
chemin du CSV, puis dossier de sortie. Les valeurs de repli pointent vers des
chemins de l'ancien fonctionnement autour de `Bases_de_données`; il est donc
préférable de fournir explicitement les chemins depuis la racine du projet.
La variable analysée est fixée dans le script à `T` et la période saisonnière
à 7 jours. Le package R `forecast` est requis.

Le traitement se déroule ainsi :

1. Il vérifie la présence du package, du fichier et des colonnes `DATE` et
   `T`. Il lit un CSV séparé par `;`, avec `.` comme séparateur décimal.
2. Il interprète `DATE` en `YYYYMMDD` et convertit `T` en nombre. Une série
   sans aucune valeur numérique est refusée.
3. Il agrège les valeurs sur toutes les coordonnées en moyenne par jour,
   ignore les valeurs manquantes au sein d'un groupe, trie les dates et retire
   les journées sans moyenne.
4. Il exige au moins deux périodes complètes, soit 14 jours pour la période
   fixe de 7 jours, et refuse toute journée manquante entre le début et la fin.
   Cette régularité est nécessaire à la série temporelle journalière.
5. `stats::stl` avec saisonnalité périodique et option robuste sépare la
   série en tendance, saisonnalité et résidu. `forecast::auto.arima` ajuste
   ensuite un ARIMA saisonnier au résidu STL; la recherche est configurée pour
   être stepwise, sans approximation, sans drift et avec `max.order = 5`.
6. Les valeurs ajustées ARIMA non finies sont remplacées par zéro. Le signal
   estimé est tendance + saisonnalité + résidu ajusté; le bruit est le résidu
   STL moins son ajustement ARIMA.

Le dossier de sortie reçoit :

* `decomposition_T.csv` : dates, moyenne observée, tendance, saisonnalité
  hebdomadaire, résidu STL, résidu ajusté, signal estimé et bruit;
* `resume_modele.txt` : paramètres de la série, dates, détail du modèle ARIMA
  affiché et AICc;
* `decomposition_T.png` : quatre panneaux (série moyenne, tendance,
  saisonnalité, bruit), au format PNG 1200 × 900.

Cette analyse est une moyenne temporelle **spatiale sur toutes les mailles**,
contrairement au parcours FWI automatique qui sélectionne normalement une
maille pour le calcul.

## 9. Installation, dépendances et tests

`pyproject.toml` déclare Python 3.10 ou plus récent, les dépendances
d'exécution `pyproj` et `matplotlib`, et les commandes :

* `fwi-calculate-csv` → `fwi.main:main`;
* `fwi-run-sim` → `fwi.download_sim_data:main`;
* `fwi-plot-weather` → `fwi.plot_weather:main`;
* `fwi-plot-index` → `fwi.plot_fwi_index:main`.

Les autres modules Python utilisés pour CSV, gzip, arguments, dates, calculs
numériques usuels et requêtes HTTP proviennent de la bibliothèque standard.
Le script R a sa dépendance dédiée `forecast`.

Le test `tests/test_sim_gzip.py` exerce notamment l'ouverture des archives
gzip, le filtrage de maille, la conversion du vent, la projection GPS, la
conservation des dates dans les résultats, la validation/téléchargement
d'archives, les invites interactives et la découverte du résultat automatique
par les tracés. Les tests de date contrôlent aussi les dates hors plage et
l'apparence de la ligne repère.
