"""Extractor CLI — single entrypoint for register / stats / run.

Run:
    cd ~/kg-factory/modules/extractor
    python cli.py register
    python cli.py stats
    python cli.py run                   # Stages B-E (not yet implemented)
    python cli.py run --studio=plan     # one studio
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Make extractor's flat layout importable without pip install.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from core import state


STUDIO_IDS = ("git", "plan", "handoff", "transcript")


def cmd_register(args: argparse.Namespace) -> int:
    """Delegate to register_all_kinds.main() so logic lives in one place."""
    from register_all_kinds import main
    return main()


def cmd_stats(args: argparse.Namespace) -> int:
    summary = state.stats(config.EXTRACTOR_STATE_DB)
    if not summary:
        print(f"State DB {config.EXTRACTOR_STATE_DB} is empty or missing — run `register` then a `run` first.")
        return 0
    print(f"Extractor state ({config.EXTRACTOR_STATE_DB}):")
    for studio, counts in sorted(summary.items()):
        print(f"  {studio:12s}  files={counts['files']:4d}  events_emitted={counts['events']:6d}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    studios = [args.studio] if args.studio else list(STUDIO_IDS)
    mode = "DRY-RUN" if args.dry_run else "LIVE"
    print(f"[run] {mode}  studios={studios}  limit_files={args.limit_files}")
    print()

    dispatched: dict[str, dict] = {}
    for sid in studios:
        if sid == "plan":
            from studios.plan.extractor import run as plan_run
            print(f"=== plan ===")
            dispatched["plan"] = plan_run(dry_run=args.dry_run, limit_files=args.limit_files)
            print()
        elif sid == "handoff":
            from studios.handoff.extractor import run as handoff_run
            print(f"=== handoff ===")
            dispatched["handoff"] = handoff_run(dry_run=args.dry_run, limit_files=args.limit_files)
            print()
        elif sid == "git":
            from studios.git.extractor import run as git_run
            print(f"=== git ===")
            dispatched["git"] = git_run(dry_run=args.dry_run, limit_files=args.limit_files)
            print()
        elif sid == "transcript":
            from studios.transcript.extractor import run as transcript_run
            print(f"=== transcript ===")
            dispatched["transcript"] = transcript_run(dry_run=args.dry_run, limit_files=args.limit_files)
            print()
        else:
            print(f"[{sid}] unknown studio")
            print()

    print("[run] summary:")
    for sid, r in dispatched.items():
        print(f"  {sid:12s}  files: {r['files_processed']} processed / {r['files_skipped']} skipped / {r['files_total']} total")
        print(f"  {sid:12s}  events: {r['events_emitted']} total")
        for kind, n in sorted(r['by_kind'].items()):
            print(f"  {sid:12s}    {kind:35s}  {n}")
        if r.get('by_marker'):
            for m, n in sorted(r['by_marker'].items()):
                print(f"  {sid:12s}    marker={m:12s}  {n}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="extractor", description="Declarum substrate extractor.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("register", help="Stage A: register 4 studios + 11 kinds in the catalog.")
    sub.add_parser("stats", help="Show extractor state DB summary.")

    runp = sub.add_parser("run", help="Run extraction (Stages B-E).")
    runp.add_argument(
        "--studio",
        choices=STUDIO_IDS,
        default=None,
        help="Restrict to a single studio. Default: all 4.",
    )
    runp.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would emit instead of writing to the substrate. SHA-skip bypassed.",
    )
    runp.add_argument(
        "--limit-files",
        type=int,
        default=None,
        help="Process at most N files per studio (safety bound for first runs).",
    )
    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    dispatch = {"register": cmd_register, "stats": cmd_stats, "run": cmd_run}
    return dispatch[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
