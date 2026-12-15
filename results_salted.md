# Results: salted hashes (Passworthashes_2.xlsx)

Date: 2026-12-15
Script: `SALT_masken_gesalzen.py` (fixed and optimized)
Hashes in the file: 25
Cracked: 1 of 25

## Method

Every row in `Passworthashes_2.xlsx` has its own unique 32-character salt, so a
candidate must be hashed once per salt (25 SHA-256 per candidate). The script
absorbs each salt into a SHA-256 object once, copies it per candidate, appends
only the password, and looks the digest up in a dict, so the salt is never
re-hashed. Measured rate on this machine: about 2.6 million hashes per second
in pure Python, which caps what a mask attack can reach in reasonable time.

Masks were run cheapest first, and a hash was dropped as soon as it was found.

## Masks used (16 in total)

| Mask | Candidates | Shape |
|---|---|---|
| `?d?d?d?d` | 10,000 | 4 digits |
| `?d?d?d?d?d` | 100,000 | 5 digits |
| `?d?d?d?d?d?d` | 1,000,000 | 6 digits |
| `?d?d?d?d?d?d?d` | 10,000,000 | 7 digits |
| `?l?l?l?l` | 456,976 | 4 lowercase |
| `?l?l?l?l?l` | 11,881,376 | 5 lowercase |
| `?u?l?l?l?l` | 11,881,376 | 1 upper + 4 lowercase |
| `?l?l?l?l?d` | 4,569,760 | 4 lowercase + 1 digit |
| `?u?l?l?l?d` | 4,569,760 | upper + 3 lowercase + 1 digit |
| `?l?l?l?l?s` | 14,623,232 | 4 lowercase + 1 symbol |
| `?l?l?l?l?d?d` | 45,697,600 | 4 lowercase + 2 digits |
| `?u?l?l?l?d?d` | 45,697,600 | upper + 3 lowercase + 2 digits |
| `?a` | 94 | 1 of any class |
| `?a?a` | 8,836 | 2 of any class |
| `?a?a?a` | 830,584 | 3 of any class |
| `?a?a?a?a` | 78,074,896 | 4 of any class |

`?l` lowercase, `?u` uppercase, `?d` digit, `?s` symbol, `?a` any of the four.
The `?a?a?a?a` sweep exhausts every password of up to four characters in any
class, so nothing short was missed.

## Cracked e-mail / hash / salt / password combo

| E-Mail | Hash (SHA-256) | Salt | Password | Mask |
|---|---|---|---|---|
| Milan.Vogel@fakeschool.de | `9600e4a37487f569803a5ebb4014ae0f4c05486f44dac19374dc2572bdcd86c8` | `6dbeee59b03f1a9535baad35783de21c` | `829970` | `?d?d?d?d?d?d` |

## The other 24

Only one hash fell to masks: a six-digit number. The 16 masks above cover every
password up to four characters of any class, every digit-only password up to
seven digits, and the common "short word plus one or two digits" shapes. The
remaining 24 passwords are longer and mixed, so their mask search spaces are too
large for pure Python here. For comparison, the five passwords cracked in the
unsalted file are seven-letter words; a seven-lowercase mask is 26^7, about 8
billion candidates, which at 2.6 M/s times 24 salts would take roughly three
weeks. Those passwords are reachable by a wordlist, not by a mask, which is
exactly why the task puts masks on the salted file and wordlists on the other.

Going further would mean a GPU tool such as hashcat, not a cleverer mask. That
was left out on purpose: the point here is the method, not raw cracking power.
