"""Arguments and reporting shared by the catsHTM management commands."""

from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db.models import QuerySet
from tom_targets.models import Target

from ...enrich import Written


def add_target_arguments(parser: ArgumentParser) -> None:
    parser.add_argument("pks", nargs="*", type=int, metavar="PK", help="target ids")
    parser.add_argument("--all", action="store_true", help="every target with an RA/Dec")
    parser.add_argument(
        "--overwrite", action="store_true", help="replace values targets already have"
    )
    parser.add_argument("--dry-run", action="store_true", help="query, but write nothing")
    parser.add_argument(
        "--batch-size", type=int, default=500, help="positions per catsHTM query (500)"
    )


def select_targets(command: BaseCommand, options: dict[str, Any]) -> QuerySet[Any]:
    pks: list[int] = options["pks"]
    if options["all"] == bool(pks):
        raise CommandError("give target ids or --all (not both)")
    if options["batch_size"] < 1:
        raise CommandError("--batch-size must be at least 1")
    if options["all"]:
        return Target.objects.all()
    targets = Target.objects.filter(pk__in=pks)
    missing = sorted(set(pks) - set(targets.values_list("pk", flat=True)))
    if missing:
        command.stderr.write(f"No targets with ids {missing}")
    return targets


def summary(counts: Counter[Written], dry_run: bool) -> str:
    order = list(Written)
    parts = [f"{outcome.value}: {counts[outcome]}" for outcome in order if counts[outcome]]
    text = ", ".join(parts) or "no targets"
    return f"{text} (dry run)" if dry_run else text
