from __future__ import annotations

import math
from typing import Any

import pytest

from tom_catshtm.core import (
    WAO_DATA_URL,
    CatsHTMConfig,
    ConfigurationError,
    InvalidQuery,
    validate_catalog_name,
)


def test_defaults_use_wao_data_and_gladeplus() -> None:
    config = CatsHTMConfig()
    assert config.locations == (WAO_DATA_URL,)
    assert config.cache_dir == "~/.cache/catsHTM"
    assert dict(config.catalogs) == {"GLADEplus": 30.0}
    assert config.default_catalog == "GLADEplus"
    assert config.default_radius("GLADEplus") == 30.0
    assert config.verify_tls is True


def test_from_mapping_none_and_empty_give_defaults() -> None:
    assert CatsHTMConfig.from_mapping(None) == CatsHTMConfig()
    assert CatsHTMConfig.from_mapping({}) == CatsHTMConfig()


def test_from_mapping_full() -> None:
    config = CatsHTMConfig.from_mapping(
        {
            "LOCATIONS": ["/data/catsHTM", WAO_DATA_URL],
            "CACHE_DIR": "/data/cache",
            "CATALOGS": {"GLADEplus": 20, "GAIADR3": 2.5},
            "VERIFY_TLS": False,
            "MAX_RADIUS_ARCSEC": 600,
        }
    )
    assert config.locations == ("/data/catsHTM", WAO_DATA_URL)
    assert config.cache_dir == "/data/cache"
    assert dict(config.catalogs) == {"GLADEplus": 20.0, "GAIADR3": 2.5}
    assert config.default_catalog == "GLADEplus"
    assert config.verify_tls is False
    assert config.max_radius_arcsec == 600.0


def test_catalogs_mapping_is_read_only() -> None:
    config = CatsHTMConfig(catalogs={"GLADEplus": 30})
    with pytest.raises(TypeError):
        config.catalogs["X"] = 1.0  # pyright: ignore[reportIndexIssue]


@pytest.mark.parametrize(
    ("mapping", "message"),
    [
        ({"LOCATION": ["/x"]}, "unknown keys"),
        ({"LOCATIONS": "/data/catsHTM"}, "must be a list"),
        ({"LOCATIONS": []}, "non-empty"),
        ({"LOCATIONS": [""]}, "invalid entry"),
        ({"CACHE_DIR": ""}, "CACHE_DIR"),
        ({"CATALOGS": {}}, "at least one"),
        ({"CATALOGS": {"../etc": 5}}, "not a valid catalog name"),
        ({"CATALOGS": {"GLADEplus": 0}}, "positive"),
        ({"CATALOGS": {"GLADEplus": -1}}, "positive"),
        ({"CATALOGS": {"GLADEplus": math.nan}}, "positive"),
        ({"CATALOGS": {"GLADEplus": True}}, "number"),
        ({"CATALOGS": {"GLADEplus": "30"}}, "number"),
        ({"CATALOGS": {"GLADEplus": 7200}}, "exceeds MAX_RADIUS_ARCSEC"),
        ({"VERIFY_TLS": "yes"}, "VERIFY_TLS"),
        ({"MAX_RADIUS_ARCSEC": 0}, "positive"),
    ],
)
def test_invalid_mappings_raise(mapping: dict[str, Any], message: str) -> None:
    with pytest.raises(ConfigurationError, match=message):
        CatsHTMConfig.from_mapping(mapping)


def test_non_mapping_raises() -> None:
    with pytest.raises(ConfigurationError, match="must be a dict"):
        CatsHTMConfig.from_mapping(["GLADEplus"])  # pyright: ignore[reportArgumentType]


def test_default_radius_for_unconfigured_catalog_raises() -> None:
    with pytest.raises(InvalidQuery, match="no default radius"):
        CatsHTMConfig().default_radius("WISE")


@pytest.mark.parametrize("name", ["GLADEplus", "GAIADR3", "SDSSDR10", "ztfDR1var", "2MASS"])
def test_valid_catalog_names(name: str) -> None:
    assert validate_catalog_name(name) == name


@pytest.mark.parametrize("name", ["", "../etc", "a/b", "a b", ".hidden", "x" * 65, None, 3])
def test_invalid_catalog_names(name: object) -> None:
    with pytest.raises(InvalidQuery):
        validate_catalog_name(name)
