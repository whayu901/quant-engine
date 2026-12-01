"""Clips module: short clips cut from interview recordings, assembled into highlight reels.

router.py (View) -> service.py + schemas.py (ViewModel) -> repository.py + media.py (Model).
Entities Clip / Reel / ReelItem live in app/models_phase5.py (re-exported by models.py here).
The reel render job is `render_reel` in app/tasks.py.
"""
