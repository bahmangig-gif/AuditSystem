"""Blank starting state for A/C workpapers: structure stays, client data does not."""

from services.audit_planning_calculations import number

def blank_row(row, keep):
    """Keep only the structural columns listed in ``keep``."""
    return tuple(value if i in keep else "" for i, value in enumerate(row))


def _filled(row, indexes):
    return any(number(row[i]) is not None for i in indexes if i < len(row))


def has_indicator_input(rows):
    return any(_filled(r, [3]) and _filled(r, [4]) for r in rows)


def balance_rows_to_calculate(rows):
    return [i for i, r in enumerate(rows) if _filled(r, range(1, 7))]


def materiality_rows_to_calculate(rows):
    """Indexes to allocate over, or [] while a balance still lacks its factor."""
    used = [i for i, r in enumerate(rows) if _filled(r, [1])]
    return used if all(_filled(rows[i], [3]) for i in used) else []


def merge(original, indexes, calculated):
    merged = list(original)
    for index, row in zip(indexes, calculated):
        merged[index] = row
    return merged
