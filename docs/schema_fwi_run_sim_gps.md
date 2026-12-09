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
    grid --> nearest["Parcourt les coordonnées LAMBX/LAMBY<br/>choisit la maille la plus proche<br/>limite par défaut : 8 km"]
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

## À retenir

1. **La commande et le calcul sont séparés.** `pyproject.toml` relie le nom
   terminal à `main()` dans `cli/run_sim.py`. Ce module gère les options,
   vérifie les coordonnées et appelle les fonctions spécialisées.
2. **L'API est consultée à chaque lancement** par `get_annual_resources()`
   pour connaître les années et leurs URL. Si l'archive choisie existe déjà,
   elle est réutilisée et revalidée; `--refresh` force son téléchargement.
3. **La sélection GPS parcourt l'archive pour trouver les mailles.** Le point
   GPS est associé à la maille SAFRAN la plus proche. Une fois la meilleure
   maille retenue, l'archive est lue à nouveau pour extraire les observations
   météo de cette seule maille.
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
