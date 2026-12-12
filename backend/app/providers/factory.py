from functools import lru_cache

from .opensky import OpenSkyProvider
from .synthetic import SyntheticProvider
from ..config import settings


@lru_cache(maxsize=1)
def get_provider():
    if settings.data_mode == "live":
        return OpenSkyProvider()
    if settings.data_mode == "historical":
        from .historical import HistoricalProvider

        return HistoricalProvider()
    return SyntheticProvider()
