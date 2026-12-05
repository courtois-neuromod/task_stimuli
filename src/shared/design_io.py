"""Read a design file (one row per trial) without depending on PsychoPy's parser.

Why not `psychopy.data.importConditions`? For csv/tsv it rejects any column name that
is not a valid Python name (e.g. " audio_2", written with a space after the comma)
and, in some PsychoPy versions, it then crashes with
    UnboundLocalError: local variable 'trialList' referenced before assignment
instead of saying what is wrong.

`read_design` returns a list of dicts {column: text}:
  * stray spaces around names and values are removed
  * separators , ; or tab are detected from the header line (French-locale
    Excel writes ";")
  * utf-8 (with or without BOM) and Windows-1252 files are accepted
  * ALL values stay text ("3" stays "3"): the task converts what it needs
    (int("3")), so nothing is silently re-typed
  * Excel files (.xlsx/.xls) are handed to PsychoPy
Only the standard library is used, so it can be tested without PsychoPy.
"""
import csv


def read_design(path):
    path = str(path)
    if path.lower().endswith((".xlsx", ".xlsm", ".xls")):
        from psychopy import data  # imported here so this module works without PsychoPy

        return data.importConditions(path)

    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with open(path, newline="", encoding=encoding) as f:
                text = f.read()
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError(f"{path}: cannot decode the file (expected utf-8 or Windows-1252 text)")

    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        raise ValueError(f"{path}: needs a header line and at least one trial line")
    delimiter = max(",;\t", key=lines[0].count)  # the separator used most in the header
    rows = list(csv.reader(lines, delimiter=delimiter))

    header = [h.strip() for h in rows[0]]
    while header and not header[-1]:
        header.pop()  # trailing separator added by spreadsheet programs
    if not all(header) or len(set(header)) != len(header):
        raise ValueError(f"{path}: the header has an empty or repeated column name: {header}")

    trials = []
    for line_no, cells in enumerate(rows[1:], start=2):
        while len(cells) > len(header) and not cells[-1].strip():
            cells.pop()  # trailing separators added by spreadsheet programs
        if len(cells) != len(header):
            raise ValueError(
                f"{path}, line {line_no}: {len(cells)} cells but the header has {len(header)} "
                f"columns ({header})"
            )
        trials.append({name: cell.strip() for name, cell in zip(header, cells)})
    return trials
