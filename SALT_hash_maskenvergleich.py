from pathlib import Path
from itertools import product
import argparse
import hashlib
import string
import openpyxl
import csv


# Zeichenklassen der Maske
ZEICHENKLASSEN = {
    "?l": string.ascii_lowercase,
    "?u": string.ascii_uppercase,
    "?d": string.digits,
    "?s": string.punctuation,
}
ZEICHENKLASSEN["?a"] = (
    ZEICHENKLASSEN["?l"]
    + ZEICHENKLASSEN["?u"]
    + ZEICHENKLASSEN["?d"]
    + ZEICHENKLASSEN["?s"]
)


def maske_zerlegen(maske):
    """Wandelt z. B. '?l?l?d' in einzelne Zeichenvorräte um."""
    teile = []
    i = 0

    while i < len(maske):
        if maske[i] == "?":
            platzhalter = maske[i:i + 2]

            if platzhalter not in ZEICHENKLASSEN:
                raise ValueError(f"Unbekannter Masken-Platzhalter: {platzhalter}")

            teile.append(ZEICHENKLASSEN[platzhalter])
            i += 2
        else:
            # Ein Zeichen ohne ? ist ein festes Zeichen.
            teile.append(maske[i])
            i += 1

    if not teile:
        raise ValueError("Die Maske darf nicht leer sein.")

    return teile


def hash_passwort(passwort, salt):
    # Entspricht der Hashfunktion aus hash_vergleich.py
    text = salt + passwort
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hashwerte_aus_excel_laden(dateipfad):
    arbeitsmappe = openpyxl.load_workbook(
        dateipfad, data_only=True, read_only=True
    )
    tabelle = arbeitsmappe.active

    kopfzeile = next(tabelle.iter_rows(min_row=1, max_row=1, values_only=True))
    spalten = {
        str(name).strip(): index
        for index, name in enumerate(kopfzeile)
        if name is not None
    }

    benoetigt = ["Passwort als Hash", "Salt"]
    for name in benoetigt:
        if name not in spalten:
            arbeitsmappe.close()
            raise ValueError(f"Die Spalte '{name}' wurde nicht gefunden.")

    ergebnisse = []

    for zeile in tabelle.iter_rows(min_row=2, values_only=True):
        hashwert = zeile[spalten["Passwort als Hash"]]
        salt = zeile[spalten["Salt"]]

        if not hashwert:
            continue

        email = zeile[spalten["E-Mail"]] if "E-Mail" in spalten else ""

        ergebnisse.append({
            "email": str(email) if email is not None else "",
            "hash": str(hashwert).strip().lower(),
            "salt": str(salt) if salt is not None else "",
        })

    arbeitsmappe.close()
    return ergebnisse


def maske_durchsuchen(maske, eintraege):
    zeichenvorraete = maske_zerlegen(maske)
    noch_offen = list(range(len(eintraege)))
    treffer = []

    anzahl_kandidaten = 1
    for vorrat in zeichenvorraete:
        anzahl_kandidaten *= len(vorrat)

    print(f"Maske: {maske}")
    print(f"Kandidaten insgesamt: {anzahl_kandidaten:,}")
    print(f"Zu prüfende Hashes: {len(eintraege)}")
    print("Suche gestartet ...")

    geprueft = 0

    for kombination in product(*zeichenvorraete):
        passwort = "".join(kombination)
        geprueft += 1

        # Nur noch nicht geknackte Hashes prüfen.
        for index in noch_offen[:]:
            eintrag = eintraege[index]
            berechnet = hash_passwort(passwort, eintrag["salt"])

            if berechnet == eintrag["hash"]:
                treffer.append({
                    "E-Mail": eintrag["email"],
                    "Hash": eintrag["hash"],
                    "Salt": eintrag["salt"],
                    "Passwort": passwort,
                })
                noch_offen.remove(index)
                print(f"[TREFFER] {eintrag['email']}: {passwort}")

        if geprueft % 100000 == 0:
            print(
                f"Geprüft: {geprueft:,}/{anzahl_kandidaten:,} | "
                f"Noch offen: {len(noch_offen)}"
            )

        if not noch_offen:
            break

    return treffer, geprueft, anzahl_kandidaten, len(noch_offen)


def treffer_speichern(treffer, dateipfad):
    if not treffer:
        return

    with open(dateipfad, "w", newline="", encoding="utf-8-sig") as datei:
        writer = csv.DictWriter(
            datei,
            fieldnames=["E-Mail", "Hash", "Salt", "Passwort"]
        )
        writer.writeheader()
        writer.writerows(treffer)


def main():
    parser = argparse.ArgumentParser(
        description="Prüft eine Maske gegen gesalzene SHA-256-Hashes."
    )
    parser.add_argument(
        "--maske",                                                                              #SO AM ENDE DES BEFEHLS DIE MASKE FESTLEGEN
        required=True,
        help="Beispiel: ?l?l?l?l?d?d"
    )
    parser.add_argument(
        "--excel",
        default="Passworthashes_2.xlsx",                                                        #HIER DIE ZU UNTERSUCHENDE GESALZENE DATEI
        help="Excel-Datei mit Hashes und Salts."
    )
    parser.add_argument(
        "--ausgabe",
        default="treffer.csv",                                                                  #DATEI ZUR AUSGABE IM SELBEN ORDNER
        help="Datei für gefundene Passwörter."
    )
    args = parser.parse_args()

    excel_datei = Path(args.excel)

    if not excel_datei.exists():
        raise FileNotFoundError(f"Excel-Datei nicht gefunden: {excel_datei}")

    eintraege = hashwerte_aus_excel_laden(excel_datei)

    treffer, geprueft, gesamt, offen = maske_durchsuchen(
        args.maske, eintraege
    )

    treffer_speichern(treffer, args.ausgabe)

    print("\n--- Ergebnis ---")
    print(f"Kandidaten geprüft: {geprueft:,} von {gesamt:,}")
    print(f"Gefunden: {len(treffer)} von {len(eintraege)}")
    print(f"Nicht gefunden: {offen}")

    if treffer:
        print(f"Treffer gespeichert in: {args.ausgabe}")


if __name__ == "__main__":
    main()
