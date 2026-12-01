"""Pure cell parsers for CAPI exports. No I/O, no DB.

Every parser returns ``(value, error)``: ``value`` is None for a blank cell
(``error`` None) or an unparseable one (``error`` set to a short reason).
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

# .NET / Java style tokens (what SurveyToGo & Excel show) -> strptime directives.
_TOKEN_MAP = [
    ("yyyy", "%Y"), ("yy", "%y"), ("MMMM", "%B"), ("MMM", "%b"), ("MM", "%m"),
    ("dd", "%d"), ("HH", "%H"), ("hh", "%I"), ("mm", "%M"), ("ss", "%S"), ("tt", "%p"),
    ("M", "%m"), ("d", "%d"), ("H", "%H"), ("h", "%I"), ("m", "%M"), ("s", "%S"),
]
_TOKEN_RE = re.compile("|".join(re.escape(t) for t, _ in _TOKEN_MAP))
_TOKEN_LOOKUP = dict(_TOKEN_MAP)

# Day-first on purpose (Indonesia / SEA): 03/04/2026 is 3 April.
AUTO_DATE_FORMATS = [
    "dd/MM/yyyy HH:mm:ss", "dd/MM/yyyy HH:mm", "dd/MM/yyyy",
    "dd-MM-yyyy HH:mm:ss", "dd-MM-yyyy HH:mm", "dd-MM-yyyy",
    "dd.MM.yyyy HH:mm:ss", "dd.MM.yyyy HH:mm", "dd.MM.yyyy",
    "yyyy/MM/dd HH:mm:ss", "yyyy/MM/dd HH:mm", "yyyy/MM/dd",
    "dd/MM/yyyy hh:mm:ss tt", "dd/MM/yyyy hh:mm tt",
]

_TIME_ONLY = re.compile(r"^\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?$")


def blank(value: Any) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def net_format_to_strptime(fmt: str) -> str:
    """``dd/MM/yyyy HH:mm:ss`` -> ``%d/%m/%Y %H:%M:%S``."""
    return _TOKEN_RE.sub(lambda m: _TOKEN_LOOKUP[m.group(0)], fmt)


def _naive(dt: datetime) -> datetime:
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


def _from_number(num: float) -> Optional[datetime]:
    """Epoch seconds / ms, or an Excel serial day number."""
    if num >= 1e11:                       # epoch milliseconds
        return datetime(1970, 1, 1) + timedelta(seconds=num / 1000.0)
    if num >= 1e8:                        # epoch seconds
        return datetime(1970, 1, 1) + timedelta(seconds=num)
    if 20000 <= num <= 80000:             # Excel serial date (1954..2118)
        return datetime(1899, 12, 30) + timedelta(days=num)
    return None


def parse_datetime(value: Any, fmt: str = "auto") -> tuple[Optional[datetime], Optional[str]]:
    """Parse a date-time cell.

    ``fmt``: ``auto`` | ``iso`` | ``epoch`` | any .NET pattern (``dd/MM/yyyy HH:mm:ss``).
    A time-only cell is returned as ``datetime(1900,1,1,h,m,s)`` flagged by
    ``is_time_only`` so callers can combine it with a date column.
    """
    if isinstance(value, datetime):
        return _naive(value), None
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day), None
    if isinstance(value, time):
        return datetime.combine(date(1900, 1, 1), value), None
    s = blank(value)
    if s is None:
        return None, None

    fmt = (fmt or "auto").strip()
    if fmt.lower() == "epoch" or isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            num = float(s.replace(",", ".")) if isinstance(value, str) else float(value)
        except ValueError:
            num = None
        if num is not None and fmt.lower() in ("epoch", "auto"):
            dt = _from_number(num)
            return (dt, None) if dt else (None, f"unrecognised number '{s}'")

    if fmt.lower() not in ("auto", "iso", "epoch"):
        try:
            return _naive(datetime.strptime(s, net_format_to_strptime(fmt))), None
        except ValueError:
            return None, f"'{s}' does not match {fmt}"

    try:
        return _naive(datetime.fromisoformat(s.replace("Z", ""))), None
    except ValueError:
        pass
    if fmt.lower() == "iso":
        return None, f"'{s}' is not ISO 8601"

    if _TIME_ONLY.match(s):
        for f in ("%H:%M:%S.%f", "%H:%M:%S", "%H:%M"):
            try:
                return datetime.combine(date(1900, 1, 1), datetime.strptime(s, f).time()), None
            except ValueError:
                continue
    if re.fullmatch(r"\d{9,13}(\.\d+)?", s):
        dt = _from_number(float(s))
        if dt:
            return dt, None
    for f in AUTO_DATE_FORMATS:
        try:
            return datetime.strptime(s, net_format_to_strptime(f)), None
        except ValueError:
            continue
    return None, f"unrecognised date '{s}'"


def is_time_only(value: Any) -> bool:
    if isinstance(value, time) and not isinstance(value, datetime):
        return True
    s = blank(value)
    return bool(s and _TIME_ONLY.match(s))


def has_time_part(value: Any) -> bool:
    """True when the cell carries a time of day (so no date column is needed)."""
    if isinstance(value, datetime):
        return True
    if isinstance(value, date):
        return False
    s = blank(value)
    return bool(s and re.search(r"\d{1,2}:\d{2}", s)) or isinstance(value, (int, float))


def combine_date_time(date_part: datetime, time_part: datetime) -> datetime:
    return datetime.combine(date_part.date(), time_part.time())


def parse_duration(value: Any, unit: str = "auto") -> tuple[Optional[int], Optional[str]]:
    """Duration in whole seconds. ``unit``: auto | seconds | minutes | hms."""
    if isinstance(value, timedelta):
        return int(round(value.total_seconds())), None
    if isinstance(value, time):
        return value.hour * 3600 + value.minute * 60 + value.second, None
    if isinstance(value, datetime):
        return None, "duration is a date-time"
    s = blank(value)
    if s is None:
        return None, None
    unit = (unit or "auto").lower()
    if ":" in s and unit in ("auto", "hms"):
        parts = s.split(":")
        try:
            nums = [float(p.replace(",", ".")) for p in parts]
        except ValueError:
            return None, f"bad duration '{s}'"
        if len(nums) == 3:
            h, m, sec = nums
        elif len(nums) == 2:
            h, m, sec = 0, nums[0], nums[1]
        else:
            return None, f"bad duration '{s}'"
        return int(round(h * 3600 + m * 60 + sec)), None
    try:
        num = float(s.replace(",", "."))
    except ValueError:
        return None, f"bad duration '{s}'"
    if num < 0:
        return None, f"negative duration '{s}'"
    return int(round(num * 60 if unit == "minutes" else num)), None


def parse_coordinate(value: Any) -> tuple[Optional[float], Optional[str]]:
    """One coordinate; accepts ``-6.2088``, decimal comma ``-6,2088``, and degree suffixes."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value), None
    s = blank(value)
    if s is None:
        return None, None
    s = s.replace("°", "").replace(" ", "")
    if "," in s and "." in s:             # 1.234,5 or 1,234.5 -> drop the thousands mark
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s), None
    except ValueError:
        return None, f"bad coordinate '{value}'"


def split_lat_lng(value: Any) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """``"-6.2088,106.8456"`` / ``"-6,2088;106,8456"`` / ``"-6.2 106.8"`` in one cell."""
    s = blank(value)
    if s is None:
        return None, None, None
    s = s.replace("°", "")
    parts: list[str]
    if ";" in s or "|" in s:
        parts = re.split(r"[;|]", s)
    elif re.search(r"\s", s) and s.count(",") != 1:
        parts = s.split()
    elif s.count(",") == 1:
        parts = s.split(",")
    elif s.count(",") == 3:
        bits = s.split(",")
        parts = [",".join(bits[:2]), ",".join(bits[2:])]
    else:
        parts = [s]
    if len(parts) != 2:
        return None, None, f"cannot split coordinates '{s}'"
    lat, e1 = parse_coordinate(parts[0])
    lng, e2 = parse_coordinate(parts[1])
    return lat, lng, e1 or e2
