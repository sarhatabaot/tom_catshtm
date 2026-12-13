"""TOM Toolkit plugin for catsHTM catalog cone searches and cross-matching."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("tom-catshtm")
except PackageNotFoundError:  # running from a source tree without an install
    __version__ = "0+unknown"
