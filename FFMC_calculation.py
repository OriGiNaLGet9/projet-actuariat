"""
Calcule l'indice d'humidité des combustibles fins (FFMC).

Détermine la valeur quotidienne du FFMC à partir de la valeur de la veille
et des observations météorologiques du jour. Le calcul prend en compte
les effets des précipitations, du séchage et de l'humidification des
combustibles fins.

Args:
    previous_ffmc (float): Valeur du FFMC de la veille.
    temperature_c (float): Température à midi, en degrés Celsius.
    relative_humidity (float): Humidité relative, en pourcentage (0 à 100).
    wind_kmh (float): Vitesse du vent, en kilomètres par heure.
    rain_mm (float): Précipitations des dernières 24 heures, en millimètres.

Returns:
    float: Valeur quotidienne calculée du FFMC, comprise entre 0 et 101.
"""

from math import exp, sqrt

def fine_fuel_moisture_code(
    previous_ffmc: float,
    temperature_c: float,
    relative_humidity: float,
    wind_kmh: float,
    rain_mm: float,
) -> float:
    """Calculate today's FFMC using equations (1)–(10)."""
    h, t, w, rain = relative_humidity, temperature_c, wind_kmh, rain_mm

    # Convert yesterday's FFMC to fine-fuel moisture content.
    moisture = 147.2 * (101.0 - previous_ffmc) / (59.5 + previous_ffmc)

    # Rain effect: omit the rain routine when rainfall is <= 0.5 mm.
    if rain > 0.5:
        effective_rain = rain - 0.5
        if moisture <= 150.0:
            moisture += (
                42.5 * effective_rain
                * exp(-100.0 / (251.0 - moisture))
                * (1.0 - exp(-6.93 / effective_rain))
            )
        else:
            moisture += (
                42.5 * effective_rain
                * exp(-100.0 / (251.0 - moisture))
                * (1.0 - exp(-6.93 / effective_rain))
                + 0.0015 * (moisture - 150.0) ** 2 * sqrt(effective_rain)
            )
        moisture = min(moisture, 250.0)

    # Equilibrium moisture contents for drying and wetting.
    common = 0.18 * (21.1 - t) * (1.0 - exp(-0.115 * h))
    ed = 0.942 * h**0.679 + 11.0 * exp((h - 100.0) / 10.0) + common
    ew = 0.618 * h**0.753 + 10.0 * exp((h - 100.0) / 10.0) + common

    if moisture > ed:
        # Drying rate, equations (6a) and (6b).
        k0 = (
            0.424 * (1.0 - (h / 100.0) ** 1.7)
            + 0.0694 * sqrt(w) * (1.0 - (h / 100.0) ** 8)
        )
        kd = k0 * 0.581 * exp(0.0365 * t)
        final_moisture = ed + (moisture - ed) / (10.0**kd)

    elif moisture < ew:
        # Wetting rate, equations (7a) and (7b), using Ew.
        k1 = (
            0.424 * (1.0 - (ew / 100.0) ** 1.7)
            + 0.0694 * sqrt(w) * (1.0 - (ew / 100.0) ** 8)
        )
        kw = k1 * 0.581 * exp(0.0365 * t)
        final_moisture = ew - (ew - moisture) / (10.0**kw)

    else:
        final_moisture = moisture

    ffmc = 59.5 * (250.0 - final_moisture) / (147.2 + final_moisture)
    # Program F-32 prevents out-of-range FFMC output.
    return min(101.0, max(0.0, ffmc))