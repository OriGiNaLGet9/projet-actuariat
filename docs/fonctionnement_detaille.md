# Fonctionnement détaillé du projet

Ce document décrit le code présent dans `src/fwi/` et `R/` : son organisation,
le cheminement des données, le rôle et les paramètres des fonctions, ainsi que
les fichiers produits. Il explique les traitements sans recopier leur
implémentation ligne par ligne.
Pour visualiser le parcours d'une exécution GPS de `fwi-run-sim`, consulte
[schema_fwi_run_sim_gps.md](schema_fwi_run_sim_gps.md).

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

### Esprit de conception : séparer acquisition, parsing et calcul

Le parcours Python ne passe pas directement un fichier CSV aux équations
FWI. Il sépare quatre responsabilités :

1. **Acquérir** la source : l'utilisateur fournit un fichier à
   `fwi-calculate-csv`, ou `fwi-run-sim` trouve et télécharge une archive
   annuelle.
2. **Parser** le format source : les lecteurs reconnaissent les colonnes,
   les dates et les valeurs, puis convertissent les données vers une forme
   interne cohérente.
3. **Calculer** les indices à partir d'objets journaliers indépendants du
   format d'origine.
4. **Restituer** les résultats dans un CSV ou un graphique.

Un **parser** est donc le composant qui lit une représentation externe (ici
principalement CSV) et la transforme en données structurées que le programme
peut utiliser. Le code s'appuie sur le parseur CSV de la bibliothèque standard
Python (`csv.DictReader`) plutôt que de découper les lignes manuellement.
`read_weather_csv` joue le rôle de répartiteur : il inspecte l'en-tête et
choisit le traitement du format QUOT ou du format standard. Ces traitements
convertissent ensuite les enregistrements en `WeatherDay`, le format commun
attendu par le calculateur.

Cette séparation permet de garder les formules indépendantes des noms de
colonnes d'un fournisseur : les transformations propres au QUOT (date,
conversion du vent, sélection de maille ou moyenne spatiale) sont faites
avant le calcul. Les parsers des tracés ont une autre responsabilité : ils
lisent soit une variable de l'archive météo, soit un CSV de résultats afin de
produire des séries datées à tracer.

Le mot *parser* est aussi utilisé pour `argparse`, mais dans un autre sens :
`argparse` lit les options de commande (`--year`, `--latitude`, `--input`,
etc.), pas le contenu des fichiers météo.

```text
CSV météo / archive SIM
        │
        ├── parcours manuel : fwi-calculate-csv
        │
        └── parcours SIM : fwi-run-sim
                 ├── API JSON → URL de l'archive annuelle
                 ├── téléchargement/cache QUOT_SIM2 (.csv.gz)
                 └── choix d'une maille SAFRAN
        │
        ▼
parser CSV → WeatherDay → FWICalculator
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
| `src/fwi/` | Package Python regroupant les commandes, l'ingestion, les modèles, les calculs et les tracés. |
| `src/fwi/cli/` | Points d'entrée terminal; sépare l'interprétation des options de la logique de calcul et de tracé. |
| `src/fwi/cli/calculate_csv.py` | `main()` de `fwi-calculate-csv`; valide les options et route vers le calcul manuel ou GPS. |
| `src/fwi/cli/run_sim.py` | `main()` de `fwi-run-sim`, avec les invites interactives et l'orchestration du parcours SIM. |
| `src/fwi/cli/summary.py` | Affiche le FWI maximal sur la dernière fenêtre de 7 jours ou sur celle précédant une date donnée. |
| `src/fwi/cli/plot_weather.py`, `src/fwi/cli/plot_index.py` | Parseurs d'options et orchestration des deux commandes de tracé. |
| `src/fwi/ingestion/` | Récupération et parsing des archives/données météo, ainsi que sélection de maille. |
| `src/fwi/ingestion/weather_csv.py` | Ouverture des CSV/gzip, parsing des formats météo et écriture du CSV de résultats. |
| `src/fwi/ingestion/sim_archive.py` | Découverte, téléchargement, cache et validation des archives SIM. |
| `src/fwi/ingestion/safran.py` | Projection GPS et recherche de la maille SAFRAN la plus proche. |
| `src/fwi/models/weather_day.py`, `src/fwi/models/fwi_result.py` | Structures immuables des observations journalières et des résultats calculés. |
| `src/fwi/calculations/workflow.py` | Relie parsing météo, calcul de série et écriture; orchestre aussi le calcul demandé par GPS. |
| `src/fwi/calculations/calculator.py` | Enchaîne les calculs jour après jour et conserve FFMC, DMC et DC. |
| `src/fwi/calculations/ffmc.py`, `dmc.py`, `dc.py` | Calcul des trois codes d'humidité. |
| `src/fwi/calculations/monthly_factors.py` | Facteurs saisonniers de longueur du jour pour DMC et DC. |
| `src/fwi/calculations/fire_behavior.py`, `daily_severity.py` | Calcul de ISI/BUI/FWI puis de DSR. |
| `src/fwi/plotting/utils.py` | Date repère, découverte du dernier calcul automatique et lecture de son contexte. |
| `src/fwi/plotting/weather.py`, `index.py` | Lecture des séries et fonctions d'enregistrement des graphiques météo et FWI. |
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

### 3.1 Acquisition et parsing des données

Les deux commandes de calcul ne récupèrent pas leurs données de la même
façon :

* **`fwi-calculate-csv`** ne télécharge rien. L'utilisateur fournit le chemin
  vers un fichier local avec `--input`. Le lecteur ouvre ce fichier et
  détermine son format à partir de l'en-tête.
* **`fwi-run-sim`** récupère d'abord les métadonnées du jeu de données sur
  data.gouv.fr. La réponse de cette API est du JSON : `json.load` la parse
  pour en extraire l'URL de l'archive correspondant à l'année choisie.
  `download_archive` télécharge ensuite les octets de l'archive gzip dans le
  cache local `data/raw/meteo_france/`. Avant de garder le fichier sous son
  nom définitif, `validate_archive` l'ouvre et parse son en-tête pour vérifier
  qu'il s'agit bien d'une archive gzip lisible avec les colonnes attendues.
  Aux exécutions suivantes, le cache est réutilisé après cette même validation;
  `--refresh` force la récupération d'une nouvelle copie.

Après acquisition, le parsing du QUOT passe par `open_weather_csv` puis par
`csv.DictReader`. Le premier choisit le lecteur texte ou gzip selon le suffixe
`.gz`; le second associe chaque valeur à son nom de colonne. Le séparateur
(`;` ou `,`) est détecté depuis l'en-tête. `read_weather_csv` regarde les noms
de colonnes et dirige les lignes vers le parseur QUOT ou vers celui du CSV
standard. Les parsers valident et normalisent ces lignes; ils ne calculent pas
les indices FWI.

Quand une position GPS est utilisée, `find_nearest_safran_cell` parse d'abord
l'archive pour extraire les coordonnées de toutes les mailles disponibles et
choisir la plus proche. La lecture météo est ensuite effectuée pour ne garder
que cette maille et construire les `WeatherDay`. Avec `--lambx` et `--lamby`,
la recherche GPS est sautée et le lecteur sélectionne directement les lignes
de la maille demandée. Sans sélection de maille, le parseur QUOT regroupe les
observations par date et en calcule la moyenne spatiale.

Le parseur du calcul n'est pas réutilisé tel quel pour les tracés : le tracé
météo lit seulement la colonne demandée et ses dates, tandis que le tracé
d'indice lit le CSV de résultats. L'analyse R utilise encore son propre
lecteur (`read.csv`). Chaque lecteur adapte donc son entrée au besoin de
l'étape concernée.

### 3.2 Formats acceptés par le calculateur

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

### 3.3 Objets échangés entre les étapes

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

### 3.4 Lecture, écriture et orchestration

Dans `src/fwi/ingestion/weather_csv.py` :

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

Dans `src/fwi/calculations/workflow.py`, `calculate_from_csv(input_path,
output_path, initial_ffmc=85.0, initial_dmc=6.0, initial_dc=15.0, lambx=None,
lamby=None)` coordonne la lecture, l'initialisation du calculateur, le calcul
de toute la série et l'écriture. Les états initiaux sont les hypothèses pour
la veille du premier jour fourni. La fonction renvoie aussi la liste de
résultats, utile aux appels Python.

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
2. utilise `pyproj.Transformer` pour projeter les coordonnées géographiques
   WGS84 (`EPSG:4326`) dans le système projeté Lambert II étendu (`EPSG:27572`).
   L'appel transmet `(longitude, latitude)` parce que `always_xy=True` impose
   l'ordre x/y, même si les coordonnées de l'utilisateur sont données
   latitude puis longitude. Le résultat `target_x`, `target_y` est en mètres;
3. parse le CSV et extrait les couples uniques `LAMBX`, `LAMBY` réellement
   présents dans l'archive;
4. convertit les coordonnées SAFRAN en mètres en les multipliant par 100,
   car les colonnes QUOT sont exprimées en hectomètres. Pour chaque maille,
   il calcule la distance euclidienne entre le point projeté et les coordonnées
   de chaque maille, puis retient la distance la plus petite;
5. recalcule cette distance avec `hypot`, la convertit en kilomètres et refuse
   par défaut une maille située à plus de 8 km.

Il ne s'agit donc pas de remplacer directement les degrés par des valeurs
`LAMBX`/`LAMBY`. Le point GPS est d'abord exprimé dans un plan métrique; il est
ensuite associé à la maille disponible la plus proche. Cette projection est
nécessaire pour comparer des distances en mètres, alors que longitude et
latitude sont des angles et que leurs écarts ne représentent pas partout la
même distance au sol. Le détail de cette étape et un exemple numérique sont
présentés dans [le schéma GPS](schema_fwi_run_sim_gps.md).

La limite peut être désactivée par un appel Python avec `None` (la commande
`fwi-run-sim` exige une limite positive via son option CLI). Cette sélection
cherche parmi les mailles effectivement présentes dans le fichier fourni.

`calculate_fwi_for_gps_station(latitude, longitude, input_path, output_path,
max_distance_km=8.0, initial_ffmc=85.0, initial_dmc=6.0, initial_dc=15.0)`
dans `src/fwi/calculations/workflow.py` enchaîne la recherche de maille et
`calculate_from_csv` filtré sur ses deux coordonnées. Elle renvoie le couple
`(SafranGridCell, résultats)`. La recherche géographique seule reste dans
`src/fwi/ingestion/safran.py`; cela évite de mélanger la sélection des données
et l'orchestration du calcul.

### 5.4 Commande `fwi-run-sim`

La fonction `main()` de `src/fwi/cli/run_sim.py` définit le parcours interactif
et non interactif. Les options sont :

| Option | Rôle |
|---|---|
| `--year` | Année de l'archive; si omise, demande interactive. |
| `--latitude`, `--longitude` | Position GPS; ces deux options sont indissociables. |
| `--lambx`, `--lamby` | Coordonnées SAFRAN; elles doivent être fournies ensemble et ne peuvent pas accompagner GPS. |
| `--date YYYY-MM-DD` | Date de référence facultative; affiche le FWI maximal des 7 jours calendaires précédents, sans inclure cette date. |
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

Après le calcul, `print_recent_fwi_max()` dans `src/fwi/cli/summary.py`
affiche le FWI maximal et sa date. Sans `--date`, la fenêtre correspond aux
7 jours calendaires se terminant à la date la plus récente des résultats.
Avec `--date YYYY-MM-DD`, elle couvre les dates allant de J-7 à J-1 : la date
de référence J n'est pas incluse. Si aucune observation n'existe dans la
fenêtre, la commande signale une erreur.

## 6. Commande de calcul CSV manuel

`main()` dans `src/fwi/cli/calculate_csv.py` expose `fwi-calculate-csv`. Elle requiert
`--input`; `--output` est facultatif. On peut sélectionner exactement une
maille QUOT via `--lambx` et `--lamby`, ou demander la sélection GPS via
`--latitude` et `--longitude`. Les deux coordonnées de chaque paire doivent
être présentes ensemble; GPS et grille ne peuvent pas être combinés.
Cette commande accepte également `--date YYYY-MM-DD` avec la même définition
de fenêtre que `fwi-run-sim`. Cette option exige que les résultats aient des
dates; elle ne peut donc pas être utilisée avec un CSV standard sans dates.
Sans `--date`, un CSV daté utilise la fenêtre de 7 jours se terminant à sa
date la plus récente, tandis qu'un CSV non daté utilise ses 7 derniers
enregistrements calculés.

Sans sortie explicite, le fichier est créé sous `outputs/` avec un nom
`fwi_results.csv`, `fwi_results_<lambx>_<lamby>.csv` ou
`fwi_results_gps_<latitude>_<longitude>.csv`. Dans le cas GPS, le programme
appelle `calculate_fwi_for_gps_station` et affiche la maille retenue et sa
distance. Sinon, il appelle directement `calculate_from_csv`. Le dossier
parent de sortie est créé avant l'écriture.

Cette commande accepte un CSV standard ou un QUOT, et son `--input` n'est pas
restreint à une archive SIM téléchargée par le projet. La sélection GPS
nécessite les colonnes de grille QUOT et la dépendance `pyproj`.

### Comment `main()` interprète la commande et choisit le traitement

Dans `src/fwi/cli/calculate_csv.py`, `main()` commence par construire un
`argparse.ArgumentParser`. Ce parser-là traite la ligne de commande : il
convertit les valeurs fournies après `--input`, `--output` ou les coordonnées
en objets `Path` ou nombres (`float`), affiche l'aide avec `--help` et signale
les options invalides. Il ne lit pas le contenu du CSV météo.

Les options ont les rôles suivants :

* `--input` est un `Path` obligatoire vers le CSV ou le CSV gzip;
* `--output` est un `Path` facultatif; s'il est omis, `main()` choisit un nom
  selon le mode de sélection;
* `--lambx` et `--lamby` sont des nombres représentant les coordonnées d'une
  maille SAFRAN, et non des coordonnées GPS;
* `--latitude` et `--longitude` sont des nombres GPS en degrés décimaux;
* `--date` est une date stricte au format `YYYY-MM-DD`; elle définit la fin
  exclusive de la période de sept jours à résumer.

Après `parse_args()`, `main()` effectue des contrôles de cohérence entre les
options : les coordonnées de grille doivent être fournies par paire, les
coordonnées GPS aussi, et les deux modes ne peuvent pas être utilisés en même
temps. `parser.error(...)` arrête alors la commande en affichant l'erreur et
l'usage attendu; aucune tentative de lecture ou de calcul ne commence.

Si l'utilisateur n'a pas donné `--output`, le nom dépend des options :
`fwi_results_gps_<latitude>_<longitude>.csv` pour GPS,
`fwi_results_<lambx>_<lamby>.csv` pour une maille explicite, ou
`fwi_results.csv` sans sélection. Ces chemins par défaut sont ancrés dans le
dossier `outputs/` du projet, calculé depuis l'emplacement du module. Un
chemin explicite relatif passé à `--output`, lui, est interprété relativement
au dossier courant du terminal. Dans les deux cas, le dossier parent est créé
avant l'écriture.

Enfin, `main()` route le travail sans analyser elle-même les lignes météo :

* avec GPS, elle appelle `calculate_fwi_for_gps_station`, qui trouve la maille
  SAFRAN la plus proche puis lance le calcul pour cette maille;
* sans GPS, elle appelle `calculate_from_csv` en lui transmettant les
  coordonnées de grille éventuelles.

Après le retour de ces fonctions, elle affiche la maille retenue en mode GPS,
puis le FWI maximal pour la période choisie, le nombre de journées calculées
et le chemin du CSV produit.

Le lien entre le nom de commande tapé dans le terminal et cette fonction est
déclaré dans `pyproject.toml` :
`fwi-calculate-csv = "fwi.cli.calculate_csv:main"`. Lors de l'installation du
paquet, le système d'installation crée l'exécutable qui importe
`fwi.cli.calculate_csv` et appelle `main()`. Le bloc de fin de
`calculate_csv.py` permet aussi de lancer directement le module Python; dans
les deux cas, c'est le même corps de fonction qui est exécuté.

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

`read_series(path, field, year, lambx, lamby)` dans
`src/fwi/plotting/weather.py` lit une
colonne de l'archive météo, regroupe les valeurs par date et renvoie deux
listes ordonnées : dates et moyennes. Quand les coordonnées sont fournies,
seule la maille choisie est retenue. Sans filtre, les lignes de plusieurs
mailles sont moyennées par date. Les dates peuvent venir d'une colonne `DATE`
en format `YYYYMMDD` ou `YYYY-MM-DD`; à défaut, le code combine `month` et
`day` avec l'année passée au paramètre. Les cellules vides sont ignorées et
la colonne doit contenir des valeurs numériques.

`available_fields(path)` dans `src/fwi/plotting/weather.py` lit l'en-tête pour
aider le mode interactif; elle
retire `DATE`, `LAMBX` et `LAMBY` de la liste des colonnes à tracer.

`main()` dans `src/fwi/cli/plot_weather.py` expose `fwi-plot-weather` :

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

`read_series(path, index, year)` dans `src/fwi/plotting/index.py` vérifie la présence
de la colonne demandée, lit les dates de la colonne ISO `date` ou reconstitue
la date avec `year`, `month` et `day`, convertit les valeurs en nombres et
trie les points chronologiquement.

`main()` dans `src/fwi/cli/plot_index.py` expose `fwi-plot-index`. `--input`
permet d'indiquer un CSV de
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

* `fwi-calculate-csv` → `fwi.cli.calculate_csv:main`;
* `fwi-run-sim` → `fwi.cli.run_sim:main`;
* `fwi-plot-weather` → `fwi.cli.plot_weather:main`;
* `fwi-plot-index` → `fwi.cli.plot_index:main`.

Les autres modules Python utilisés pour CSV, gzip, arguments, dates, calculs
numériques usuels et requêtes HTTP proviennent de la bibliothèque standard.
Le script R a sa dépendance dédiée `forecast`.

Le test `tests/test_sim_gzip.py` exerce notamment l'ouverture des archives
gzip, le filtrage de maille, la conversion du vent, la projection GPS, la
conservation des dates dans les résultats, la validation/téléchargement
d'archives, les invites interactives et la découverte du résultat automatique
par les tracés. Les tests de date contrôlent aussi les dates hors plage et
l'apparence de la ligne repère.
