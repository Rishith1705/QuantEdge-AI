"""Keep us honest: freeze the rules before the sealed years are opened.

`seal` fingerprints the rules and the data. `final` refuses to run if either
has changed since, and every opening is written to a log that ships with the code.
This proves order and consistency, not good faith: a person could still delete the log.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEAL, OPENINGS = ROOT / "sealed" / "seal.json", ROOT / "sealed" / "openings.jsonl"
RULES = ("config", "data", "factors", "engine", "risk", "backtest")
DATA = ("nifty", "vix", "usdinr", "wiki_views")


class SealBroken(Exception):
    pass


def fingerprint() -> str:
    files = [ROOT / "fivefactor" / f"{n}.py" for n in RULES] + [ROOT / "data" / f"{n}.csv" for n in DATA]
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.name.encode() + path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seal() -> dict:
    SEAL.parent.mkdir(exist_ok=True)
    record = {"sealed_at": _now(), "fingerprint": fingerprint()}
    SEAL.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return record


def openings() -> list[dict]:
    if not OPENINGS.exists():
        return []
    return [json.loads(line) for line in OPENINGS.read_text(encoding="utf-8").splitlines()]


def check() -> dict:
    if not SEAL.exists():
        raise SealBroken("No seal yet. Run `python -m fivefactor seal` first.")
    record = json.loads(SEAL.read_text(encoding="utf-8"))
    if record["fingerprint"] != fingerprint():
        raise SealBroken("The rules or data changed after sealing. Run `seal` again; "
                         "the report will then say the sealed years were opened more than once.")
    return record


def log_opening(total: float) -> int:
    """Record this opening. Returns how many different rule sets have seen the sealed years."""
    with OPENINGS.open("a", encoding="utf-8") as log:
        log.write(json.dumps({"opened_at": _now(), "fingerprint": fingerprint(),
                              "total": round(total, 6)}) + "\n")
    return len({entry["fingerprint"] for entry in openings()})
