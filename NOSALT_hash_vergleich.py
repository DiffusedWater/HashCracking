from pathlib import Path
import hashlib
import openpyxl


# Beide Dateien liegen im selben Ordner wie dieses Python-Skript.
ORDNER = Path(__file__).resolve().parent
PASSWORTDATEI = ORDNER / "word-list-7-letters.txt" #"10k-most-common.txt" #"German_common-password-list-top-100000.txt"
EXCELDATEI = ORDNER / "Passworthashes_1.xlsx"

# Namen der Spalten in der Excel-Tabelle
HASH_SPALTE = "Passwort als Hash"
SALT_SPALTE = "Salt"
EMAIL_SPALTE = "E-Mail"


def hash_passwort(passwort: str, salt: str = "") -> str:
    text = salt + passwort
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def passwoerter_laden(dateipfad: Path) -> list[str]:
    with dateipfad.open("r", encoding="utf-8-sig") as datei:
        return [zeile.strip() for zeile in datei if zeile.strip()]


def hashwerte_aus_excel_laden(dateipfad: Path) -> list[dict]:
    arbeitsmappe = openpyxl.load_workbook(dateipfad, data_only=True, read_only=True)
    tabelle = arbeitsmappe.active

    kopfzeile = next(tabelle.iter_rows(min_row=1, max_row=1, values_only=True))
    spalten = {str(name).strip(): index for index, name in enumerate(kopfzeile)
               if name is not None}

    if HASH_SPALTE not in spalten:
        raise ValueError(f"Die Spalte '{HASH_SPALTE}' wurde nicht gefunden.")

    ergebnisse = []
    for zeile in tabelle.iter_rows(min_row=2, values_only=True):
        hashwert = zeile[spalten[HASH_SPALTE]]
        if not hashwert:
            continue

        email = zeile[spalten[EMAIL_SPALTE]] if EMAIL_SPALTE in spalten else None
        salt = zeile[spalten[SALT_SPALTE]] if SALT_SPALTE in spalten else ""

        ergebnisse.append({
            "email": str(email) if email is not None else "",
            "hash": str(hashwert).strip().lower(),
            "salt": str(salt) if salt is not None else "",
        })

    arbeitsmappe.close()
    return ergebnisse


def main():
    passwoerter = passwoerter_laden(PASSWORTDATEI)
    hash_eintraege = hashwerte_aus_excel_laden(EXCELDATEI)

    trefferliste = []

    # Für jeden Hash werden alle Passwörter aus der Liste ausprobiert.
    for eintrag in hash_eintraege:
        for passwort in passwoerter:
            berechneter_hash = hash_passwort(passwort, eintrag["salt"])

            if berechneter_hash == eintrag["hash"]:
                trefferliste.append({
                    "E-Mail": eintrag["email"],
                    "Hash": eintrag["hash"],
                    "Passwort": passwort,
                })
                break  # Für diesen Hash wurde ein Passwort gefunden.

    print("Gefundene Hash-Passwort-Paare:")
    print(trefferliste)
    print(f"\nTreffer: {len(trefferliste)} von {len(hash_eintraege)} Hashes")


if __name__ == "__main__":
    main()
