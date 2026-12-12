"""Flight data providers."""


class HistoricalDataUnavailable(RuntimeError):
    """The configured archive cannot be served."""
