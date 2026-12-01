"""CAPI import adapters for Fieldwork QC (Phase Q).

Turns the exports of Kadence's data-collection tools (SurveyToGo today, k-oins
later, anything else via a custom mapping) into the *canonical interview record*
that ``importer.parse_rows`` produces, so the QC detectors stay untouched.

- ``transforms``  pure cell parsers (dates, durations, GPS)
- ``mapping``     apply a mapping to raw rows -> canonical rows + problems
- ``profiles``    built-in profiles (surveytogo, qual_engine_csv, generic) + detection
- ``dooblo``      SurveyToGo/Dooblo API client (UNVERIFIED until API access)
- ``models`` / ``repository`` / ``service`` / ``schemas``  saved mapping profiles + HTTP DTOs
"""
