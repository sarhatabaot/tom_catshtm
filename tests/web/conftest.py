"""Fixtures for the Django layer: settings pointing at the synthetic catalog, users, targets."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from django.contrib.auth.models import User
from guardian.shortcuts import assign_perm
from tom_targets.base_models import BaseTarget
from tom_targets.models import Target

from tests.conftest import SynthCatalog


@pytest.fixture
def catshtm_settings(settings: Any, synth_catalog: SynthCatalog) -> dict[str, Any]:
    """``settings.CATSHTM`` reading the synthetic catalog, run synchronously."""
    value: dict[str, Any] = {
        "LOCATIONS": [str(synth_catalog.root)],
        "CATALOGS": {"SYNTH": 30},
        "TASK_BACKEND": "sync",
    }
    settings.CATSHTM = value
    return value


@pytest.fixture
def set_catshtm(settings: Any, catshtm_settings: dict[str, Any]) -> Callable[..., None]:
    """Change some ``CATSHTM`` keys for one test: ``set_catshtm(TASK_BACKEND="...")``."""

    def apply(**changes: Any) -> None:
        settings.CATSHTM = {**catshtm_settings, **changes}

    return apply


@pytest.fixture
def user(db: Any) -> User:
    return User.objects.create_user("observer", password="pw")


@pytest.fixture
def other_user(db: Any) -> User:
    return User.objects.create_user("stranger", password="pw")


def make_target(name: str, ra: float | None, dec: float | None, **extra: Any) -> BaseTarget:
    fields: dict[str, Any] = {"name": name, "type": "SIDEREAL", "ra": ra, "dec": dec, **extra}
    if hasattr(Target, "Permissions"):  # TOM 3.x: private, so permissions decide
        fields["permissions"] = Target.Permissions.PRIVATE
    return Target.objects.create(**fields)


@pytest.fixture
def target(user: User, synth_catalog: SynthCatalog) -> BaseTarget:
    """A target at the synthetic catalog's central source, viewable by ``user`` only."""
    created = make_target("host-test", *synth_catalog.center)
    assign_perm(f"{Target._meta.app_label}.view_target", user, created)
    return created
