#maskn auf hash durchlaufen lassen
from pathlib import Path
from itertools import product
import argparse
import hashlib
import string
import openpyxl
import csv


MASKS = {
    "?l": string.ascii_lowercase,
    "?i": string.ascii_uppercase,
    "?d": string.digits,
    "?s": string.punctuation
}

MASKS["?a"] = (
    MASKS["?l"]
    + MASKS["?u"]
    + MASKS["?d"]
    + MASKS["?s"]
)

MASKS["?h"] = (
    MASKS["?d"]
    + MASKS["?l"]
)

MASKS["?H"] = (
    MASKS["?d"]
    + MASKS["?i"]
)

def hash_passwort(password, salt): #SAME AS IN THE NOTEBOOK
    text = salt + password
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def mask_split(mask):
    #SPLITS MASK IN EACH SINGLE PART
    parts = [] #list of mask-parts
    i = 0 #counter-variable

    while i < len(mask):
        if mask[i] == "?":
            placeholder = mask[i:i + 2]
            if placeholder not in MASKS:
                raise ValueError(f"Unknown Placeholder: {placeholder}")
            parts.append(MASKS[placeholder])
            i += 2
        else:
            #Symbol w/o ? is a firm symbol
            parts.append(mask[i])
            i += 1
    if not parts:
        raise ValueError("The given mask cannot be empty")
    
    return parts

def load_hashes(path):
    excel = openpyxl.load_workbook(
        path, data_only=True, read_only=True
    )
    table = excel.active

    headline = next(table.iter_rows(min_row=1, max_row=1, values_only=True))
    clm = {
        str(name).strip(): index
        for index, name in enumerate(headline)
        if name is not None
    }

    required = ["Password als Hash", "Salt"]
    for name in required:
        if name not in clm:
            excel.close()
            raise ValueError(f"Column '{name}' was not found.")

    res = [] #list of results

    for row in table.iter_rows(min_row=2, values_only=True):
        hashvalue = row[clm["Passwort als Hash"]]
        salt = row[clm["Salt"]]

        if not hashvalue:
            continue

        email = row[clm["E-Mail"]] if "E-Mail" in clm else ""

        res.append({
            "email": str(email) if email is not None else "",
            "hash": str (hashvalue).strip().lower(),
            "salt": str(salt) if salt is not None else "",
        })

    excel.close()
    return res

def search_mask(mask, entries):
    zvr = mask_split(mask)
    still_open = list(range(len(entries)))
    results = []

    num_candidates = 1
    for vr in zvr:
        num_candidates *= len(vr)

    print(f"mask: {mask}")
    print(f"Candidates: {num_candidates:,}")
    print(f"Hashes TBD: {len(entries)}")

    checked = 0

    for combination in product(*zvr):
        password = "".join(combination)
        checked += 1

        #Check unknown hashes, if known, remove from still_open
        for index in still_open[:]:
            entry = entries[index]
            calculated = hash_passwort(password, entry["salt"])

            if calculated == entry["hash"]:
                results.append({
                    "E-Mail": entry["email"],
                    "Hash": entry["hash"],
                    "Salt": entry["salt"],
                    "Password": password,
                })
                still_open.remove(index)
                print(f"[results] {entry['email']}: {password}")

        if checked % 100000 == 0:
            print(
                f"Checked: {checked:,}/{num_candidates:,} | "
                f"Still open: {len(still_open)}"
            )

        if not still_open:
            break

    return results, checked, num_candidates, len(still_open)

def save_hits(hits, path):
    if not hits:
        return

    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["E-Mail", "Hash", "Salt", "Passwort"]
        )
        writer.writeheader()
        writer.writerows(hits)


def main():
    parser = argparse.ArgumentParser(
        description="Checks the given mask for same SHA-256 hashes."
    )
    parser.add_argument(
        "--maske",                                                                              #SO AM ENDE DES BEFEHLS DIE MASKE FESTLEGEN
        required=True,
        help="F.E.: ?l?l?l?l?d?d"
    )
    parser.add_argument(
        "--excel",
        default="Passworthashes_2.xlsx",                                                        #HIER DIE ZU UNTERSUCHENDE GESALZENE DATEI
        help="Excel-File with Hashes and Salts"
    )
    parser.add_argument(
        "--ausgabe",
        default="hits.csv",                                                                  #DATEI ZUR AUSGABE IM SELBEN ORDNER
        help="Datei für gefundene Passwörter."
    )
    args = parser.parse_args()

    excel_file = Path(args.excel)

    if not excel_file.exists():
        raise FileNotFoundError(f"Excel-Datei nicht gefunden: {excel_file}")

    entries = load_hashes(excel_file)

    hits, checked, all, still_open = search_mask(
        args.mask, entries
    )

    save_hits(hits, args.output)

    print("\n--- Ergebnis ---")
    print(f"Kandidaten geprüft: {checked:,} von {all:,}")
    print(f"Gefunden: {len(hits)} von {len(entries)}")
    print(f"Nicht gefunden: {still_open}")

    if hits:
        print(f"hits gespeichert in: {args.output}")


if __name__ == "__main__":
    main()


