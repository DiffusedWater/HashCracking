from pathlib import Path
import hashlib
import openpyxl


ORDNER = Path(__file__).resolve().parent
EXCELDATEI = ORDNER / "Passworthashes_1.xlsx"
WORTLISTE = ORDNER / "wordlist.txt"  # Name der Wortliste hier eintragen
ERGEBNISDATEI = ORDNER / "Ergebnisse.txt"

HASH_SPALTE = "Passwort als Hash"
EMAIL_SPALTE = "E-Mail"


def hash_passwort(passwort: str) -> str:
    return hashlib.sha256(passwort.encode("utf-8")).hexdigest()  # berechnet SHA-256 aus Passwort


def passwoerter_laden(dateipfad: Path) -> list[str]:
    with dateipfad.open("r", encoding="utf-8-sig", errors="replace") as datei:
        return [zeile.strip() for zeile in datei if zeile.strip()]  # entfernt leere Zeilen


def hashwerte_aus_excel_laden(dateipfad: Path) -> list[dict]:
    arbeitsmappe = openpyxl.load_workbook(dateipfad, data_only=True, read_only=True)
    tabelle = arbeitsmappe.active

    kopfzeile = next(tabelle.iter_rows(min_row=1, max_row=1, values_only=True))
    spalten = {str(name).strip(): index for index, name in enumerate(kopfzeile)
               if name is not None}  # ordnet Spaltennamen ihrem Index zu

    if HASH_SPALTE not in spalten:
        arbeitsmappe.close()
        raise ValueError(f"Die Spalte '{HASH_SPALTE}' wurde nicht gefunden.")

    ergebnisse = []
    for zeile in tabelle.iter_rows(min_row=2, values_only=True):
        hashwert = zeile[spalten[HASH_SPALTE]]
        if not hashwert:
            continue
        email = zeile[spalten[EMAIL_SPALTE]] if EMAIL_SPALTE in spalten else ""
        ergebnisse.append({
            "email": str(email) if email is not None else "",
            "hash": str(hashwert).strip().lower(),
        })

    arbeitsmappe.close()
    return ergebnisse


def knacken(eintraege: list[dict], wortliste: Path) -> list[dict]:
    offen = {}
    for eintrag in eintraege:
        key = bytes.fromhex(eintrag["hash"])
        offen.setdefault(key, []).append(eintrag)  # gruppiert Einträge nach Hash

    offen_gesamt = len(eintraege)
    treffer = []

    passwoerter = passwoerter_laden(wortliste)
    print(f"Wortliste {wortliste.name}: {len(passwoerter):,} Eintraege, "
          f"noch offen {offen_gesamt}")

    for passwort in passwoerter:
        if not offen:
            break

        h = hashlib.sha256(passwort.encode("utf-8")).digest()  # hasht aktuelles Passwort
        fund = offen.get(h)
        if fund is not None:
            for eintrag in fund:
                treffer.append({
                    "E-Mail": eintrag["email"],
                    "Hash": eintrag["hash"],
                    "Passwort": passwort,
                    "Wortliste": wortliste.name,
                })
                print(f"[Treffer] {eintrag['email']}: {passwort} "
                      f"({wortliste.name})")

            del offen[h]  # entfernt gefundenen Hash aus offenen Treffern
            offen_gesamt -= len(fund)

    return treffer


def ergebnisse_schreiben(treffer: list[dict], dateipfad: Path) -> None:
    with dateipfad.open("w", encoding="utf-8") as datei:
        if not treffer:
            datei.write("Keine Treffer gefunden.\n")
            return

        for t in treffer:
            datei.write(f"{t['E-Mail']}-{t['Hash']}-{t['Passwort']}\n")  # schreibt eine Zeile pro Treffer


def main():
    eintraege = hashwerte_aus_excel_laden(EXCELDATEI)

    if not WORTLISTE.exists():
        raise FileNotFoundError(
            f"Wortlisten-Datei nicht gefunden: {WORTLISTE.name} "
            f"(bitte Dateinamen in WORTLISTE oben im Skript anpassen)"
        )

    print(f"Geladene Hashes: {len(eintraege)}")
    print(f"Wortliste: {WORTLISTE.name}")

    treffer = knacken(eintraege, WORTLISTE)

    print("\nGefundene Hash-Passwort-Paare:")
    for t in treffer:
        print(f"  {t['E-Mail']} -> {t['Passwort']}  [{t['Wortliste']}]")
    print(f"\nTreffer: {len(treffer)} von {len(eintraege)} Hashes")

    ergebnisse_schreiben(treffer, ERGEBNISDATEI)
    print(f"\nErgebnisse wurden geschrieben nach: {ERGEBNISDATEI}")


if __name__ == "__main__":
    main()
