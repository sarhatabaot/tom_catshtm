"""``manage.py catshtm_crossmatch``: store each target's nearest catalog source as extras."""

from __future__ import annotations

from argparse import ArgumentParser
from collections.abc import Sequence
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from tom_targets.base_models import BaseTarget

from ...conf import get_service
from ...core import CatalogSource, CatsHTMPluginError
from ...enrich import Written, enrich_targets, has_source, write_source_extras
from ._targets import add_target_arguments, select_targets, summary


class Command(BaseCommand):
    help = (
        "Cross-match targets with a catsHTM catalog and store the nearest source's named "
        "columns as '<catalog>.<column>' extras, plus '<catalog>.separation_arcsec'. "
        "Targets that already have extras of that catalog are left alone unless --overwrite."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        add_target_arguments(parser)
        parser.add_argument("--catalog", help="catalog name (default: the first of CATALOGS)")
        parser.add_argument("--radius", type=float, help="search radius in arcsec")

    def handle(self, *args: Any, **options: Any) -> None:
        targets = select_targets(self, options)
        service = get_service()
        try:
            catalog, radius = service.resolve(options["catalog"], options["radius"])
        except CatsHTMPluginError as exc:
            raise CommandError(str(exc)) from None
        overwrite: bool = options["overwrite"]
        verbose = options["verbosity"] >= 2

        def lookup(ras: Sequence[float], decs: Sequence[float]) -> list[CatalogSource | None]:
            matches = service.match_many(ras, decs, catalog, radius, nearest=True)[catalog]
            return [match.nearest for match in matches]

        def write(target: BaseTarget, source: CatalogSource | None) -> Written:
            return write_source_extras(target, catalog, source, overwrite=overwrite)

        def report(target: BaseTarget, source: CatalogSource | None, outcome: Written) -> None:
            if verbose:
                found = f" at {source.distance_arcsec:.1f}″" if source else ""
                self.stdout.write(f"{target.name}: {outcome.value}{found}")

        try:
            counts = enrich_targets(
                targets,
                lookup=lookup,
                write=write,
                done=has_source(catalog, overwrite),
                batch_size=options["batch_size"],
                dry_run=options["dry_run"],
                report=report,
            )
        except CatsHTMPluginError as exc:
            raise CommandError(f"{exc} (targets written so far are kept)") from None
        self.stdout.write(f"{catalog} within {radius:g}″: {summary(counts, options['dry_run'])}")
