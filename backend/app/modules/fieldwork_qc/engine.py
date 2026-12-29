"""
Fieldwork QC — Phase 3 detectors + scoring.

Pure, deterministic, explainable. No LLM, no audio-vs-answers (Phase 5), no
interviewer-anomaly / report (Phase 4). Functions here have NO DB side effects:
they read attributes off Interview-like objects and return flag dicts. The
DB-writing orchestration lives in `tasks.run_fieldwork_qc`.

Each flag is `{"check": <str>, "severity": <str>, "detail": <evidence dict>}`.
The `check` strings are a stable contract (compared directly in tests):

    speeder, too_long, straightlining, gps_out_of_area, gps_identical,
    duplicate_openend, audio_presence, cadence_impossible, eligibility

Thresholds come from `batch.rules`, falling back to DEFAULT_RULES. The rules that
describe one study (STUDY_RULES) only fall back for the reference dataset; on any
other questionnaire they stay unset and `check_status` says which checks did not
run. Severities feed scoring: a single `critical` flag (or a
failed eligibility) rejects an interview; only `warn` flags downgrade it to
`flag`; no flags means `pass`.
"""

import re
from collections import defaultdict

# --- check names (stable contract) -----------------------------------------
SPEEDER = "speeder"
TOO_LONG = "too_long"
STRAIGHTLINING = "straightlining"
GPS_OUT_OF_AREA = "gps_out_of_area"
GPS_IDENTICAL = "gps_identical"
DUPLICATE_OPENEND = "duplicate_openend"
AUDIO_PRESENCE = "audio_presence"
CADENCE_IMPOSSIBLE = "cadence_impossible"
ELIGIBILITY = "eligibility"
# Phase 5: audio-vs-answers cross-check. Critical because a discrepancy between
# what the respondent said on tape and what was recorded in the survey is strong
# evidence of fabrication (the interviewer filled answers without conducting the
# interview), which is the same fraud category as GPS_IDENTICAL / CADENCE_IMPOSSIBLE.
AUDIO_MISMATCH = "audio_mismatch"

# --- severity by check ------------------------------------------------------
WARN = "warn"
CRITICAL = "critical"
SEVERITY = {
    SPEEDER: WARN,
    TOO_LONG: WARN,
    STRAIGHTLINING: WARN,
    GPS_OUT_OF_AREA: WARN,
    AUDIO_PRESENCE: WARN,
    GPS_IDENTICAL: CRITICAL,
    DUPLICATE_OPENEND: CRITICAL,
    CADENCE_IMPOSSIBLE: CRITICAL,
    ELIGIBILITY: CRITICAL,
    AUDIO_MISMATCH: CRITICAL,
}

# Score penalty per severity (documented; clean interviews always score 1.0/pass).
_PENALTY = {WARN: 0.2, CRITICAL: 0.5}

# Fabrication / curbstoning checks — these are what reject as fraud (as opposed
# to `eligibility`, which is a screen-out, not fabrication). AUDIO_MISMATCH is
# included because a mismatch between the audio and the recorded answers is
# direct evidence of answer fabrication; report/anomaly treat it consistently.
FABRICATION_CHECKS = frozenset({GPS_IDENTICAL, DUPLICATE_OPENEND, CADENCE_IMPOSSIBLE, AUDIO_MISMATCH})

# Interviewer anomaly weights (each input ratio is 0..1, so the score is 0..1).
#   anomaly = 0.5 * critical-fabrication ratio
#           + 0.2 * speeder ratio
#           + 0.3 * overall flag rate
# Fabrication is weighted highest (it is deliberate cheating); speeding and the
# overall flag rate are softer signals.
_ANOMALY_W_FABRICATION = 0.5
_ANOMALY_W_SPEEDER = 0.2
_ANOMALY_W_FLAG_RATE = 0.3

# --- defaults (mirror the reference dataset) --------------------------------
DEFAULT_RULES = {
    "speeder_below": 240,
    "too_long_above": 2400,
    "gps_bbox": {"lat_min": -6.40, "lat_max": -6.05,
                 "lng_min": 106.65, "lng_max": 106.95},
    "straightlining_block": ["q3_brand_quality", "q4_value", "q5_trust",
                             "q6_innovation", "q7_service", "q8_recommend"],
    # duplicate uses the full answer vector incl. the open-end (q9), so that
    # straightlined-but-distinct rows are NOT treated as duplicates.
    "duplicate_block": ["q3_brand_quality", "q4_value", "q5_trust",
                        "q6_innovation", "q7_service", "q8_recommend",
                        "q9_brand_word"],
    "eligibility": {"q1_age_in": ["18-24", "25-34", "35-44"]},
    "cadence_min_gap_sec": 60,
    # Phase 5 audio-vs-answers thresholds.
    # audio_min_speakers: a real interview needs at least one interviewer and one
    #   respondent speaking; a single-speaker or silent recording is a strong
    #   fabrication signal.
    # audio_min_speech_ratio: the speech span (max end_sec - min start_sec across
    #   all segments) divided by the claimed interview duration must meet this
    #   ratio; a recording that is overwhelmingly silent relative to the survey
    #   length suggests the audio file was not the actual interview.
    "audio_min_speakers": 2,
    "audio_min_speech_ratio": 0.4,
}


# Rules that describe ONE study: its questionnaire length, question names, quota
# and sampling area. The defaults above are the reference dataset's, so they only
# apply to data that really is that questionnaire. Any other batch starts with
# these unset, and the matching checks report "not run" (see `check_status`) until
# someone fills them in, instead of judging a real study by the demo's rules.
STUDY_RULES = ("speeder_below", "too_long_above", "gps_bbox",
               "straightlining_block", "duplicate_block", "eligibility")


def uses_reference_questionnaire(interviews) -> bool:
    wanted = set(DEFAULT_RULES["duplicate_block"])
    return any(wanted <= set(getattr(iv, "answers", None) or {}) for iv in interviews)


def resolve_rules(batch_rules, interviews=None) -> dict:
    """Shallow-merge a batch's rules over the defaults (nested dicts merged).

    Pass the batch's `interviews` so the reference study's rules are not applied
    to a different questionnaire. A rule explicitly set to None is switched off.
    """
    rules = dict(DEFAULT_RULES)
    if interviews and not uses_reference_questionnaire(interviews):
        rules.update({k: None for k in STUDY_RULES})
    for k, v in (batch_rules or {}).items():
        if isinstance(v, dict) and isinstance(rules.get(k), dict):
            merged = dict(rules[k]); merged.update(v); rules[k] = merged
        else:
            rules[k] = v
    return rules


def _ans(iv, key):
    """An answer, or None when it is missing. A blank cell (a question skipped by
    routing) is missing, not an answer: two blanks are not "the same answer"."""
    value = (getattr(iv, "answers", None) or {}).get(key)
    return None if value is None or not str(value).strip() else value


def answer_text(value) -> str:
    """Comparable form of an answer: Excel yields 3 or 3.0 where a CSV yields "3"."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def eligibility_rule(rules):
    """(question, allowed values), or None when no quota is set. Also reads the
    original `{"q1_age_in": [...]}` form."""
    spec = rules.get("eligibility") or {}
    if spec.get("question") and spec.get("allowed"):
        return spec["question"], spec["allowed"]
    if spec.get("q1_age_in"):
        return "q1_age", spec["q1_age_in"]
    return None


def coord_key(iv):
    """Rounded (lat, lng), or None without a usable fix. Devices write 0,0 when
    they have no fix, so 0,0 is missing GPS, not a shared location."""
    if iv.gps_lat is None or iv.gps_lng is None or (iv.gps_lat == 0 and iv.gps_lng == 0):
        return None
    return (round(iv.gps_lat, 6), round(iv.gps_lng, 6))


# --- single-row detectors ---------------------------------------------------

def detect_speeder(interviews, rules):
    out = []
    lo = rules.get("speeder_below")
    if not lo:
        return out
    for iv in interviews:
        if iv.duration_sec is not None and iv.duration_sec < lo:
            out.append((iv, {"check": SPEEDER, "severity": SEVERITY[SPEEDER],
                             "detail": {"duration_sec": iv.duration_sec, "threshold": lo}}))
    return out


def detect_too_long(interviews, rules):
    out = []
    hi = rules.get("too_long_above")
    if not hi:
        return out
    for iv in interviews:
        if iv.duration_sec is not None and iv.duration_sec > hi:
            out.append((iv, {"check": TOO_LONG, "severity": SEVERITY[TOO_LONG],
                             "detail": {"duration_sec": iv.duration_sec, "threshold": hi}}))
    return out


def detect_straightlining(interviews, rules):
    out = []
    block = rules.get("straightlining_block")
    if not block:
        return out
    for iv in interviews:
        vals = [_ans(iv, k) for k in block]
        if all(v is not None for v in vals) and len({answer_text(v) for v in vals}) == 1:
            out.append((iv, {"check": STRAIGHTLINING, "severity": SEVERITY[STRAIGHTLINING],
                             "detail": {"block": block, "value": vals[0]}}))
    return out


def detect_gps_out_of_area(interviews, rules):
    out = []
    bb = rules.get("gps_bbox")
    if not bb:
        return out
    for iv in interviews:
        if coord_key(iv) is None:
            continue
        if not (bb["lat_min"] <= iv.gps_lat <= bb["lat_max"]
                and bb["lng_min"] <= iv.gps_lng <= bb["lng_max"]):
            out.append((iv, {"check": GPS_OUT_OF_AREA, "severity": SEVERITY[GPS_OUT_OF_AREA],
                             "detail": {"lat": iv.gps_lat, "lng": iv.gps_lng, "bbox": bb}}))
    return out


def _has_audio(iv) -> bool:
    return bool((getattr(iv, "audio_ref", None) or "").strip())


def detect_audio_presence(interviews, rules):
    """Interviews without a recording, in a batch that has recordings. When NO
    interview has one, the export simply carries no audio column: that is a
    check that could not run, not a flag on every interview."""
    out = []
    if not any(_has_audio(iv) for iv in interviews):
        return out
    for iv in interviews:
        if not _has_audio(iv):
            out.append((iv, {"check": AUDIO_PRESENCE, "severity": SEVERITY[AUDIO_PRESENCE],
                             "detail": {"reason": "missing audio recording"}}))
    return out


def detect_eligibility(interviews, rules):
    out = []
    rule = eligibility_rule(rules)
    if not rule:
        return out
    question, allowed = rule
    accepted = {answer_text(a) for a in allowed}
    for iv in interviews:
        value = _ans(iv, question)
        if value is not None and answer_text(value) not in accepted:
            out.append((iv, {"check": ELIGIBILITY, "severity": SEVERITY[ELIGIBILITY],
                             "detail": {"question": question, "value": value, "allowed": allowed}}))
    return out


# --- cross-row detectors (grouped per interviewer) --------------------------

def _by_interviewer(interviews):
    """Interviews grouped per interviewer. Rows without an interviewer are left
    out: lumping them together would compare strangers as if they were one person."""
    groups = defaultdict(list)
    for iv in interviews:
        if iv.interviewer_id:
            groups[iv.interviewer_id].append(iv)
    return groups


def detect_gps_identical(interviews, rules):
    """Coordinates reused by >=2 interviews of the SAME interviewer."""
    out = []
    for interviewer, group in _by_interviewer(interviews).items():
        coords = defaultdict(list)
        for iv in group:
            ck = coord_key(iv)
            if ck is not None:
                coords[ck].append(iv)
        for ck, members in coords.items():
            if len(members) >= 2:
                ids = [m.external_id for m in members]
                for iv in members:
                    out.append((iv, {"check": GPS_IDENTICAL, "severity": SEVERITY[GPS_IDENTICAL],
                                     "detail": {"lat": ck[0], "lng": ck[1], "count": len(members),
                                                "interviewer_id": interviewer, "shared_with": ids}}))
    return out


def detect_duplicate_openend(interviews, rules):
    """Full answer vector (the duplicate block) repeated by >=2 interviews of one interviewer."""
    out = []
    block = rules.get("duplicate_block")
    if not block:
        return out
    for interviewer, group in _by_interviewer(interviews).items():
        vectors = defaultdict(list)
        for iv in group:
            vals = [_ans(iv, k) for k in block]
            if all(v is not None for v in vals):
                vectors[tuple(answer_text(v) for v in vals)].append(iv)
        for vec, members in vectors.items():
            if len(members) >= 2:
                ids = [m.external_id for m in members]
                for iv in members:
                    out.append((iv, {"check": DUPLICATE_OPENEND, "severity": SEVERITY[DUPLICATE_OPENEND],
                                     "detail": {"block": block, "vector": list(vec),
                                                "count": len(members), "interviewer_id": interviewer,
                                                "shared_with": ids}}))
    return out


def detect_cadence(interviews, rules):
    """Impossible back-to-back interviews by one interviewer.

    Sorting each interviewer's interviews by start time, a transition is
    impossible when the next starts before the previous ended, or the gap is
    below `cadence_min_gap_sec`. BOTH interviews of the transition are flagged.
    """
    out = []
    min_gap = rules.get("cadence_min_gap_sec") or 0
    for interviewer, group in _by_interviewer(interviews).items():
        timed = [iv for iv in group if iv.started_at and iv.ended_at]
        timed.sort(key=lambda iv: iv.started_at)
        for prev, cur in zip(timed, timed[1:]):
            gap = (cur.started_at - prev.ended_at).total_seconds()
            overlap = cur.started_at < prev.ended_at
            if overlap or gap < min_gap:
                reason = "overlap" if overlap else "gap_too_short"
                out.append((prev, {"check": CADENCE_IMPOSSIBLE, "severity": SEVERITY[CADENCE_IMPOSSIBLE],
                                   "detail": {"reason": reason, "gap_sec": gap, "min_gap_sec": min_gap,
                                              "with": cur.external_id, "role": "earlier"}}))
                out.append((cur, {"check": CADENCE_IMPOSSIBLE, "severity": SEVERITY[CADENCE_IMPOSSIBLE],
                                  "detail": {"reason": reason, "gap_sec": gap, "min_gap_sec": min_gap,
                                             "with": prev.external_id, "role": "later"}}))
    return out


# ---------------------------------------------------------------------------
# Phase 5 — audio-vs-answers fabrication detector (pure, no DB)
# ---------------------------------------------------------------------------

def audio_match_check(interview, segments, rules) -> list:
    """Cross-check an audio transcript against the survey answers.

    `segments` is a list of TranscriptSegment-like objects with attributes
    `speaker`, `start_sec`, `end_sec`, `text` (all nullable). Returns at most
    one flag dict or an empty list.

    Degrades gracefully: empty segments -> [] (the no-audio case is Phase 3's
    `audio_presence` check, not this one).

    Signals — ANY one trips an `audio_mismatch` critical flag:
      - too_few_speakers:   distinct non-empty speaker count < audio_min_speakers
                            (default 2).  One speaker / silence → fabrication.
      - speech_too_short:   speech span (max end_sec - min start_sec) is below
                            audio_min_speech_ratio * interview.duration_sec
                            (default 0.4).  Silent / near-silent file vs a
                            claimed 10-minute survey → fabrication.
      - openend_not_heard:  q9_brand_word is non-empty and none of its word
                            tokens (len>=3, lowercased) appear anywhere in the
                            joined transcript text.  "Answer recorded but not
                            heard" is the classic fabrication signature.
    """
    if not segments:
        return []

    reasons = []

    # 1. Distinct speaker count.
    min_speakers = rules.get("audio_min_speakers", 2)
    speakers = {s.speaker for s in segments if s.speaker and s.speaker.strip()}
    if len(speakers) < min_speakers:
        reasons.append({
            "signal": "too_few_speakers",
            "speaker_count": len(speakers),
            "required": min_speakers,
            "speakers": sorted(speakers),
        })

    # 2. Speech span vs claimed duration.
    ratio = rules.get("audio_min_speech_ratio", 0.4)
    ends = [s.end_sec for s in segments if s.end_sec is not None]
    starts = [s.start_sec for s in segments if s.start_sec is not None]
    if starts and ends and interview.duration_sec:
        span = max(ends) - min(starts)
        required = ratio * interview.duration_sec
        if span < required:
            reasons.append({
                "signal": "speech_too_short",
                "span_sec": round(span, 2),
                "duration_sec": interview.duration_sec,
                "ratio": ratio,
                "required_span_sec": round(required, 2),
            })

    # 3. Open-end (q9) word not heard in transcript.
    q9 = (getattr(interview, "answers", None) or {}).get("q9_brand_word", "")
    if q9:
        tokens = {t.lower() for t in re.split(r"\W+", str(q9)) if len(t) >= 3}
        if tokens:
            transcript_text = " ".join(
                (s.text or "") for s in segments
            ).lower()
            if not any(tok in transcript_text for tok in tokens):
                reasons.append({
                    "signal": "openend_not_heard",
                    "q9_brand_word": q9,
                    "tokens_checked": sorted(tokens),
                })

    if not reasons:
        return []

    return [{
        "check": AUDIO_MISMATCH,
        "severity": SEVERITY[AUDIO_MISMATCH],
        "detail": {"reasons": reasons},
    }]


DETECTORS = (
    detect_speeder, detect_too_long, detect_straightlining, detect_gps_out_of_area,
    detect_audio_presence, detect_eligibility, detect_gps_identical,
    detect_duplicate_openend, detect_cadence,
)


def run_all_detectors(interviews, rules):
    """Run every detector. Returns list[(interview, flag)] deduped per
    (interview, check) — so an interview hit by two cadence transitions still
    yields a single cadence flag."""
    result = []
    seen = set()
    for detector in DETECTORS:
        for iv, flag in detector(interviews, rules):
            key = (id(iv), flag["check"])
            if key in seen:
                continue
            seen.add(key)
            result.append((iv, flag))
    return result


def check_status(interviews, rules) -> list[dict]:
    """For every batch check: did it run, on how many interviews, and if not, why.

    A check that could not run must never read as "no problems found", so the
    dashboard and the audit report both show this next to the flags.
    `needs_setup` = a rule is missing (fixable in QC setup), as opposed to the
    data not containing what the check needs.
    """
    def count(usable) -> int:
        return sum(1 for iv in interviews if usable(iv))

    def answered(block):
        return lambda iv: all(_ans(iv, k) is not None for k in block)

    rating = rules.get("straightlining_block") or []
    duplicate = rules.get("duplicate_block") or []
    quota = eligibility_rule(rules)
    timed = count(lambda iv: iv.duration_sec is not None)

    # (check, rule is set, interviews it can judge, reason if unset, reason if no usable data)
    rows = [
        (SPEEDER, rules.get("speeder_below"), timed,
         "no minimum duration set", "no interview duration in the data"),
        (TOO_LONG, rules.get("too_long_above"), timed,
         "no maximum duration set", "no interview duration in the data"),
        (STRAIGHTLINING, rating, count(answered(rating)),
         "no rating questions chosen", "no interview answered all the chosen rating questions"),
        (GPS_OUT_OF_AREA, rules.get("gps_bbox"), count(coord_key),
         "no sampling area set", "no GPS in the data"),
        (AUDIO_PRESENCE, True, len(interviews) if any(_has_audio(iv) for iv in interviews) else 0,
         "", "no interview in this batch has a recording linked"),
        (ELIGIBILITY, quota, count(answered([quota[0]])) if quota else 0,
         "no screening question set", "the screening question has no answers in the data"),
        (GPS_IDENTICAL, True, count(lambda iv: iv.interviewer_id and coord_key(iv)),
         "", "no interview has both an interviewer and GPS"),
        (DUPLICATE_OPENEND, duplicate,
         count(lambda iv: iv.interviewer_id and answered(duplicate)(iv)),
         "no questions chosen to compare", "no interview answered all the chosen questions"),
        (CADENCE_IMPOSSIBLE, True,
         count(lambda iv: iv.interviewer_id and iv.started_at and iv.ended_at),
         "", "no interview has an interviewer, a start and an end time"),
    ]
    out = []
    for check, is_set, evaluated, unset_reason, no_data_reason in rows:
        ran = bool(is_set) and evaluated > 0
        out.append({
            "check": check, "ran": ran, "evaluated": evaluated if ran else 0,
            "total": len(interviews), "needs_setup": not is_set,
            "reason": None if ran else (no_data_reason if is_set else unset_reason),
        })
    return out


def score(flags) -> tuple[str, float]:
    """Map an interview's flags to (qc_status, qc_score in 0..1).

    No flags -> pass (1.0). Any critical flag -> reject. Otherwise (warn only)
    -> flag. qc_score = max(0, 1 - sum of severity penalties).
    """
    if not flags:
        return "pass", 1.0
    penalty = sum(_PENALTY.get(f["severity"], 0.0) for f in flags)
    qc_score = max(0.0, round(1.0 - penalty, 3))
    if any(f["severity"] == CRITICAL for f in flags):
        return "reject", qc_score
    return "flag", qc_score


def compute_interviewer_scores(interviews, checks_by_iv_id) -> list[dict]:
    """Per-interviewer aggregates for anomaly ranking (pure, no DB).

    `checks_by_iv_id` maps interview.id -> set of active check names. Returns a
    list of dicts (one per interviewer) with n_interviews, avg_duration_sec,
    flag_rate and anomaly_score. See the weights above for the formula.
    Interviews without an interviewer belong to nobody and are not scored.
    """
    out = []
    for interviewer, group in _by_interviewer(interviews).items():
        n = len(group)
        durations = [iv.duration_sec for iv in group if iv.duration_sec is not None]
        avg_duration = round(sum(durations) / len(durations), 1) if durations else None

        n_flagged = n_fab = n_speeder = 0
        for iv in group:
            checks = checks_by_iv_id.get(iv.id, set())
            if checks:
                n_flagged += 1
            if checks & FABRICATION_CHECKS:
                n_fab += 1
            if SPEEDER in checks:
                n_speeder += 1

        flag_rate = n_flagged / n if n else 0.0
        fab_ratio = n_fab / n if n else 0.0
        speeder_ratio = n_speeder / n if n else 0.0
        anomaly = (_ANOMALY_W_FABRICATION * fab_ratio
                   + _ANOMALY_W_SPEEDER * speeder_ratio
                   + _ANOMALY_W_FLAG_RATE * flag_rate)

        out.append({
            "interviewer_id": interviewer,
            "n_interviews": n,
            "avg_duration_sec": avg_duration,
            "flag_rate": round(flag_rate, 4),
            "anomaly_score": round(min(1.0, anomaly), 4),
        })
    return out


def build_report(interviews, checks_by_iv_id) -> dict:
    """Read-only QC report computed from stored statuses + active flags.

    Separates fraud (fabrication flags) from eligibility (a screen-out). Axes:
      approved       = qc_status == pass
      fraud_rejected = has any fabrication flag
      ineligible     = has any eligibility flag
      needs_review   = qc_status == flag (warn-only)
    Plus per-check breakdown, per-interviewer summary, and an approved/rejected
    trend bucketed by the hour the interview started.
    """
    approved = fraud_rejected = ineligible = needs_review = 0
    by_check = {}
    trend = {}  # hour -> {"approved": n, "rejected": n}

    for iv in interviews:
        checks = checks_by_iv_id.get(iv.id, set())
        for c in checks:
            by_check[c] = by_check.get(c, 0) + 1

        if iv.qc_status == "pass":
            approved += 1
        elif iv.qc_status == "flag":
            needs_review += 1
        if checks & FABRICATION_CHECKS:
            fraud_rejected += 1
        if ELIGIBILITY in checks:
            ineligible += 1

        if iv.started_at is not None:
            bucket = iv.started_at.strftime("%Y-%m-%dT%H:00")
            row = trend.setdefault(bucket, {"approved": 0, "rejected": 0})
            if iv.qc_status == "pass":
                row["approved"] += 1
            elif iv.qc_status == "reject":
                row["rejected"] += 1

    interviewers = compute_interviewer_scores(interviews, checks_by_iv_id)
    interviewers.sort(key=lambda s: s["anomaly_score"], reverse=True)

    return {
        "interviews_total": len(interviews),
        "approved": approved,
        "fraud_rejected": fraud_rejected,
        "ineligible": ineligible,
        "needs_review": needs_review,
        "by_check": by_check,
        "interviewers": interviewers,
        "trend": [{"time": k, **v} for k, v in sorted(trend.items())],
    }
