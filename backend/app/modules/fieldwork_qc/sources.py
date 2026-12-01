"""Pluggable fieldwork import source providers.

Returns raw row dicts in the same shape as ``_rows_from_bytes`` produces:
csv.DictReader-style, keys = CSV column names, values = strings (or the native
cell value for XLSX — the normalisation step in ``parse_rows`` handles both).

Interface::

    def fetch_interviews(integration, batch) -> list[dict]

Dispatches on ``integration.kind`` via the ``_SOURCES`` registry, mirroring
the transcription provider pattern in ``transcription.py``.
"""

from __future__ import annotations

import pathlib


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fixture_path() -> pathlib.Path:
    """Resolve the sample CSV fixture relative to this source file.

    Layout:
        backend/app/modules/fieldwork_qc/sources.py   <- __file__
        backend/tests/fixtures/            <- target directory
    """
    return (
        pathlib.Path(__file__).resolve().parents[3]
        / "tests"
        / "fixtures"
        / "fieldwork_qc_sample.csv"
    )


# Synthetic fallback used when the fixture file is absent (e.g. prod deploys
# that exclude the tests/ tree).  Rows use the canonical CSV column names so
# ``parse_rows`` normalises them identically to a real CSV.
_SYNTHETIC_FALLBACK: list[dict] = [
    {
        "external_id": "SYNTH-001",
        "interviewer_id": "INT-MOCK-1",
        "respondent_ref": "resp-synth-1",
        "started_at": "2026-06-24T09:00:00",
        "ended_at": "2026-06-24T09:08:00",
        "duration_sec": "480",
        "gps_lat": "-6.2",
        "gps_lng": "106.8",
        "audio_ref": "",
        "q1_age": "25-34",
        "q2_gender": "M",
        "q3_brand_quality": "4",
        "q4_value": "3",
        "q5_trust": "4",
        "q6_innovation": "3",
        "q7_service": "4",
        "q8_recommend": "4",
        "q9_brand_word": "bagus",
        "q10_nps": "8",
    },
    {
        "external_id": "SYNTH-002",
        "interviewer_id": "INT-MOCK-1",
        "respondent_ref": "resp-synth-2",
        "started_at": "2026-06-24T09:15:00",
        "ended_at": "2026-06-24T09:22:00",
        "duration_sec": "420",
        "gps_lat": "-6.21",
        "gps_lng": "106.81",
        "audio_ref": "aud/mock-002.wav",
        "q1_age": "18-24",
        "q2_gender": "F",
        "q3_brand_quality": "3",
        "q4_value": "4",
        "q5_trust": "3",
        "q6_innovation": "4",
        "q7_service": "3",
        "q8_recommend": "3",
        "q9_brand_word": "terjangkau",
        "q10_nps": "7",
    },
    {
        "external_id": "SYNTH-003",
        "interviewer_id": "INT-MOCK-2",
        "respondent_ref": "resp-synth-3",
        "started_at": "2026-06-24T10:00:00",
        "ended_at": "2026-06-24T10:09:00",
        "duration_sec": "540",
        "gps_lat": "-6.3",
        "gps_lng": "106.9",
        "audio_ref": "aud/mock-003.wav",
        "q1_age": "35-44",
        "q2_gender": "M",
        "q3_brand_quality": "5",
        "q4_value": "5",
        "q5_trust": "5",
        "q6_innovation": "5",
        "q7_service": "5",
        "q8_recommend": "5",
        "q9_brand_word": "terpercaya",
        "q10_nps": "9",
    },
]


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

def _mock(integration, batch) -> list[dict]:
    """Offline dev/test provider.

    Reads the canonical 52-row sample CSV from tests/fixtures/ and returns its
    raw rows via ``importer._rows_from_bytes``.  Falls back to a small
    hardcoded synthetic list when the fixture file is absent so this provider
    never crashes in a prod deploy without the tests/ tree.
    """
    from . import importer

    fixture = _fixture_path()
    if fixture.is_file():
        content = fixture.read_bytes()
        return importer._rows_from_bytes(content, "fieldwork_qc_sample.csv")
    # Fixture absent — return the synthetic fallback (copy, not the module-level list).
    return list(_SYNTHETIC_FALLBACK)


def _surveytogo(integration, batch) -> list[dict]:
    """SurveyToGo / Dooblo live fetch (UNVERIFIED until Kadence grants API access).

    Validates credentials first (clear ValueError, recorded as job.error), then pulls the
    survey's interviews through ``capi.dooblo.DoobloClient`` and maps them with the
    ``surveytogo`` profile into canonical-key rows that ``parse_rows`` normalises like
    any other source. ``integration.config`` keys: ``api_token`` (or ``username`` +
    ``password``), ``project_id`` (the survey id), optional ``base_url``, ``since`` (ISO date).
    """
    from datetime import datetime

    from .capi import dooblo, mapping as capi_mapping, profiles as capi_profiles

    config: dict = integration.config or {}
    api_token = (config.get("api_token") or "").strip()
    username, password = config.get("username"), config.get("password")
    survey_id = str(config.get("survey_id") or config.get("project_id") or "").strip()

    if not (api_token or (username and password)) or not survey_id:
        raise ValueError(
            "configure SurveyToGo credentials (api_token, project_id)"
            " in the integration config"
        )

    since = None
    if config.get("since"):
        try:
            since = datetime.fromisoformat(str(config["since"]))
        except ValueError:
            raise ValueError("integration config 'since' must be an ISO date, e.g. 2026-12-01")

    client = dooblo.DoobloClient(dooblo.make_transport(), base_url=config.get("base_url"),
                                 api_token=api_token or None, username=username, password=password)
    raw = client.fetch_interviews(survey_id, since)
    mapping = capi_profiles.BUILTINS["surveytogo"]["mapping"]
    headers = list(dict.fromkeys(k for r in raw for k in r))
    canonical, _skipped, _problems = capi_mapping.apply_mapping(mapping, raw, headers)
    return capi_mapping.flatten_for_parse_rows(canonical)


# ---------------------------------------------------------------------------
# Registry + public dispatcher
# ---------------------------------------------------------------------------

_SOURCES: dict = {
    "mock": _mock,
    "surveytogo": _surveytogo,
    "dooblo": _surveytogo,  # Dooblo is the underlying platform SurveyToGo runs on
}


def fetch_interviews(integration, batch) -> list[dict]:
    """Dispatch to the registered source provider for ``integration.kind``.

    Returns a list of raw row dicts in csv.DictReader shape (string keys, string
    or native cell values) — exactly what ``importer._rows_from_bytes``
    returns for a CSV file.

    Raises:
        ValueError: if no provider is registered for ``integration.kind``.
        ValueError: if a provider finds its credentials missing or invalid.
    """
    kind = (integration.kind or "").lower()
    provider = _SOURCES.get(kind)
    if provider is None:
        raise ValueError(
            f"No fieldwork import source for integration kind '{integration.kind}'"
        )
    return provider(integration, batch)
