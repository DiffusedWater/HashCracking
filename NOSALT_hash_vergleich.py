# Run wordlists against (un)salted SHA-256 hashes.
from pathlib import Path
import hashlib
import openpyxl


ORDNER = Path(__file__).resolve().parent
EXCELDATEI = ORDNER / "Passworthashes_1.xlsx"

# All wordlists in the script folder are tried, cheapest (smallest) first.
WORTLISTEN = sorted(ORDNER.glob("*.txt"), key=lambda p: p.stat().st_size)

HASH_SPALTE = "Passwort als Hash"
SALT_SPALTE = "Salt"
EMAIL_SPALTE = "E-Mail"


def hash_passwort(passwort: str, salt: str = "") -> str:
    # Must stay identical to the hash function in the notebook.
    text = salt + passwort
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def passwoerter_laden(dateipfad: Path) -> list[str]:
    with dateipfad.open("r", encoding="utf-8-sig", errors="replace") as datei:
        return [zeile.strip() for zeile in datei if zeile.strip()]


def hashwerte_aus_excel_laden(dateipfad: Path) -> list[dict]:
    arbeitsmappe = openpyxl.load_workbook(dateipfad, data_only=True, read_only=True)
    tabelle = arbeitsmappe.active

    kopfzeile = next(tabelle.iter_rows(min_row=1, max_row=1, values_only=True))
    spalten = {str(name).strip(): index for index, name in enumerate(kopfzeile)
               if name is not None}

    if HASH_SPALTE not in spalten:
        arbeitsmappe.close()
        raise ValueError(f"Die Spalte '{HASH_SPALTE}' wurde nicht gefunden.")

    ergebnisse = []
    for zeile in tabelle.iter_rows(min_row=2, values_only=True):
        hashwert = zeile[spalten[HASH_SPALTE]]
        if not hashwert:
            continue
        email = zeile[spalten[EMAIL_SPALTE]] if EMAIL_SPALTE in spalten else ""
        salt = zeile[spalten[SALT_SPALTE]] if SALT_SPALTE in spalten else ""
        ergebnisse.append({
            "email": str(email) if email is not None else "",
            "hash": str(hashwert).strip().lower(),
            "salt": str(salt) if salt is not None else "",
        })

    arbeitsmappe.close()
    return ergebnisse


def knacken(eintraege: list[dict], wortlisten: list[Path]) -> list[dict]:
    # Group open targets by salt: a candidate is hashed once per distinct salt
    # (one SHA-256 total when the hashes are unsalted) and found via an O(1)
    # dict lookup on the raw digest bytes instead of a scan over every row.
    nach_salt = {}
    for eintrag in eintraege:
        key = bytes.fromhex(eintrag["hash"])
        nach_salt.setdefault(eintrag["salt"], {}).setdefault(key, []).append(eintrag)

    salt_bases = []
    for salt, offen in nach_salt.items():
        salt_bases.append([hashlib.sha256(salt.encode("utf-8")), offen])

    offen_gesamt = len(eintraege)
    treffer = []

    for liste in wortlisten:
        if offen_gesamt == 0:
            break
        passwoerter = passwoerter_laden(liste)
        print(f"Wortliste {liste.name}: {len(passwoerter):,} Eintraege, "
              f"noch offen {offen_gesamt}")

        for passwort in passwoerter:
            pw_bytes = passwort.encode("utf-8")
            for paar in salt_bases:
                base, offen = paar
                if not offen:
                    continue
                h = base.copy()
                h.update(pw_bytes)
                fund = offen.get(h.digest())
                if fund is not None:
                    for eintrag in fund:
                        treffer.append({
                            "E-Mail": eintrag["email"],
                            "Hash": eintrag["hash"],
                            "Passwort": passwort,
                            "Wortliste": liste.name,
                        })
                        print(f"[Treffer] {eintrag['email']}: {passwort} "
                              f"({liste.name})")
                    del offen[h.digest()]
                    offen_gesamt -= len(fund)
            if offen_gesamt == 0:
                break

    return treffer


def main():
    eintraege = hashwerte_aus_excel_laden(EXCELDATEI)
    if not WORTLISTEN:
        raise FileNotFoundError("Keine .txt-Wortliste im Ordner gefunden.")

    print(f"Geladene Hashes: {len(eintraege)}")
    print(f"Wortlisten: {[p.name for p in WORTLISTEN]}")

    treffer = knacken(eintraege, WORTLISTEN)

    print("\nGefundene Hash-Passwort-Paare:")
    for t in treffer:
        print(f"  {t['E-Mail']} -> {t['Passwort']}  [{t['Wortliste']}]")
    print(f"\nTreffer: {len(treffer)} von {len(eintraege)} Hashes")


if __name__ == "__main__":
    main()
