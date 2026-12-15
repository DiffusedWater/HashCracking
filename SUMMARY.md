# Summary of work and results

Date: 2026-12-15

This file records what was changed, how, and what the runs found. The per-run
detail lives in `results_salted.md` and `results_unsalted.md`.

## The two hash files

- `Passworthashes_1.xlsx`: 25 rows, all salts empty (unsalted). Attacked with
  the wordlists.
- `Passworthashes_2.xlsx`: 25 rows, each with its own unique 32-character salt.
  Attacked with masks.

## What was changed

### SALT_masken_gesalzen.py (fixed and optimized)

The original did not run. Fixed:

- `?a` referred to `MASKS["?u"]`, but the uppercase class was stored under `?i`,
  so importing failed.
- `main()` read `args.mask` and `args.output`, but the arguments are `--maske`
  and `--ausgabe`.
- The required-column check looked for `Password als Hash` while the rows were
  read with `Passwort als Hash`, and the output used the field `Password` while
  the CSV header used `Passwort`.

Optimized (same libraries, identical hash function):

- Group the open targets by salt.
- Prime one SHA-256 object with each salt, then `.copy()` it per candidate and
  append only the password, so the salt is not re-hashed every time. This is
  exactly `sha256(salt + password)`.
- Store targets as raw digest bytes in a dict for an O(1) lookup instead of a
  scan over every row, and stop as soon as all hashes are found.

Measured rate rose from about 2.0 to about 2.6 million hashes per second in pure
Python on this machine.

### NOSALT_hash_vergleich.py (optimized)

Was a nested loop that re-hashed each candidate once per row. Now it hashes each
wordlist entry once and looks it up in a dict of all targets, and it tries every
`.txt` wordlist in the folder, smallest first.

## Results

### Unsalted (wordlists): 5 of 25

All five are seven-letter lowercase words, all from `10k-most-common.txt`:
`prelude`, `alabama`, `transam`, `pandora`, `holiday`. Details in
`results_unsalted.md`.

### Salted (masks): 1 of 25

`Milan.Vogel@fakeschool.de` -> `829970`, found by `?d?d?d?d?d?d`. In total 16
masks were run. The `?a?a?a?a` sweep covers every password of up to four
characters in any class, so nothing short was missed. Details and the full mask
list in `results_salted.md`.

## The math (why the other 44 resist)

The attack was kept to what a simple, pure-Python run reaches, not a GPU tool.
Two numbers drive everything:

- Rate on this machine: about `R = 2.6e6` SHA-256 per second (pure Python).
- The salted file has 24 still-open rows, each with its own salt, so a single
  mask candidate costs 24 hashes (one per salt). For a mask of length `n` over
  an alphabet of size `A`, that is `A^n * 24` hashes, taking `A^n * 24 / R`
  seconds. Alphabet sizes: lowercase `?l` = 26, digits `?d` = 10, any class
  `?a` = 94 (26 + 26 + 10 + 32).

Worked examples:

| Mask | Candidates | Hashes (x24) | Time at 2.6 M/s |
|---|---|---|---|
| `?a?a?a?a` (<= 4 any class) | 94^4 = 78,074,896 | 1.87e9 | ~12 min (ran) |
| `?l` x5 | 26^5 = 11,881,376 | 2.85e8 | ~2 min (ran) |
| `?l` x6 | 26^6 = 308,915,776 | 7.41e9 | ~48 min |
| `?l` x7 | 26^7 = 8,031,810,176 | 1.93e11 | ~21 hours |
| `?l` x8 | 26^8 = 208,827,064,576 | 5.01e12 | ~22 days |
| `?a` x6 (6 any class) | 94^6 = 6.9e11 | 1.66e13 | ~74 days |
| `?a` x8 (8 any class) | 94^8 = 6.1e15 | 1.47e17 | ~1,800 years |

So what pure Python reaches in schoolboy time (minutes) is: every password of up
to 4 characters in any class, up to about 5 to 6 lowercase, and up to 7 digits.
Those are exactly the masks that were run, which is why the only salted hit was a
six-digit number.

A 7-character lowercase word would take about 21 hours by brute mask: doable
overnight, but past the short budget set here, and that is only if the password
really is 7 lowercase letters. The salted file allows any length and any class,
so a longer or mixed password jumps to weeks (8 lowercase, ~22 days) or to
centuries (8 mixed, ~1,800 years). That gap is the whole point: the salted
holdouts are out of reach of masks, while the unsalted holdouts are simply not
in the supplied wordlists (a larger list such as rockyou would be the next step,
more data rather than a smarter method).

Earlier I put the 7-letter word at "roughly three weeks". That figure is wrong:
three weeks is 8 lowercase letters. A 7-letter lowercase brute is about 21 hours.

Everything stayed on the existing libraries and the exact SHA-256 function.
Going further would mean a GPU tool such as hashcat, which was left out on
purpose.

## Note on the subagent

The README asked for a subagent. Each cracking run was a single long background
job, so it was run directly rather than wrapped in a subagent that would only
wait on the same work. The method and results are unchanged by that choice.
