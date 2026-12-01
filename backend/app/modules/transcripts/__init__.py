"""Transcripts module: recordings + text transcripts in, segments + speaker roles out.

router.py (View) -> service.py + schemas.py (ViewModel) -> repository.py + dialogue.py (Model).
Transcript / TranscriptSegment / MediaAsset are shared entities in app/models.py; the ASR
job is `transcribe_media` in app/tasks.py (providers in app/transcription.py).
"""
