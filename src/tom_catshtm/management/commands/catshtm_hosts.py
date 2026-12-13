"""``manage.py catshtm_hosts``: store targets' host galaxies as ``host_*`` extras."""

from __future__ import annotations

from argparse import ArgumentParser, BooleanOptionalAction
from collections.abc import Sequence
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from tom_targets.base_models import BaseTarget

from ...conf import get_service, get_settings
from ...core import CatsHTMPluginError, ConfigurationError, HostGalaxy, find_hosts
from ...enrich import Written, enrich_targets, has_host, write_host_extras
from ._targets import add_target_arguments, select_targets, summary


class Command(BaseCommand):
    help = (
        "Find each target's host galaxy (CATSHTM['HOST_GALAXY'], GLADEplus by default) and "
        "store it as host_galaxy, host_id, host_redshift, host_distance_mpc, ... extras. "
        "Targets that already have host_galaxy are left alone unless --overwrite."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        add_target_arguments(parser)
        parser.add_argument("--radius", type=float, help="search radius in arcsec")
        parser.add_argument(
            "--require-distance",
            action=BooleanOptionalAction,
            default=None,
            help="take the nearest galaxy that has a luminosity distance",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        targets = select_targets(self, options)
        try:
            profile = get_settings().host.with_options(
                radius_arcsec=options["radius"], require_distance=options["require_distance"]
            )
        except ConfigurationError as exc:
            raise CommandError(str(exc)) from None
        service = get_service()
        overwrite: bool = options["overwrite"]
        verbose = options["verbosity"] >= 2

        def lookup(ras: Sequence[float], decs: Sequence[float]) -> list[HostGalaxy | None]:
            return find_hosts(service, ras, decs, profile)

        def write(target: BaseTarget, host: HostGalaxy | None) -> Written:
            return write_host_extras(target, host, overwrite=overwrite)

        def report(target: BaseTarget, host: HostGalaxy | None, outcome: Written) -> None:
            if verbose:
                found = f" {host.name} at {host.separation_arcsec:.1f}″" if host else ""
                self.stdout.write(f"{target.name}: {outcome.value}{found}")

        try:
            counts = enrich_targets(
                targets,
                lookup=lookup,
                write=write,
                done=has_host(overwrite),
                batch_size=options["batch_size"],
                dry_run=options["dry_run"],
                report=report,
            )
        except CatsHTMPluginError as exc:
            raise CommandError(f"{exc} (targets written so far are kept)") from None
        self.stdout.write(summary(counts, options["dry_run"]))
