"""
Initialise un calculateur du système canadien FWI.

Définit les valeurs initiales des trois indices d'humidité (FFMC, DMC
et DC), qui serviront de valeurs de départ pour le calcul des journées
suivantes. Par défaut, les valeurs standard du programme F-32 sont
utilisées.

Args:
    initial_ffmc (float): Valeur initiale du FFMC (85.0 par défaut).
    initial_dmc (float): Valeur initiale du DMC (6.0 par défaut).
    initial_dc (float): Valeur initiale du DC (15.0 par défaut).

Returns:
    None: Initialise les attributs de l'objet.
"""

from .FFMC_calculation import fine_fuel_moisture_code
from .DMC_calculations import duff_moisture_code
from .DC_calculation import drought_code
from .fire_behavior_index import fire_behavior_indices
from .daily_severity import daily_severity_rating

from .class_weather_day import WeatherDay
from .class_fwi_result import FWIResult
from typing import Iterable

class FWICalculator:

    """
    Effectue le calcul quotidien des indices du système canadien FWI.

    Cette classe centralise les calculs des différents indices du système
    FWI. Elle conserve les valeurs des indices d'humidité des combustibles
    (FFMC, DMC et DC) afin de les utiliser comme valeurs initiales lors
    du calcul de la journée suivante.

    Les valeurs initiales par défaut correspondent aux valeurs standard
    utilisées dans le programme Fortran F-32 :
        - FFMC : 85.0
        - DMC : 6.0
        - DC : 15.0

    Attributes:
        ffmc (float): Dernière valeur calculée du FFMC.
        dmc (float): Dernière valeur calculée du DMC.
        dc (float): Dernière valeur calculée du DC.

    Methods:
        calculate_day(weather): Calcule les indices FWI pour une journée.
        calculate_season(weather_days): Calcule les indices FWI pour une succession de journées.
    """

    def __init__(
        self,
        initial_ffmc: float = 85.0,
        initial_dmc: float = 6.0,
        initial_dc: float = 15.0,
    ) -> None:
        self.ffmc = float(initial_ffmc)
        self.dmc = float(initial_dmc)
        self.dc = float(initial_dc)

    def calculate_day(self, weather: WeatherDay) -> FWIResult:
        _validate_weather(weather)

        ffmc_today = fine_fuel_moisture_code(
            self.ffmc,
            weather.temperature_c,
            weather.relative_humidity,
            weather.wind_kmh,
            weather.rain_mm,
        )
        dmc_today = duff_moisture_code(
            self.dmc,
            weather.temperature_c,
            weather.relative_humidity,
            weather.rain_mm,
            weather.month,
        )
        dc_today = drought_code(
            self.dc,
            weather.temperature_c,
            weather.rain_mm,
            weather.month,
        )
        isi, bui, fwi = fire_behavior_indices(
            ffmc_today, dmc_today, dc_today, weather.wind_kmh
        )
        dsr = daily_severity_rating(fwi)

        # Carry forward unrounded values, as in the standard FORTRAN program.
        self.ffmc, self.dmc, self.dc = ffmc_today, dmc_today, dc_today

        return FWIResult(
            month=weather.month,
            day=weather.day,
            temperature_c=weather.temperature_c,
            relative_humidity=weather.relative_humidity,
            wind_kmh=weather.wind_kmh,
            rain_mm=weather.rain_mm,
            ffmc=ffmc_today,
            dmc=dmc_today,
            dc=dc_today,
            isi=isi,
            bui=bui,
            fwi=fwi,
            dsr=dsr,
            date=weather.date,
            lambx=weather.lambx,
            lamby=weather.lamby,
        )

    def calculate_season(
        self, weather_days: Iterable[WeatherDay]
    ) -> list[FWIResult]:
        return [self.calculate_day(day) for day in weather_days]


def _validate_weather(weather: WeatherDay) -> None:
    if not 1 <= weather.month <= 12:
        raise ValueError(f"month must be between 1 and 12; got {weather.month}")
    if not 1 <= weather.day <= 31:
        raise ValueError(f"day must be between 1 and 31; got {weather.day}")
    if not 0.0 <= weather.relative_humidity <= 100.0:
        raise ValueError("relative_humidity must be between 0 and 100")
    if weather.wind_kmh < 0.0 or weather.rain_mm < 0.0:
        raise ValueError("wind_kmh and rain_mm cannot be negative")
