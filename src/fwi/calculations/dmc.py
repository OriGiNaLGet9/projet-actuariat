"""
Calcule l'indice d'humidité de la litière et des couches organiques (DMC).

Détermine la valeur quotidienne du DMC à partir de sa valeur de la veille,
des conditions météorologiques et du facteur de longueur du jour associé
au mois. Le calcul tient compte de l'effet des précipitations et du
séchage de la matière organique.

Args:
    previous_dmc (float): Valeur du DMC de la veille.
    temperature_c (float): Température à midi, en degrés Celsius.
    relative_humidity (float): Humidité relative, en pourcentage (0 à 100).
    rain_mm (float): Précipitations des dernières 24 heures, en millimètres.
    month (int): Mois de l'année, de 1 (janvier) à 12 (décembre).

Returns:
    float: Valeur quotidienne calculée du DMC.
"""

from math import exp, log
from .monthly_factors import DMC_DAY_LENGTH

def duff_moisture_code(
    previous_dmc: float,
    temperature_c: float,
    relative_humidity: float,
    rain_mm: float,
    month: int,
) -> float:

    h, rain = relative_humidity, rain_mm
    t = max(temperature_c, -1.1)
    le = DMC_DAY_LENGTH[month - 1]

    # Rainfall effect, equations (11)–(15).
    post_rain_dmc = previous_dmc
    if rain > 1.5:
        effective_rain = 0.92 * rain - 1.27
        initial_moisture = 20.0 + exp(5.6348 - previous_dmc / 43.43)

        if previous_dmc <= 33.0:
            b = 100.0 / (0.5 + 0.3 * previous_dmc)
        elif previous_dmc <= 65.0:
            b = 14.0 - 1.3 * log(previous_dmc)
        else:
            b = 6.2 * log(previous_dmc) - 17.2

        moisture_after_rain = (
            initial_moisture
            + (1000.0 * effective_rain)
            / (48.77 + b * effective_rain)
        )
        # Convert moisture content back to DMC.
        # La constante 244.72 est intégrée dans le coefficient 5.6348.
        post_rain_dmc = 43.43 * (5.6348 - log(moisture_after_rain - 20.0))
        post_rain_dmc = max(0.0, post_rain_dmc)

    # Facteur 100 simplifié par rapport à l'algorithme original (identique au code Fortran)
    drying_factor = 1.894 * (t + 1.1) * (100.0 - h) * (le * 0.0001)
    return post_rain_dmc + drying_factor
