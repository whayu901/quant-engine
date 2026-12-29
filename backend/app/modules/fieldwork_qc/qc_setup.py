"""QC setup: describe a batch's questionnaire so a person can set its rules.

Every study has its own question names, length, quota and sampling area. This
module reads the imported answers and returns what someone needs to fill those
in, plus suggestions for the two question blocks. Suggestions are never applied
on their own: a person confirms them. Pure: no DB, no I/O.
"""

from __future__ import annotations

from collections import Counter
from statistics import median
from typing import Any, Optional

from ...core.exceptions import ValidationException
from . import engine

# Below these sizes, identical answers happen by chance too often to mean anything
# (a duplicate is a critical fraud flag, so it needs the longer block).
MIN_RATING_BLOCK = 3
MIN_DUPLICATE_BLOCK = 5

MAX_CHOICES = 40            # list every value of a question up to this many
SAMPLE_VALUES = 3
SAMPLE_CHARS = 60
MIN_ANSWERED_SHARE = 0.8    # a compared question should be asked of nearly everyone


# --- describing the questionnaire --------------------------------------------

def _scale_max(values) -> Optional[int]:
    """Top of the scale when every value looks like a 0..10 rating, else None."""
    if len(values) < 2:
        return None
    try:
        nums = [int(v) for v in values]
    except ValueError:
        return None
    return max(nums) if min(nums) >= 0 and 3 <= max(nums) <= 10 else None


def _choice_order(value: str):
    return (0, int(value), "") if value.isdecimal() else (1, 0, value.lower())


def profile_questions(interviews) -> list[dict]:
    """One entry per question, in questionnaire order."""
    seen: dict[str, Counter] = {}
    for iv in interviews:
        for key, value in (iv.answers or {}).items():
            counts = seen.setdefault(key, Counter())
            text = "" if value is None else engine.answer_text(value)
            if text:
                counts[text] += 1
    return [{
        "key": key,
        "answered": sum(counts.values()),
        "distinct": len(counts),
        "samples": [v[:SAMPLE_CHARS] for v, _ in counts.most_common(SAMPLE_VALUES)],
        "choices": sorted(counts, key=_choice_order) if len(counts) <= MAX_CHOICES else [],
        "scale_max": _scale_max(counts),
    } for key, counts in seen.items()]


def suggest_rating_block(questions: list[dict]) -> list[str]:
    """The longest run of neighbouring questions on the same rating scale."""
    best: list[str] = []
    run: list[str] = []
    top = None
    for q in questions:
        if q["scale_max"] is None:
            run, top = [], None
        elif q["scale_max"] == top:
            run.append(q["key"])
        else:
            run, top = [q["key"]], q["scale_max"]
        if len(run) > len(best):
            best = list(run)
    return best if len(best) >= MIN_RATING_BLOCK else []


def suggest_duplicate_block(questions: list[dict], n_interviews: int) -> list[str]:
    """Questions nearly everyone answered and whose answers vary. Columns that are
    unique per interview (names, phone numbers, ids) are left out: they would make
    every interview look different and hide copied answers."""
    block = [q["key"] for q in questions
             if q["answered"] >= MIN_ANSWERED_SHARE * n_interviews
             and 1 < q["distinct"] < q["answered"]]
    return block if len(block) >= MIN_DUPLICATE_BLOCK else []


def describe(interviews) -> dict:
    questions = profile_questions(interviews)
    durations = [iv.duration_sec for iv in interviews if iv.duration_sec is not None]
    coords = [c for c in (engine.coord_key(iv) for iv in interviews) if c]
    return {
        "interviews": len(interviews),
        "questions": questions,
        "suggested_rating_block": suggest_rating_block(questions),
        "suggested_duplicate_block": suggest_duplicate_block(questions, len(interviews)),
        "median_duration_sec": round(median(durations)) if durations else None,
        "gps_range": {
            "lat_min": min(c[0] for c in coords), "lat_max": max(c[0] for c in coords),
            "lng_min": min(c[1] for c in coords), "lng_max": max(c[1] for c in coords),
        } if coords else None,
    }


# --- validating what the person entered --------------------------------------

def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fail(field: str, message: str):
    raise ValidationException(message, {"field": field})


def _check_block(rules: dict, field: str, label: str, minimum: int, known: set[str]) -> None:
    block = rules.get(field)
    if not block:
        return
    if not isinstance(block, list) or not all(isinstance(k, str) for k in block):
        _fail(field, f"{label} must be a list of questions.")
    if len(set(block)) < minimum:
        _fail(field, f"{label} needs at least {minimum} questions.")
    _check_known(field, block, known)


def _check_known(field: str, keys: list[str], known: set[str]) -> None:
    unknown = [k for k in keys if k not in known]
    if known and unknown:
        _fail(field, f"Not in this batch's questionnaire: {', '.join(unknown[:5])}")


def validate_rules(rules: dict, known_questions: set[str]) -> None:
    """Reject rules that could not work. A missing or None rule is fine: it means
    "not set". `known_questions` empty = nothing imported yet, names unchecked."""
    lo, hi = rules.get("speeder_below"), rules.get("too_long_above")
    for field, label, value in (("speeder_below", "Minimum duration", lo),
                                ("too_long_above", "Maximum duration", hi)):
        if value is not None and (not _is_number(value) or value <= 0):
            _fail(field, f"{label} must be a number of seconds above 0.")
    if lo is not None and hi is not None and lo >= hi:
        _fail("too_long_above", "Maximum duration must be longer than the minimum.")

    gap = rules.get("cadence_min_gap_sec")
    if gap is not None and (not _is_number(gap) or gap < 0):
        _fail("cadence_min_gap_sec", "Minimum gap must be 0 seconds or more.")

    box = rules.get("gps_bbox")
    if box:
        corners = ("lat_min", "lat_max", "lng_min", "lng_max")
        if not isinstance(box, dict) or not all(_is_number(box.get(c)) for c in corners):
            _fail("gps_bbox", "The sampling area needs all four coordinates.")
        if not (-90 <= box["lat_min"] < box["lat_max"] <= 90
                and -180 <= box["lng_min"] < box["lng_max"] <= 180):
            _fail("gps_bbox", "The sampling area's minimum must be below its maximum, in valid coordinates.")

    _check_block(rules, "straightlining_block", "The rating block", MIN_RATING_BLOCK, known_questions)
    _check_block(rules, "duplicate_block", "The comparison block", MIN_DUPLICATE_BLOCK, known_questions)

    quota = rules.get("eligibility")
    if quota:
        if not isinstance(quota, dict):
            _fail("eligibility", "Eligibility must name a question and its allowed answers.")
        if quota.get("question"):
            if not isinstance(quota.get("allowed"), list) or not quota["allowed"]:
                _fail("eligibility", "Choose at least one allowed answer for the screening question.")
            _check_known("eligibility", [quota["question"]], known_questions)
