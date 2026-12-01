"""Analysis module: analysis grids (participants x research questions) and the
question-by-question content analysis built from them.

router.py (View) -> service.py + schemas.py (ViewModel) -> repository.py, runner.py,
engine.py (Model). Every answer cites transcript turns; quotes are read back from the
transcript, never generated. Without ANTHROPIC_API_KEY the engine runs in an honest
extractive mode. Replaces the mock-only grid in app/analysis_grid.py for the UI.
"""
