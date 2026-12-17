# Run masks against salted SHA-256 hashes.
#
# Optimizations added in this version (see notes at each spot below):
#   1. Resume across runs: hashes already cracked by a *previous* mask are
#      loaded from the output file and skipped, so you never re-hash them.
#   2. Dead salts are pruned out of the working list as they get solved,
#      instead of being checked (and skipped) on every single candidate.
#   3. Optional multiprocessing: the search splits on the mask's first
#      character class and runs the branches in parallel worker processes,
#      which is the single biggest speed lever available in pure Python
#      (hashlib's C implementation means you're CPU-bound on the Python
#      loop/dispatch overhead, not on the hashing itself, so more cores
#      almost linearly multiply throughput).
from pathlib import Path
from itertools import product, islice
from concurrent.futures import ProcessPoolExecutor
import argparse
import hashlib
import string
import openpyxl
import csv
import os


# Character classes usable inside a mask. Any "?x" token not in this dict
# raises an error in mask_split(); any character WITHOUT a leading "?" is
# treated as a literal (fixed) character at that position -- e.g. the mask
# "19?d?d" means the literal text "19" followed by two arbitrary digits.
# This literal-character feature already exists below (mask_split) and is
# how you get cheap, high-value masks like word-plus-"!" or year prefixes
# without changing any code -- see the mask table in the write-up.
MASKS = {
    "?l": string.ascii_lowercase,
    "?u": string.ascii_uppercase,
    "?d": string.digits,
    "?s": string.punctuation,
}
MASKS["?a"] = MASKS["?l"] + MASKS["?u"] + MASKS["?d"] + MASKS["?s"]
MASKS["?h"] = MASKS["?d"] + MASKS["?l"]          # digits + lowercase
MASKS["?H"] = MASKS["?d"] + MASKS["?u"]          # digits + uppercase


def hash_passwort(password, salt):
    """Hash one (salt, password) pair exactly as the reference notebook does.
    Kept as a single-purpose helper so there's one place that defines
    "what a correct hash looks like" -- the optimized search path below
    does NOT call this function (it inlines the same logic for speed,
    see search_mask()), so if the hash scheme ever changes, update both.
    """
    text = salt + password
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mask_split(mask):
    """Turn a mask string like "?l?l?d" into a list of per-position
    candidate pools, e.g. [ascii_lowercase, ascii_lowercase, digits].
    A token starting with "?" must be a known class from MASKS; any other
    single character is passed through as a one-character pool, i.e. a
    fixed/literal character at that position (this is what makes masks
    like "19?d?d" or "?l?l?l?l!" work without any extra code).
    """
    parts = []
    i = 0
    while i < len(mask):
        if mask[i] == "?":
            placeholder = mask[i:i + 2]
            if placeholder not in MASKS:
                raise ValueError(f"Unknown placeholder: {placeholder}")
            parts.append(MASKS[placeholder])
            i += 2
        else:
            # A character without a leading ? is a fixed character.
            parts.append(mask[i])
            i += 1
    if not parts:
        raise ValueError("The mask must not be empty.")
    return parts


def load_hashes(path):
    """Read the Excel file and return one dict per row with the fields we
    need (email, hash as lowercase hex string, salt). Uses read_only mode
    so openpyxl streams rows instead of loading the whole sheet into
    memory -- irrelevant at 25 rows, but costs nothing and is the right
    habit for bigger files.
    """
    excel = openpyxl.load_workbook(path, data_only=True, read_only=True)
    table = excel.active

    headline = next(table.iter_rows(min_row=1, max_row=1, values_only=True))
    clm = {
        str(name).strip(): index
        for index, name in enumerate(headline)
        if name is not None
    }

    for name in ("Passwort als Hash", "Salt"):
        if name not in clm:
            excel.close()
            raise ValueError(f"Column '{name}' was not found.")

    res = []
    for row in table.iter_rows(min_row=2, values_only=True):
        hashvalue = row[clm["Passwort als Hash"]]
        salt = row[clm["Salt"]]
        if not hashvalue:
            continue
        email = row[clm["E-Mail"]] if "E-Mail" in clm else ""
        res.append({
            "email": str(email) if email is not None else "",
            "hash": str(hashvalue).strip().lower(),
            "salt": str(salt) if salt is not None else "",
        })

    excel.close()
    return res


def load_already_found(path):
    """OPTIMIZATION 1 (resume across runs): if an output file from a
    previous mask run already exists, read the hashes it solved so the
    current run can exclude them from `entries` before searching. Without
    this, every separate `--maske ...` invocation re-hashes all 25 rows
    even for passwords you already cracked five masks ago -- wasted work
    that scales with however many masks you end up trying.
    Returns a dict of existing hit rows keyed by hash, plus the raw list
    (so we can re-save everything merged together, see save_hits()).
    """
    if not path.exists():
        return {}, []
    found = {}
    rows = []
    with open(path, "r", newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            rows.append(row)
            found[row["Hash"].strip().lower()] = row
    return found, rows


def search_mask(mask, entries, workers=1, chunk_report=200_000):
    """Try every candidate from `mask` against the still-open hashes in
    `entries`. Candidates are grouped by salt (see below) and, if
    `workers` > 1, the outermost mask position is partitioned across
    worker processes (OPTIMIZATION 3).
    """
    pools = mask_split(mask)

    num_candidates = 1
    for pool in pools:
        num_candidates *= len(pool)

    # Group the still-open hashes by salt. Each candidate then needs only
    # one SHA-256 per distinct salt, found by an O(1) dict lookup instead of
    # a scan over every open entry. For each salt the salt bytes are absorbed
    # into a SHA-256 object once; per candidate that object is copied and only
    # the password is appended, so the salt is not re-hashed every time. This
    # computes exactly sha256(salt + password), unchanged from hash_passwort().
    by_salt = {}
    for entry in entries:
        key = bytes.fromhex(entry["hash"])
        by_salt.setdefault(entry["salt"], {}).setdefault(key, []).append(entry)

    open_count = len(entries)

    print(f"mask: {mask}")
    print(f"Candidates: {num_candidates:,}")
    print(f"Distinct salts: {len(by_salt)}")
    print(f"Hashes TBD: {open_count}")

    # Decide sequential vs. parallel. Spawning processes has fixed overhead
    # (pickling + process start), so for tiny masks it's not worth it; only
    # split work when there's enough of it AND the first mask position has
    # more than one possible value to split across.
    usable_workers = max(1, min(workers, os.cpu_count() or 1, len(pools[0])))
    if usable_workers <= 1 or num_candidates < 2_000_000:
        return _search_sequential(pools, by_salt, open_count, chunk_report)
    return _search_parallel(pools, by_salt, usable_workers)


def _search_sequential(pools, by_salt, open_count, chunk_report):
    """The original single-process search loop, with one added tweak
    (OPTIMIZATION 2): once a salt's hash dict is emptied (all its target
    hashes found), it is dropped from `salt_items` instead of being kept
    around and skipped on every remaining candidate. With few salts (25)
    this barely matters, but it's free and scales correctly if the file
    ever has many more rows.
    """
    salt_items = [[hashlib.sha256(salt.encode("utf-8")), open_hashes]
                  for salt, open_hashes in by_salt.items()]

    results = []
    checked = 0
    num_candidates = 1
    for pool in pools:
        num_candidates *= len(pool)

    for combination in product(*pools):
        password_bytes = "".join(combination).encode("utf-8")
        checked += 1

        for pair in salt_items:
            base, open_hashes = pair
            h = base.copy()
            h.update(password_bytes)
            hit = open_hashes.get(h.digest())
            if hit is not None:
                password = password_bytes.decode("utf-8")
                for entry in hit:
                    results.append({
                        "E-Mail": entry["email"],
                        "Hash": entry["hash"],
                        "Salt": entry["salt"],
                        "Passwort": password,
                    })
                    print(f"[hit] {entry['email']}: {password}")
                del open_hashes[h.digest()]
                open_count -= len(hit)

        # OPTIMIZATION 2: drop emptied salts so future candidates don't
        # even look at them. Done periodically (not every candidate) to
        # keep the filtering overhead itself negligible.
        if checked % chunk_report == 0:
            salt_items = [pair for pair in salt_items if pair[1]]
            print(f"Checked: {checked:,}/{num_candidates:,} | open: {open_count}")

        if open_count == 0:
            break

    return results, checked, num_candidates, open_count


def _first_pool_worker(args):
    """Worker entry point for the parallel path. Runs in a separate
    process, so it must rebuild its own SHA-256 base objects from the
    (picklable) salt strings -- hashlib objects themselves are not
    reliably picklable, plain strings and bytes are.
    `fixed_char` is this worker's assigned value for the mask's first
    position; it then enumerates every combination of the remaining
    positions, which is exactly 1/len(pools[0]) of the total work.
    """
    fixed_char, remaining_pools, salt_hash_pairs = args
    salt_items = [[hashlib.sha256(salt.encode("utf-8")), dict(open_hashes)]
                  for salt, open_hashes in salt_hash_pairs]

    results = []
    checked = 0
    for combination in product(*remaining_pools):
        password_bytes = (fixed_char + "".join(combination)).encode("utf-8")
        checked += 1
        for pair in salt_items:
            base, open_hashes = pair
            if not open_hashes:
                continue
            h = base.copy()
            h.update(password_bytes)
            hit = open_hashes.get(h.digest())
            if hit is not None:
                password = password_bytes.decode("utf-8")
                for entry in hit:
                    results.append({
                        "E-Mail": entry["email"],
                        "Hash": entry["hash"],
                        "Salt": entry["salt"],
                        "Passwort": password,
                    })
                del open_hashes[h.digest()]
    return results, checked


def _search_parallel(pools, by_salt, workers):
    """OPTIMIZATION 3: split the search across `workers` processes, one
    per value of the mask's first character class (e.g. for "?l?l?l?l"
    that's 26 branches, 'a' through 'z'). Each worker searches its whole
    branch independently and returns any hits it found; results are
    merged at the end. This does not change WHICH candidates get tried,
    only how the work is divided, so results are identical to the
    sequential path -- just produced faster on a multi-core machine.
    """
    salt_hash_pairs = list(by_salt.items())
    remaining_pools = pools[1:]
    first_pool = pools[0]

    num_candidates = 1
    for pool in pools:
        num_candidates *= len(pool)

    print(f"Running in parallel across {workers} worker processes "
          f"(splitting on {len(first_pool)} first-character branches).")

    results = []
    checked = 0
    with ProcessPoolExecutor(max_workers=workers) as pool_exec:
        jobs = [
            (fixed_char, remaining_pools, salt_hash_pairs)
            for fixed_char in first_pool
        ]
        for branch_results, branch_checked in pool_exec.map(_first_pool_worker, jobs):
            results.extend(branch_results)
            checked += branch_checked
            for row in branch_results:
                print(f"[hit] {row['E-Mail']}: {row['Passwort']}")

    total_targets = sum(len(h) for h in by_salt.values())
    open_count = total_targets - len(results)

    return results, checked, num_candidates, open_count


def save_hits(hits, path):
    """Write ALL known hits (old + new, see main()) to `path`. Always
    writing the full merged set -- rather than appending -- keeps the
    output file simple to reload on the next run (load_already_found)
    and avoids ever duplicating a row.
    """
    if not hits:
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file, fieldnames=["E-Mail", "Hash", "Salt", "Passwort"]
        )
        writer.writeheader()
        writer.writerows(hits)


def main():
    parser = argparse.ArgumentParser(
        description="Checks a mask against salted SHA-256 hashes."
    )
    parser.add_argument("--maske", required=True, help="e.g. ?l?l?l?l?d?d")
    parser.add_argument(
        "--excel", default="Passworthashes_2.xlsx",
        help="Excel file with hashes and salts."
    )
    parser.add_argument(
        "--ausgabe", default="hits.csv",
        help="Output file for found passwords. Also read on startup so "
             "passwords found by earlier mask runs are skipped this time."
    )
    parser.add_argument(
        "--workers", type=int, default=1,
        help="Number of parallel worker processes (try os.cpu_count())."
    )
    args = parser.parse_args()

    excel_file = Path(args.excel)
    if not excel_file.exists():
        raise FileNotFoundError(f"Excel file not found: {excel_file}")

    entries = load_hashes(excel_file)

    # OPTIMIZATION 1: drop anything a previous mask run already solved.
    output_path = Path(args.ausgabe)
    already_found, already_rows = load_already_found(output_path)
    if already_found:
        before = len(entries)
        entries = [e for e in entries if e["hash"] not in already_found]
        print(f"Resuming: skipping {before - len(entries)} hash(es) "
              f"already solved in {output_path}.")

    hits, checked, total, still_open = search_mask(
        args.maske, entries, workers=args.workers
    )

    # Merge newly found hits with previously found ones before saving, so
    # the output file is always the complete, de-duplicated result set.
    all_hits = already_rows + hits
    save_hits(all_hits, args.ausgabe)

    print("\n--- Result ---")
    print(f"Candidates checked: {checked:,} of {total:,}")
    print(f"Found this run: {len(hits)} (total solved so far: {len(all_hits)})")
    print(f"Not found: {still_open}")
    if all_hits:
        print(f"Hits saved to: {args.ausgabe}")


if __name__ == "__main__":
    main()
