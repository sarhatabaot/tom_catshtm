"""Django-free access to catsHTM catalogs, in degrees and arcsec.

>>> from tom_catshtm.core import CatsHTMConfig, CatsHTMService
>>> service = CatsHTMService(CatsHTMConfig(locations=("/data/catsHTM",)))  # doctest: +SKIP
>>> match = service.cone_search(261.2758, 28.8654, "GLADEplus", 30)  # doctest: +SKIP

This package must never import Django (see docs/agent-rules/catshtm.md).
"""

from .config import (
    DEFAULT_CACHE_DIR,
    DEFAULT_CATALOGS,
    DEFAULT_LOCATIONS,
    WAO_DATA_URL,
    CatsHTMConfig,
    validate_catalog_name,
)
from .errors import (
    CatalogNotFound,
    CatalogUnavailable,
    CatsHTMPluginError,
    ConfigurationError,
    InvalidQuery,
)
from .results import CatalogMatch, CatalogSource
from .service import CatsHTMService, check_position

__all__ = [
    "DEFAULT_CACHE_DIR",
    "DEFAULT_CATALOGS",
    "DEFAULT_LOCATIONS",
    "WAO_DATA_URL",
    "CatalogMatch",
    "CatalogNotFound",
    "CatalogSource",
    "CatalogUnavailable",
    "CatsHTMConfig",
    "CatsHTMPluginError",
    "CatsHTMService",
    "ConfigurationError",
    "InvalidQuery",
    "check_position",
    "validate_catalog_name",
]
