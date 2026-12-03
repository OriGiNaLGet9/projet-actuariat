# Se repérer dans le code

Pour une explication complète des fonctions, de leurs paramètres et des flux
de données, consulte [fonctionnement_detaille.md](fonctionnement_detaille.md).

## Organisation

- `src/fwi/main.py` expose la commande de calcul FWI.
- `src/fwi/csv_utilisation.py` lit les CSV météo et écrit les résultats.
- `src/fwi/class_weather_day.py` et `src/fwi/class_fwi_result.py` définissent
  les données échangées par le calculateur.
- `src/fwi/FWI_calculator_class.py` orchestre les calculs jour après jour.
- `src/fwi/FFMC_calculation.py`, `src/fwi/DMC_calculations.py` et
  `src/fwi/DC_calculation.py` calculent les codes d'humidité.
- `src/fwi/fire_behavior_index.py` calcule ISI, BUI et FWI;
  `src/fwi/daily_severity.py` calcule DSR.
- `src/fwi/station_fwi.py` relie des coordonnées GPS à une maille SAFRAN.
- `src/fwi/download_sim_data.py` télécharge l'archive annuelle et lance le
  calcul pour une maille.
- `src/fwi/plot_utils.py` retrouve le résultat automatique le plus récent.
- `src/fwi/plot_weather.py` trace une colonne météo de l'archive correspondant
  au dernier calcul.
- `src/fwi/plot_fwi_index.py` trace un indice du dernier résultat FWI.
- `R/climate_decomposition.R` réalise l'analyse STL/ARIMA facultative.

## Flux de calcul

```text
CSV météo
  └── csv_utilisation.read_weather_csv
        └── WeatherDay
              └── FWICalculator
                    └── FWIResult
                          └── CSV de résultats
                                └── plot_fwi_index
```

`plot_weather` lit l'archive brute associée au dernier calcul, sans recalculer
ni moyenner les données météo. Il trace uniquement la maille SAFRAN qui a
servi au calcul FWI.

## Données et résultats locaux

`fwi-run-sim` stocke les archives annuelles complètes dans
`data/raw/meteo_france/` et les résultats calculés dans `outputs/`. Ces
dossiers sont ignorés par Git. Une archive existante est réutilisée; passe
`--refresh` pour télécharger la version mise à jour.

Les scripts de tracé choisissent automatiquement le résultat FWI le plus
récent et retrouvent l'archive associée. Les arguments `--input` et
`--output` permettent toutefois d'utiliser des fichiers différents. Le
script R facultatif reste indépendant et demande toujours son fichier météo.
