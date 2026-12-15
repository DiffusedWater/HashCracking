# Results: unsalted hashes (Passworthashes_1.xlsx)

Date: 2026-12-15
Script: `NOSALT_hash_vergleich.py` (optimized)
Hashes in the file: 25
Cracked: 5 of 25

## Method

All 25 hashes in `Passworthashes_1.xlsx` have an empty salt, so a candidate is
hashed only once and looked up in a dict of all target hashes. The script tries
every `.txt` wordlist in the folder, smallest first, and stops testing a hash as
soon as it is found. All five hits came from `10k-most-common.txt`; the other
wordlists added nothing.

Wordlists used (all `.txt` files in the folder):

- `10k-most-common.txt`
- `100k-most-used-passwords-NCSC.txt`
- `German_common-password-list-top-10000.txt`
- `German_common-password-list-top-100000.txt`
- `word-list-7-letters.txt`

## Cracked e-mail / hash / password combos

| E-Mail | Hash (SHA-256) | Password | Wordlist |
|---|---|---|---|
| Paul.Wagner@fakeschool.de | `2340486ee63d60f5587b8d7adf27a1c2aa0914e8df3588c0b1f372fcc3ba8543` | `prelude` | 10k-most-common.txt |
| Lea.Becker@fakeschool.de | `0a14a1797925f8b61d010574c110617ee9bce8918da92c2187b9d02b68a792ba` | `alabama` | 10k-most-common.txt |
| Lina.Koch@fakeschool.de | `50db3805b4f95280749012c82afdb09f883c9420c502f1d7cc71c8a1679cc1fd` | `transam` | 10k-most-common.txt |
| Ben.Schwarz@fakeschool.de | `5a7b2e919d9eb13cbcfcdaa0bda8bf6aec156a00e29448e96f1702676f70b119` | `pandora` | 10k-most-common.txt |
| Luis.Braun@fakeschool.de | `81c16d337a1b73144ebf20b45661f2b02aa0b22e886a978d6b2ec929cdaaee9e` | `holiday` | 10k-most-common.txt |

## The other 20

The remaining 20 passwords are not in any of the supplied wordlists. All five
that cracked are seven-letter lowercase dictionary words, which fits the file
`word-list-7-letters.txt`, but those twenty are simply absent from the lists at
hand. A larger wordlist (for example rockyou) would be the next step; that is a
bigger-data attack, not a smarter one.
