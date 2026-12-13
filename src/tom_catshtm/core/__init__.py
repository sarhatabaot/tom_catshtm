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
from .hosts import (
    GLADEPLUS,
    HostGalaxy,
    HostProfile,
    find_host,
    find_hosts,
    host_from_source,
    pick_host,
)
from .names import jname, source_name
from .results import CatalogMatch, CatalogSource
from .service import CatsHTMService, check_position

__all__ = [
    "DEFAULT_CACHE_DIR",
    "DEFAULT_CATALOGS",
    "DEFAULT_LOCATIONS",
    "GLADEPLUS",
    "WAO_DATA_URL",
    "CatalogMatch",
    "CatalogNotFound",
    "CatalogSource",
    "CatalogUnavailable",
    "CatsHTMConfig",
    "CatsHTMPluginError",
    "CatsHTMService",
    "ConfigurationError",
    "HostGalaxy",
    "HostProfile",
    "InvalidQuery",
    "check_position",
    "find_host",
    "find_hosts",
    "host_from_source",
    "jname",
    "pick_host",
    "source_name",
    "validate_catalog_name",
]
