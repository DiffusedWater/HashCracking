# Run masks against salted SHA-256 hashes.
from pathlib import Path
from itertools import product
import argparse
import hashlib
import string
import openpyxl
import csv


# Character classes used in a mask.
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
    # Must stay identical to the hash function in the notebook.
    text = salt + password
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mask_split(mask):
    # Splits a mask such as "?l?l?d" into its per-position character pools.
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


def search_mask(mask, entries):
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

    salt_items = []
    for salt, open_hashes in by_salt.items():
        base = hashlib.sha256(salt.encode("utf-8"))
        salt_items.append([base, open_hashes])

    open_count = len(entries)
    results = []

    print(f"mask: {mask}")
    print(f"Candidates: {num_candidates:,}")
    print(f"Distinct salts: {len(by_salt)}")
    print(f"Hashes TBD: {open_count}")

    checked = 0
    for combination in product(*pools):
        password_bytes = "".join(combination).encode("utf-8")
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
                    print(f"[hit] {entry['email']}: {password}")
                del open_hashes[h.digest()]
                open_count -= len(hit)

        if checked % 200000 == 0:
            print(f"Checked: {checked:,}/{num_candidates:,} | open: {open_count}")

        if open_count == 0:
            break

    return results, checked, num_candidates, open_count


def save_hits(hits, path):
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
        "--ausgabe", default="hits.csv", help="Output file for found passwords."
    )
    args = parser.parse_args()

    excel_file = Path(args.excel)
    if not excel_file.exists():
        raise FileNotFoundError(f"Excel file not found: {excel_file}")

    entries = load_hashes(excel_file)
    hits, checked, total, still_open = search_mask(args.maske, entries)
    save_hits(hits, args.ausgabe)

    print("\n--- Result ---")
    print(f"Candidates checked: {checked:,} of {total:,}")
    print(f"Found: {len(hits)} of {len(entries)}")
    print(f"Not found: {still_open}")
    if hits:
        print(f"Hits saved to: {args.ausgabe}")


if __name__ == "__main__":
    main()
