"""
Calcule les indices de comportement du feu : ISI, BUI et FWI.

Utilise les indices d'humidité des combustibles (FFMC, DMC et DC) ainsi
que la vitesse du vent pour estimer la propagation initiale du feu (ISI),
la disponibilité du combustible (BUI) et l'indice global de danger
météorologique d'incendie (FWI).

Args:
    ffmc (float): Indice d'humidité des combustibles fins.
    dmc (float): Indice d'humidité de la litière et des couches organiques.
    dc (float): Indice de sécheresse des couches profondes.
    wind_kmh (float): Vitesse du vent, en kilomètres par heure.

Returns:
    tuple[float, float, float]: Trois valeurs dans l'ordre suivant :
        - ISI : indice de propagation initiale.
        - BUI : indice de disponibilité du combustible.
        - FWI : indice global de danger météorologique d'incendie.
"""

from math import exp, log

def fire_behavior_indices(
    ffmc: float, dmc: float, dc: float, wind_kmh: float
) -> tuple[float, float, float]:
    """Calculate ISI, BUI and FWI using equations (24)–(30)."""
    # FFMC moisture content, inverse of equation (10).
    fine_moisture = 147.2 * (101.0 - ffmc) / (59.5 + ffmc)

    wind_function = exp(0.05039 * wind_kmh)
    fine_fuel_function = (
        91.9 * exp(-0.1386 * fine_moisture)
        * (1.0 + fine_moisture**5.31 / 4.93e7)
    )
    isi = 0.208 * wind_function * fine_fuel_function

    # Buildup Index, equations (27a) and (27b).
    if dmc <= 0.4:
        denominator = dmc + 0.4
        bui = 0.8 * dmc * dc / denominator if denominator != 0.0 else 0.0
    else:
        bui = dmc - (
            1.0 - 0.8 * dc / (dmc + 0.4)
        ) * (0.92 + (0.0114 * dmc) ** 1.7)

    # DMC function and Fire Weather Index.
    if bui <= 80.0:
        f_d = 0.626 * bui**0.809 + 2.0
    else:
        f_d = 1000.0 / (25.0 + 108.64 * exp(-0.023 * bui))

    b = 0.1 * isi * f_d
    if b > 1.0:
        fwi = exp(2.72 * (0.434 * log(b)) ** 0.647)
    else:
        fwi = b

    return isi, bui, fwi