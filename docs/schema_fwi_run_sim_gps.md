# Parcours d'une commande `fwi-run-sim` avec coordonnées GPS

Ce schéma suit une exécution typique telle que :

```bash
fwi-run-sim --year 2025 --latitude 44.874071 --longitude -1.087376 \
  --date 2025-08-16
```

Le parcours utilise l'archive SIM annuelle complète, mais ne calcule le FWI
que pour la maille SAFRAN la plus proche des coordonnées GPS. `--date` est
facultatif; lorsqu'il est fourni, la commande affiche le FWI maximal du 9 au
15 août 2025, la date de référence elle-même étant exclue.

## Schéma des fichiers et appels

```mermaid
flowchart TD
    cmd["Terminal<br/>fwi-run-sim --year ... --latitude ... --longitude ...<br/>[--date YYYY-MM-DD]"]
    entry["pyproject.toml<br/>fwi-run-sim → fwi.cli.run_sim:main"]
    cli["src/fwi/cli/run_sim.py<br/>main(): parse les options et orchestre le parcours"]

    cmd --> entry --> cli

    cli --> resources["src/fwi/ingestion/sim_archive.py<br/>get_annual_resources()"]
    resources --> api["API data.gouv.fr<br/>JSON → années et URL des archives"]
    api --> year{"Année disponible ?"}
    year -- non --> error["parser.error()<br/>arrêt avec message d'erreur"]
    year -- oui --> gps["Coordonnées GPS<br/>arguments ou prompt_coordinates()<br/>validation latitude / longitude"]

    gps --> cache{"Archive locale présente<br/>et --refresh absent ?"}
    cache -- oui --> cached_validate["validate_archive(path)<br/>vérifie gzip et colonnes requises"]
    cache -- non --> download["download_archive(url, path)<br/>télécharge en .part"]
    download --> downloaded_validate["validate_archive(.part)<br/>puis renommage en archive définitive"]
    cached_validate --> archive[("data/raw/meteo_france/<br/>QUOT_SIM2_<année>.csv.gz")]
    downloaded_validate --> archive

    archive --> workflow["src/fwi/calculations/workflow.py<br/>calculate_fwi_for_gps_station()"]
    workflow --> grid["src/fwi/ingestion/safran.py<br/>find_nearest_safran_cell()"]
    grid --> project["Transforme GPS EPSG:4326<br/>vers Lambert II étendu EPSG:27572"]
    project --> nearest["Parcourt les coordonnées LAMBX/LAMBY<br/>choisit la maille la plus proche<br/>limite par défaut : 8 km"]
    nearest --> cell["SafranGridCell<br/>LAMBX, LAMBY, distance"]

    cell --> parse["src/fwi/ingestion/weather_csv.py<br/>calculate_from_csv() → read_weather_csv()"]
    archive --> parse
    parse --> csvreader["open_weather_csv()<br/>puis csv.DictReader et _read_quot_weather()"]
    csvreader --> days["WeatherDay par jour<br/>maille filtrée, dates triées<br/>FF converti de m/s en km/h"]

    days --> calculator["src/fwi/calculations/calculator.py<br/>FWICalculator.calculate_season()"]
    calculator --> moisture["ffmc.py, dmc.py, dc.py<br/>calculate_day() conserve l'état<br/>d'un jour au suivant"]
    moisture --> behavior["fire_behavior.py : ISI, BUI, FWI<br/>daily_severity.py : DSR"]
    behavior --> result["FWICalculator construit un FWIResult<br/>modèle défini dans models/fwi_result.py"]
    result --> writer["write_results_csv()<br/>src/fwi/ingestion/weather_csv.py"]
    writer --> output[("outputs/fwi_<année>_gps_<br/>latitude_longitude.csv")]

    cell --> mapped["Retour au CLI<br/>affiche la maille et sa distance"]
    result --> summary["src/fwi/cli/summary.py<br/>print_recent_fwi_max()<br/>sans --date : 7 jours jusqu'à la dernière date<br/>avec --date J : fenêtre J-7 à J-1"]
    summary --> done["Affiche le FWI maximal<br/>le nombre de jours et le chemin du CSV"]
    output --> done
```

## Comment la conversion GPS → Lambert fonctionne

Le code concerné est `find_nearest_safran_cell()` dans
`src/fwi/ingestion/safran.py`. Il ne transforme pas directement une latitude et
une longitude en identifiants `LAMBX` et `LAMBY`; il projette le point GPS dans
un plan métrique, puis choisit parmi les mailles disponibles celle qui en est
la plus proche.

1. **Entrée GPS en degrés.** L'utilisateur fournit une latitude et une
   longitude en degrés décimaux, dans le système géographique WGS84
   (`EPSG:4326`). Le code vérifie que latitude est entre -90 et 90, longitude
   entre -180 et 180, et que les deux nombres sont finis.
2. **Projection vers Lambert II étendu.** `pyproj.Transformer` est configuré
   de `EPSG:4326` vers `EPSG:27572`. Ce dernier est un système projeté utilisé
   ici pour la grille SAFRAN, avec des coordonnées métriques x/y. La conversion
   n'est pas une multiplication simple : c'est une transformation
   cartographique qui tient compte de la projection et de son origine.
3. **Ordre des coordonnées.** Le transformateur est créé avec
   `always_xy=True`, ce qui impose de lui donner x puis y. Pour un point GPS,
   cela signifie **longitude puis latitude**, même si l'interface et la
   fonction présentent les paramètres dans l'ordre latitude, longitude. Le
   code appelle donc `transform(longitude, latitude)`. `errcheck=True` demande
   à `pyproj` de signaler une transformation invalide au lieu de renvoyer une
   valeur d'échec silencieuse.
4. **Résultat projeté.** La transformation renvoie `(target_x, target_y)` en
   mètres dans EPSG:27572. Par exemple, pour latitude `44.874071` et longitude
   `-1.087376`, le résultat est approximativement `x = 329 409 m`,
   `y = 1 991 824 m`. Ce sont les coordonnées projetées du point, pas encore
   les coordonnées d'une maille SAFRAN.
5. **Comparaison avec les mailles QUOT.** Le fichier contient les colonnes
   `LAMBX` et `LAMBY` en hectomètres (une unité vaut 100 m). Le code récupère
   les couples distincts présents dans le fichier, les convertit en mètres
   (`x_cell = LAMBX × 100`, `y_cell = LAMBY × 100`) et compare chacun au point
   projeté avec une distance euclidienne dans le plan.
6. **Choix et contrôle de distance.** Le couple dont la distance est la plus
   petite devient la `SafranGridCell`. Cette distance est convertie en
   kilomètres et comparée à `max_distance_km` (8 km par défaut). Si la maille
   la plus proche dépasse la limite, le calcul est interrompu avec une erreur;
   le programme n'associe pas silencieusement le point à une maille éloignée.

On peut résumer l'opération ainsi :

```text
(longitude, latitude) en degrés
       │ pyproj : EPSG:4326 → EPSG:27572
       ▼
(target_x, target_y) en mètres
       │ comparaison avec (100 × LAMBX, 100 × LAMBY)
       ▼
maille SAFRAN la plus proche + distance en kilomètres
```

Le seuil de 8 km contrôle l'association GPS → grille; il ne modifie ni les
coordonnées de la maille ni les observations météo qui seront ensuite lues.

## À retenir

1. **La commande et le calcul sont séparés.** `pyproject.toml` relie le nom
   terminal à `main()` dans `cli/run_sim.py`. Ce module gère les options,
   vérifie les coordonnées et appelle les fonctions spécialisées.
2. **L'API est consultée à chaque lancement** par `get_annual_resources()`
   pour connaître les années et leurs URL. Si l'archive choisie existe déjà,
   elle est réutilisée et revalidée; `--refresh` force son téléchargement.
3. **La sélection GPS parcourt l'archive pour trouver les mailles.** Le point
   GPS est projeté dans le même système de coordonnées que la grille SAFRAN.
   Une fois la meilleure maille retenue, l'archive est lue à nouveau pour
   extraire les observations météo de cette seule maille.
4. **Le parser ne calcule pas le FWI.** `csv.DictReader` et
   `_read_quot_weather()` transforment les colonnes QUOT en objets
   `WeatherDay`; `FWICalculator` effectue ensuite les calculs jour après jour.
5. **La sortie de `fwi-run-sim` est un CSV de résultats**, pas un graphique.
   Les commandes `fwi-plot-index` et `fwi-plot-weather` peuvent ensuite
   produire les graphiques.

Les étapes interactives (`prompt_year()` et `prompt_coordinates()`) ne sont
utilisées que si l'année ou les coordonnées correspondantes ne sont pas
fournies en options. Pour GPS, la distance maximale est de 8 km par défaut;
elle peut être modifiée avec `--max-distance-km`.
