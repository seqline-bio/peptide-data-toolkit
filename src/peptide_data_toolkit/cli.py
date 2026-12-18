"""Command line interface. Each invocation reads local files only."""
import argparse
import json
from pathlib import Path
import sys

from . import __version__, check, compare, export_records, load_records, trace


def read(path, mapping):
    with path.open("rb") as stream:
        raw = stream.read(5 * 1024 * 1024 + 1)
    return load_records(raw, path.name, mapping)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="peptide-data", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="task", required=True)
    for task, help_text in (
        ("check", "Check report records for discrepancies"),
        ("trace", "Reconcile lots and package counts in receipt records"),
        ("compare", "Compare two sets of report records"),
        ("convert", "Normalize headers and convert files"),
    ):
        command = sub.add_parser(task, help=help_text)
        command.add_argument("file", type=Path)
        if task == "compare":
            command.add_argument("other", type=Path)
        command.add_argument("--mapping", type=Path, help="JSON object mapping original to canonical headers")
        command.add_argument("-o", "--output", type=Path, help="New .json, .csv or .xlsx file (default: JSON to stdout)")
        if task != "convert":
            command.add_argument("--fail-on-conflict", action="store_true", help="Exit 1 when a conflict is found")
    args = parser.parse_args(argv)
    try:
        mapping = None
        if args.mapping:
            mapping = json.loads(args.mapping.read_text(encoding="utf-8-sig"))
            if not isinstance(mapping, dict) or not all(isinstance(v, str) and v.strip() for v in mapping.values()):
                raise ValueError("Use a JSON object mapping original column names to nonempty strings.")
        rows = read(args.file, mapping)
        if args.task == "compare":
            later = read(args.other, mapping)
            if args.file.name == args.other.name:
                for prefix, group in (("A", rows), ("B", later)):
                    for row in group:
                        row["_source"] = prefix + " - " + row["_source"]
            results = compare(rows, later)
        elif args.task == "convert":
            results = rows
        else:
            results = {"check": check, "trace": trace}[args.task](rows)
        if args.output:
            fmt = args.output.suffix[1:].lower()
            if fmt not in {"csv", "json", "xlsx"}:
                raise ValueError("Output must end in .csv, .json or .xlsx.")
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
