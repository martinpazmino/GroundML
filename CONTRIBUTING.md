# Contributing to GroundML

GroundML says how well TBM data tell the ground at the face. A leak between training and test, or a label taken from
the thing it is compared with, gives a convincing wrong answer, the worst case for a thesis and for a drive; that is
why the rules below are checks.

## Set up

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -c constraints.txt   # Python 3.13; with another version, without -c
pip install -e .
QT_QPA_PLATFORM=offscreen python -m pytest
```

## Before every pull request

1. `python -m pytest` passes (GitHub runs it on every push: [Prüfungen](.github/workflows/pruefungen.yml)).
2. **Method changed** (`bewertung.py`, `vertrauen.py`, `tabellen.py`): the rule is in [docs/02](docs/02_method_from_the_vault.md)
   with its source in the vault, a test shows it, and a decision goes into [docs/05](docs/05_decisions.md) (ML…).
3. **Data Dictionary or package schema:** never edited here; copy both files from GroundTunnel and update `QUELLE` in
   `groundml/woerterbuch.py` and the table in [docs/04 §3](docs/04_packages_and_dictionary.md).
4. **Widgets changed:** the example workflow still loads (`tests/test_ablauf.py`).
5. **Dependencies changed:** `requirements.txt` and the exact versions in `constraints.txt` (`pip freeze`).

## Project rules (checked by `tests/test_hausregeln.py`)

- **No project data in the repository** (packages, ring tables, results; ML7): tests build P00 at run time.
- **Nothing swallowed silently:** no `except` without a type or with an empty body.
- **Environment variables** start with `GROUNDML_`.
- **No network** (ML8).
- **No secrets and no ids of language models** in the files.
- **Documentation as linked notes:** frontmatter with `title`, a line `Up:`, no dead relative links.

And, as in GroundModel and GroundTunnel:
- a doubtful value is **marked**, never deleted or hidden;
- general rules, never exceptions for one project or one machine;
- documentation in **English** with the German technical terms; code, comments and interface texts in **German**.

## License

By contributing you agree that your contribution is licensed under AGPL-3.0-or-later.
