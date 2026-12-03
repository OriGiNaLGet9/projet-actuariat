from dataclasses import dataclass

@dataclass(frozen=True)
class FWIResult:
    """
    Regroupe les données météorologiques et les indices FWI calculés
    pour une journée.

    Cette classe permet de conserver dans un même objet les observations
    météorologiques utilisées et les résultats obtenus lors du calcul
    des indices du système canadien FWI.

    Attributes:
        weather (WeatherDay): Données météorologiques de la journée.
        ffmc (float): Indice d'humidité des combustibles fins.
        dmc (float): Indice d'humidité de la litière et des couches
            organiques superficielles.
        dc (float): Indice de sécheresse des couches organiques profondes.
        isi (float): Indice de propagation initiale du feu.
        bui (float): Indice de disponibilité du combustible.
        fwi (float): Indice global de danger météorologique d'incendie.
        dsr (float): Indice quotidien de sévérité.
    """
    month: int
    day: int
    temperature_c: float
    relative_humidity: float
    wind_kmh: float
    rain_mm: float
    ffmc: float
    dmc: float
    dc: float
    isi: float
    bui: float
    fwi: float
    dsr: float
    date: str | None = None
    lambx: float | None = None
    lamby: float | None = None