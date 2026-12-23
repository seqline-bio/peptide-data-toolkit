"""Command line interface. Each invocation reads local files only."""
import argparse
import json
from pathlib import Path
import sys

from . import (__version__, check, compare, convert_records, export_records, load_records,
               load_trace_records, trace)
from .formats import MAX_BYTES, _unique_object, distinguish_sources


def read(path, mapping, loader=load_records, **options):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    return loader(raw, path.name, mapping, **options)


def read_mapping(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Mapping exceeds 5 MiB.")
    try:
        mapping = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_object)
    except RecursionError as exc:
        raise ValueError("Mapping is too deeply nested.") from exc
    if not isinstance(mapping, dict):
        raise ValueError("Use a JSON object mapping original column names to nonempty strings.")
    return mapping


def main(argv=None):
    parser = argparse.ArgumentParser(prog="peptide-data", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="task", required=True)
    for task, help_text in (
        ("check", "Check report records for discrepancies"),
        ("trace", "Check receipts against lot readings, counts and optional COA records"),
        ("compare", "Compare two sets of report records"),
        ("convert", "Normalize headers and convert files"),
    ):
        command = sub.add_parser(task, help=help_text)
        command.add_argument("file", type=Path)
        if task == "compare":
            command.add_argument("other", type=Path)
            command.add_argument("--changes-only", action="store_true",
                                 help="Omit unchanged records and retain unresolved matches")
        if task == "trace":
            command.add_argument("--coa", type=Path, metavar="FILE",
                                 help="Separate report table for a single receipt table. "
                                      "Omit for a workbook with Receipts and COAs sheets.")
        headers = command
        if task == "convert":
            headers = command.add_mutually_exclusive_group()
            headers.add_argument("--preserve-headers", action="store_true",
                                 help="Keep the original column names instead of applying aliases")
            command.add_argument("--show-mapping", action="store_true",
                                 help="Output only the source and destination names and mapping status")
        headers.add_argument("--mapping", type=Path, help="JSON object mapping original to destination headers")
        command.add_argument("-o", "--output", type=Path,
                             help="New .json, .csv, .tsv or .xlsx file (default: JSON to stdout)")
        if task != "convert":
            command.add_argument("--fail-on-conflict", action="store_true", help="Exit 1 when a conflict is found")
    args = parser.parse_args(argv)
    try:
        mapping = read_mapping(args.mapping) if args.mapping else None
        if args.task in ("compare", "trace"):
            other = args.other if args.task == "compare" else args.coa
            if args.task == "trace":
                rows, later = read(args.file, mapping, load_trace_records)
            else:
                rows, later = read(args.file, mapping), None
            if other is not None:
                if later is not None:
                    raise ValueError("Use a receipt-only file with a separate COA table.")
                later = read(other, mapping)
            distinguish_sources(rows, later)
            results = compare(rows, later) if args.task == "compare" else trace(rows, later)
            if args.task == "compare" and args.changes_only:
                results = [row for row in results if row["change_type"] != "unchanged"]
        elif args.task == "convert":
            rows, fields = read(args.file, mapping, convert_records, preserve_headers=args.preserve_headers)
            results = fields if args.show_mapping else rows
        else:
            results = check(read(args.file, mapping))
        if args.output:
            fmt = args.output.suffix[1:].lower()
            if fmt not in {"csv", "tsv", "json", "xlsx"}:
                raise ValueError("Output must end in .csv, .tsv, .json or .xlsx.")
            data = export_records(results, fmt)
            # Never overwrite the input file, any other file or a symbolic link.
            with args.output.open("xb") as out:
                out.write(data)
        else:
            sys.stdout.buffer.write(export_records(results, "json") + b"\n")
        return int(getattr(args, "fail_on_conflict", False) and any(
            result["severity"] == "conflict" for result in results
        ))
    except (OSError, ValueError, ImportError) as exc:
        print(f"peptide-data: {exc}", file=sys.stderr)
        return 2
