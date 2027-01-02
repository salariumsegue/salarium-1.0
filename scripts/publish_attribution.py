"""Validate a single flat audit download before staging anything on main."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from phase3 import track
from phase3.track import check
from scripts.check_forward_record import check as reconcile


def build():
    # Reuse the independent audit without touching the published copy.
    dest = track.DEST
    with TemporaryDirectory() as folder:
        try:
            track.DEST = Path(folder) / "attribution.json"
            track.DEST.write_bytes(dest.read_bytes())
            track.main()
            report = json.loads(track.DEST.read_text())
        finally:
            track.DEST = dest
    reconcile(Path("."), report["through"])
    return report


def publish(folder, verified, dest):
    """Accept the exact rebuilt report or supersede an older verified prefix."""
    candidate = folder / "attribution.json"
    if candidate.is_symlink() or not candidate.is_file():
        raise ValueError("Missing attribution artifact")
    incoming = json.loads(candidate.read_text())
    if incoming != verified:
        if incoming["through"] >= verified["through"]:
            raise ValueError("Artifact differs from the verified study")
        # Main advanced between computation and publication. Only accept a
        # prior prefix and use the independent rebuild from this checkout.
        prior = incoming["chain"]
        if not prior or sorted(prior) != sorted(verified["chain"])[:len(prior)] or max(prior) != incoming["through"]:
            raise ValueError("Stale artifact is not a prefix")
        check(prior, verified["chain"])
        print("Study advanced. Using the newly verified checkout.")
    check(json.loads(dest.read_text())["chain"], verified["chain"])
    payload = json.dumps(verified, sort_keys=True, allow_nan=False, indent=2) + "\n"
    if dest.read_text() != payload:
        temp = dest.with_suffix(".tmp")
        temp.write_text(payload)
        temp.replace(dest)


if __name__ == "__main__":
    from sys import argv

    publish(Path(argv[1]), build(), track.DEST)
