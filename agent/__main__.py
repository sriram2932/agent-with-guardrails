"""Command line entry point.

Usage:
    python -m agent run "What is the total value by trade?"
    python -m agent run "calculate 120 * 185.50"
    python -m agent run "DELETE FROM boq_items"
"""

import argparse
import os
import sys

from .agent import run_question

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="agent")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="Ask the agent one question")
    run_parser.add_argument("question", help="Question to ask")
    run_parser.add_argument("--db", default=os.path.join(_REPO_ROOT, "data", "sample.db"))
    run_parser.add_argument("--docs", default=os.path.join(_REPO_ROOT, "data", "docs"))
    run_parser.add_argument("--log", default=os.path.join(_REPO_ROOT, "logs", "tool_calls.jsonl"))
    args = parser.parse_args(argv)
    if args.command == "run":
        result = run_question(
            args.question,
            db_path=args.db,
            docs_dir=args.docs,
            log_path=args.log,
        )
        print(result["answer"])
        print()
        print("Tool calls:")
        if not result["tool_calls"]:
            print("- none")
        for step in result["tool_calls"]:
            status = "allowed" if step["allowed"] else "blocked"
            print("- %s %s: %s" % (step["tool"], status, step["arguments"]))
            if step.get("reason"):
                print("  Reason: %s" % step["reason"])
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
