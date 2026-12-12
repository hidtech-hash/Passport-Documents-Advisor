import re
from datetime import date


def norm_name(s):
    return " ".join(re.sub(r"[^A-Z ]", " ", (s or "").upper()).split())


def parse_date(s):
    m = re.fullmatch(r"\s*(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})\s*", s or "")
    if not m:
        return None
    d, mo, y = (int(x) for x in m.groups())
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def age_on(dob, today=None):
    d = parse_date(dob)
    if not d:
        return None
    t = today or date.today()
    return t.year - d.year - ((t.month, t.day) < (d.month, d.day))


def years_between(a, b):
    """Positive when b is later than a."""
    return (b - a).days / 365.25
