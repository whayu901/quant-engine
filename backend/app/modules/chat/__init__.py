"""Project chat (thought partner) over a project's interviews.

router.py (View) -> service.py + schemas.py (ViewModel) -> repository.py + engine.py (Model).
No embeddings: the whole project corpus goes to Claude in a cached system block, answers
cite turn ids ([1], [2]…), quotes are read back from transcripts. Extractive fallback when
no API key. The older /api/v1/chat/* router (embeddings + retired model) is not used by the UI.
"""
