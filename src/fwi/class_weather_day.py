from dataclasses import dataclass

@dataclass(frozen=True)
class WeatherDay:
    """
    Représente les observations météorologiques d'une journée.

    Cette classe regroupe les variables météorologiques nécessaires
    au calcul quotidien des indices du système canadien FWI.

    Attributes:
        month (int): Mois de l'année (1 à 12).
        day (int): Jour du mois.
        temperature_c (float): Température à midi, en degrés Celsius.
        relative_humidity (float): Humidité relative à midi, en pourcentage.
        wind_kmh (float): Vitesse du vent à midi, en kilomètres par heure.
        rain_mm (float): Précipitations des dernières 24 heures,
            en millimètres.
    """
    month: int
    day: int
    temperature_c: float
    relative_humidity: float
    wind_kmh: float
    rain_mm: float = 0.0
    date: str | None = None
    lambx: float | None = None
    lamby: float | None = None
