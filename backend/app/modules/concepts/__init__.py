"""Concept testing (qualitative): how each participant reacted to each concept shown in
interviews/FGDs, with verbatim evidence.

router.py (View) -> service.py + schemas.py (ViewModel) -> repository.py, runner.py, engine.py (Model).
Same rules as the analysis grid: the model only picks turn ids, quotes are read back from the
transcript; without an LLM key an honest extractive mode matches concept names/aliases.
Stored in the existing `concept_tests` table (qual_config / qual_results JSON columns); the
legacy quantitative endpoints (/api/v1/quant/...) are untouched.
"""
