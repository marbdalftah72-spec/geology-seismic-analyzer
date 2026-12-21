"""Geology Seismic Analyzer.

A standard-library-only toolkit for seismic catalogs, waveform analysis,
hypocenter location, geological context, hazard estimation and reporting.
"""
from .api import SeismicAPI
from .catalog import EventCatalog
from .errors import DuplicateError, FormatError, NotFoundError, SeismicError, ValidationError
from .models import Fault, PhasePick, RockLayer, SeismicEvent, Station
from .waveform import Waveform, generate_synthetic

__version__ = "1.0.0"
__all__ = ["SeismicAPI", "EventCatalog", "SeismicEvent", "Station", "PhasePick",
           "Fault", "RockLayer", "Waveform", "generate_synthetic",
           "SeismicError", "ValidationError", "NotFoundError", "DuplicateError",
           "FormatError", "__version__"]
