# How to run the salted mask attack

This runs the mask attack on the salted hashes (`Passworthashes_2.xlsx`) with a
6-character and a 7-character all-lowercase mask. It is meant to run on any
machine, not a specific one.

## 1. Requirements

- Python 3.9 or newer.
- The `openpyxl` library:

```
pip install openpyxl
```

- A copy of this folder, with `SALT_masken_gesalzen.py`, `overnight_run.py` and
  `Passworthashes_2.xlsx` all in it.

## 2. Open a terminal in this folder

Everything below assumes the terminal's current directory is this folder (the
one holding `SALT_masken_gesalzen.py`). On Windows use `python`, on Linux or
macOS use `python3` if `python` is not found.

## 3. Run the two masks manually (one at a time)

6 lowercase letters (short run, roughly 45 minutes on a ~2.6 M hashes/s CPU):

```
python SALT_masken_gesalzen.py --maske "?l?l?l?l?l?l" --ausgabe hits_l6.csv
```

7 lowercase letters (long run, roughly 21 hours on the same CPU):

```
python SALT_masken_gesalzen.py --maske "?l?l?l?l?l?l?l" --ausgabe hits_l7.csv
```

Keep the quotes around the mask so the shell does not treat `?` as a wildcard.
Each run prints progress, prints every hit as it is found, and at the end writes
the found passwords to the `--ausgabe` file (only if at least one was found).
The runtime scales with the CPU: a faster machine finishes sooner, a slower one
later.

## 4. Or run both unattended (recommended for overnight)

Start the runner once. It does the 6-character mask first, then the
7-character mask, dropping any hash it has already cracked:

```
python overnight_run.py
```

It writes two things into this folder:

- `overnight_run_<date>_<time>.log` : a timestamped log with each mask's start,
  end, runtime and every hit. This is the one file to read in the morning.
- `overnight_hits.csv` : the cracked e-mail / hash / salt / password rows (only
  written if something was found).

To keep the full console output as well, redirect it. PowerShell (Windows):

```
python overnight_run.py *> console.log
```

bash (Linux or macOS):

```
python3 overnight_run.py > console.log 2>&1
```

## 5. What to expect

Only passwords that really are 6 or 7 lowercase letters can be found this way.
Longer or mixed passwords (upper case, digits, symbols) are out of reach of this
brute force: 8 lowercase letters alone is about 22 days, and 8 mixed characters
is on the order of centuries. See `SUMMARY.md` for the full search-space math.
