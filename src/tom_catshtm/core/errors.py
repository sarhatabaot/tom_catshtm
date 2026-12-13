"""Errors raised by :mod:`tom_catshtm.core`.

Everything the core raises on purpose is a :class:`CatsHTMPluginError`, so callers (views,
management commands, CAST code) can catch one type and show its message to a user.
"""

from __future__ import annotations


class CatsHTMPluginError(Exception):
    """Base class for every error raised on purpose by ``tom_catshtm``."""


class ConfigurationError(CatsHTMPluginError):
    """The ``CATSHTM`` configuration is invalid."""


class InvalidQuery(CatsHTMPluginError, ValueError):
    """The query's position, radius or catalog name is invalid."""


class CatalogNotFound(CatsHTMPluginError):
    """None of the configured locations has the catalog."""


class CatalogUnavailable(CatsHTMPluginError):
    """The catalog could not be read: a folder is missing, a download failed, or a file is
    unreadable. Usually temporary or an operational problem, unlike :class:`CatalogNotFound`.
    """
