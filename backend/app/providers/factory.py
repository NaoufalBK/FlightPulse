from functools import lru_cache

from .opensky import OpenSkyProvider
from .historical import HistoricalProvider
from .synthetic import SyntheticProvider
from ..config import settings


@lru_cache(maxsize=1)
def get_provider():
    if settings.data_mode == "live":
        return OpenSkyProvider()
    if settings.data_mode == "historical":
        return HistoricalProvider()
    return SyntheticProvider()
