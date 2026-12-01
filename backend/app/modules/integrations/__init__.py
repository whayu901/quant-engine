"""Integrations module — import Google Meet / Zoom recordings into a project (Phase 1b).

Layers (MVVM for an API):
- models.py, repository.py        -> Model     (per-user OAuth connections, encrypted tokens)
- service.py, schemas.py          -> ViewModel (connect, list recordings, import as interview)
- router.py                       -> View      (thin HTTP)
- providers/                      -> adapters behind the `RecordingProvider` interface
                                     (Google Meet, Zoom; a Recall.ai bot can be added later)
- tasks.py                        -> Celery task that downloads a recording, then queues ASR
"""
