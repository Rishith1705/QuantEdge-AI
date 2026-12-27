"""Command line: python run.py report | lock | refresh"""
from __future__ import annotations

import argparse
import sys

from backtesting import walk_forward
from config import Settings
from data import data_loader
from data.validator import DataError
from reports.report_generator import build_report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")    # Windows terminals often default to less
    parser = argparse.ArgumentParser(description="QuantEdge AI command line")
    parser.add_argument("command", choices=["report", "lock", "refresh"],
                        help="report: run every test and write reports/. lock: freeze rules and data. "
                             "refresh: download new prices (this breaks the lock)")
    command = parser.parse_args().command
    try:
        if command == "refresh":
            data_loader.refresh()
            print("Prices updated to", data_loader.load().last_day.date())
        elif command == "lock":
            print(walk_forward.lock(Settings(), data_loader.load().prices))
        else:
            print(build_report())
    except DataError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
