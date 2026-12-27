"""Command line. See README.md."""
import argparse
import sys

from . import data, report, seal
from .backtest import run
from .config import DESIGN, SEALED, Config
from .engine import decide
from .factors import score_all


def _load(until: str | None = None):
    prices, views, counts = data.load()
    if until:
        prices, views = prices[:until], views[:until]
    return prices, score_all(prices, views), counts


def _print(label: str, results: dict, cfg: Config) -> None:
    s = results["stats"]
    print(f"\n{label}  ({results['from']} to {results['to']})")
    rows = [
        ("Profit after costs", f"{s['total']:+.1%}  ({s['yearly']:+.1%} a year)"),
        ("Holding NIFTY, same average exposure", f"{results['matched_total']:+.1%}"),
        ("Holding NIFTY, fully invested", f"{results['hold']['total']:+.1%}"),
        ("Trades / win rate", f"{s['trades']} / {s['win_rate']:.0%}"),
        ("Largest drawdown", f"{s['max_drawdown']:.1%}  (limit {-cfg.max_drawdown:.0%})"),
        ("Worst trade", f"{s['worst_trade']:.1%}  (planned {-cfg.risk_per_trade:.0%})"),
        ("Months on target", f"{s['months_on_target']} of {s['months']}  (target {cfg.month_target:.0%})"),
        ("Same signals on wrong dates did as well", f"{results['luck']['beaten_by']:.0%} of the time"),
    ]
    for name, value in rows:
        print(f"  {name:<42}{value}")
    print("  Profit by year: " + "  ".join(f"{y} {v:+.1%}" for y, v in results["years"].items()))


def design(cfg: Config) -> None:
    prices, scores, counts = _load(DESIGN[1])
    print("NIFTY rows removed while cleaning (whole file):", counts)
    payload = report.build(prices, scores, cfg, sealed_too=False)
    _print("DESIGN YEARS", payload["windows"]["design"], cfg)
    print("\nReport:", report.write(payload, report.OUTPUT.with_name("design.html")))


def final(cfg: Config) -> None:
    record = seal.check()
    prices, scores, _ = _load()
    payload = report.build(prices, scores, cfg, sealed_too=True)
    versions = seal.log_opening(payload["windows"]["sealed"]["stats"]["total"])
    payload["seal"] = record | {"versions": versions}
    _print("DESIGN YEARS", payload["windows"]["design"], cfg)
    _print("SEALED YEARS", payload["windows"]["sealed"], cfg)
    print(f"\nRules sealed {record['sealed_at']}. Rule sets that have seen the sealed years: {versions}")
    print("Report:", report.write(payload))


def explain(cfg: Config, day: str) -> None:
    prices, scores, _ = _load()
    known = scores[:day]
    if known.empty:
        sys.exit(f"No data on or before {day}.")
    call = decide(known.iloc[-1].to_dict(), cfg)
    print(f"Close of {known.index[-1]:%d %b %Y}, for the next open:\n{call.reason}")
    for window in (DESIGN, SEALED):
        if window[0] <= day <= window[1]:
            journal = run(prices, scores, cfg, *window).journal[day:]
            following = journal[journal.index > known.index[-1]]
            if len(following):
                print(f"What the simulation did on {following.index[0]:%d %b %Y}: {following.did.iloc[0]}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="fivefactor", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("design", help="backtest the design years only")
    commands.add_parser("seal", help="freeze the rules")
    commands.add_parser("final", help="open the sealed years and write the full report")
    commands.add_parser("download", help="refresh the data files (this breaks the seal)")
    commands.add_parser("explain", help="why the system acted on a date").add_argument("date")
    args, cfg = parser.parse_args(), Config()
    try:
        if args.command == "design":
            design(cfg)
        elif args.command == "seal":
            print(seal.seal())
        elif args.command == "final":
            final(cfg)
        elif args.command == "download":
            data.download()
        else:
            explain(cfg, args.date)
    except seal.SealBroken as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
