from pathlib import Path
from itertools import product
import hashlib
import openpyxl


# Hier festlegen, welche Passwortlängen getestet werden.
# Beispiel: [6, 7, 8, 9] oder [8] oder [6, 8, 10]
PASSWORTLAENGEN = [6, 7, 8, 9]

# Ausschließlich Kleinbuchstaben des englischen Alphabets.
ZEICHEN = "abcdefghijklmnopqrstuvwxyz"

ORDNER = Path(__file__).resolve().parent
EXCELDATEI = ORDNER / "Passworthashes_1.xlsx"

HASH_SPALTE = "Passwort als Hash"
SALT_SPALTE = "Salt"
EMAIL_SPALTE = "E-Mail"


def hash_passwort(passwort: str, salt: str = "") -> str:
    text = salt + passwort
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hashwerte_aus_excel_laden(dateipfad: Path) -> list[dict]:
    arbeitsmappe = openpyxl.load_workbook(
        dateipfad, data_only=True, read_only=True
    )
    tabelle = arbeitsmappe.active

    kopfzeile = next(
        tabelle.iter_rows(min_row=1, max_row=1, values_only=True)
    )
    spalten = {
        str(name).strip(): index
        for index, name in enumerate(kopfzeile)
        if name is not None
    }

    if HASH_SPALTE not in spalten:
        arbeitsmappe.close()
        raise ValueError(f"Die Spalte '{HASH_SPALTE}' wurde nicht gefunden.")

    eintraege = []
    for zeile in tabelle.iter_rows(min_row=2, values_only=True):
        hashwert = zeile[spalten[HASH_SPALTE]]
        if not hashwert:
            continue

        email = (
            zeile[spalten[EMAIL_SPALTE]]
            if EMAIL_SPALTE in spalten else ""
        )
        salt = (
            zeile[spalten[SALT_SPALTE]]
            if SALT_SPALTE in spalten else ""
        )

        eintraege.append({
            "email": str(email) if email is not None else "",
            "hash": str(hashwert).strip().lower(),
            "salt": str(salt) if salt is not None else "",
        })

    arbeitsmappe.close()
    return eintraege


def brute_force(eintraege: list[dict]) -> list[dict]:
    trefferliste = []

    # Hashes nach Salt gruppieren. So muss jeder Kandidat pro Salt nur
    # einmal gehasht werden, statt für jeden Excel-Eintrag erneut.
    gruppen = {}
    for eintrag in eintraege:
        salt = eintrag["salt"]
        gruppen.setdefault(salt, {}).setdefault(
            eintrag["hash"], []
        ).append(eintrag)

    for salt, hashes in gruppen.items():
        noch_offen = dict(hashes)
        print(f"\nStarte Suche für Salt: {salt!r}")

        for laenge in PASSWORTLAENGEN:
            if not noch_offen:
                break

            anzahl_kandidaten = len(ZEICHEN) ** laenge
            print(
                f"Teste Länge {laenge}: "
                f"{anzahl_kandidaten:,} mögliche Zeichenfolgen"
            )

            for kombination in product(ZEICHEN, repeat=laenge):
                passwort = "".join(kombination)
                hashwert = hash_passwort(passwort, salt)

                if hashwert in noch_offen:
                    for eintrag in noch_offen.pop(hashwert):
                        trefferliste.append({
                            "E-Mail": eintrag["email"],
                            "Hash": hashwert,
                            "Passwort": passwort,
                            "Salt": salt,
                        })

                    print(f"Treffer gefunden: {passwort}")

                    if not noch_offen:
                        break

    return trefferliste


def main():
    eintraege = hashwerte_aus_excel_laden(EXCELDATEI)

    print(f"Geladene Hashes: {len(eintraege)}")
    print(f"Getestete Längen: {PASSWORTLAENGEN}")
    print(f"Zeichensatz: {ZEICHEN}")

    trefferliste = brute_force(eintraege)

    print("\nGefundene Hash-Passwort-Paare:")
    for treffer in trefferliste:
        print(treffer)

    print(f"\nTreffer: {len(trefferliste)} von {len(eintraege)} Hashes")


if __name__ == "__main__":
    main()
