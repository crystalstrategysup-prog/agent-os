"""Inspect an existing local evidence index, or explicitly declare external work."""
import argparse
import json
from pathlib import Path

from . import codex_evidence as evidence
from .safeio import read_json_input


def main(argv, *, home=None):
    parser = argparse.ArgumentParser(prog="agentos codex-evidence", allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("report", "export"):
        command = sub.add_parser(action, help="List one page of local observations; export omits local paths")
        command.add_argument("--limit", type=int, default=20)
        command.add_argument("--before", metavar="ID")
    sub.add_parser("show", help="Resolve a single observation to its private source").add_argument("id")
    sub.add_parser("record", help="Record an explicit unmanaged declaration").add_argument("--input", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        root = evidence.user_home(home)
        if args.action == "record":
            result = evidence.declaration(root, read_json_input(args.input))
        elif args.action == "show":
            result = evidence.show(root, args.id)
        else:
            result = evidence.report(root, limit=args.limit, before=args.before, portable=args.action == "export")
    except evidence.STORE_ERRORS as exc:
        # Storage and parser errors may embed local file paths or input fragments.
        from .safeio import GateError
        code = str(exc) if isinstance(exc, GateError) and str(exc).isidentifier() else "evidence_input_or_store_unavailable"
        print(json.dumps({"status": "UNAVAILABLE", "error": code}))
        return 2
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0
