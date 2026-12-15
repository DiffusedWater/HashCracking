# Unattended runner: brute-forces the salted hashes with a 6-character and then
# a 7-character all-lowercase mask, writing a timestamped log and a hits file.
#
# Start it once and read overnight_run_<timestamp>.log in the morning.
# Rough runtime on a ~2.6 M hashes/s machine: about 45 min for the 6-char mask
# and about 21 hours for the 7-char mask. A faster or slower CPU scales it.
from pathlib import Path
from datetime import datetime
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import SALT_masken_gesalzen as engine

EXCEL = HERE / "Passworthashes_2.xlsx"
HITS = HERE / "overnight_hits.csv"
LOG = HERE / ("overnight_run_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")

# Cheapest first; a solved hash is dropped before the next mask runs.
MASKS = ["?l?l?l?l?l?l", "?l?l?l?l?l?l?l"]

_logfile = LOG.open("w", encoding="utf-8")


def log(message):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    _logfile.write(line + "\n")
    _logfile.flush()


def main():
    if not EXCEL.exists():
        log(f"ERROR: {EXCEL.name} not found next to this script. Stopping.")
        return

    entries = engine.load_hashes(EXCEL)
    log(f"Loaded {len(entries)} hashes from {EXCEL.name}.")
    log(f"Masks to run: {MASKS}")

    open_entries = list(entries)
    all_hits = []

    for mask in MASKS:
        if not open_entries:
            log("All hashes cracked, skipping the rest.")
            break

        log(f"START mask {mask}  (still open: {len(open_entries)})")
        t0 = time.time()
        hits, checked, total, still_open = engine.search_mask(mask, open_entries)
        dt = time.time() - t0

        for h in hits:
            log(f"  HIT  {h['E-Mail']} -> {h['Passwort']}")
        log(f"DONE mask {mask}: checked {checked:,} of {total:,} in {dt/60:.1f} min, "
            f"found {len(hits)}")

        found = {h["Hash"] for h in hits}
        all_hits.extend(hits)
        open_entries = [e for e in open_entries if e["hash"] not in found]

    engine.save_hits(all_hits, HITS)

    log("")
    log(f"FINISHED. Cracked {len(all_hits)} of {len(entries)} hashes.")
    for h in all_hits:
        log(f"  {h['E-Mail']} -> {h['Passwort']}")
    if all_hits:
        log(f"Hits written to {HITS.name}")
    else:
        log("No hits, so no hits file was written.")
    _logfile.close()


if __name__ == "__main__":
    main()
