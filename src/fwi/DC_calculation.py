"""
Calcule l'indice de sécheresse des couches profondes (DC).

Détermine la valeur quotidienne du DC à partir de sa valeur de la veille,
de la température, des précipitations et du facteur saisonnier associé
au mois. Le calcul prend en compte l'effet des précipitations sur les
réserves en eau des couches organiques profondes.

Args:
    previous_dc (float): Valeur du DC de la veille.
    temperature_c (float): Température à midi, en degrés Celsius.
    rain_mm (float): Précipitations des dernières 24 heures, en millimètres.
    month (int): Mois de l'année, de 1 (janvier) à 12 (décembre).

Returns:
    float: Valeur quotidienne calculée du DC.
"""

from math import exp, log
from .Monthly_factors import DC_DAY_LENGTH

def drought_code(
    previous_dc: float,
    temperature_c: float,
    rain_mm: float,
    month: int,
) -> float:
    """Calculate today's DC using equations (18)–(23)."""
    # Rainfall effect, equations (18)–(21).
    post_rain_dc = previous_dc
    if rain_mm > 2.8:
        effective_rain = 0.83 * rain_mm - 1.27
        q0 = 800.0 * exp(-previous_dc / 400.0)
        qr = q0 + 3.937 * effective_rain
        # Guard the logarithm against non-positive round-off/pathological input.
        post_rain_dc = max(0.0, 400.0 * log(800.0 / qr))

    # Equation (22): temperature floor and non-negative V.
    t = max(temperature_c, -2.8)
    v = (0.36 * (t + 2.8) + DC_DAY_LENGTH[month - 1]) / 2.0
    v = max(0.0, v)

    return post_rain_dc + 0.5 * v