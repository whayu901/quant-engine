"""Fieldwork QC / Verifier module.

Layers (MVVM for an API):
- models.py, repository.py, engine.py  -> Model     (data, queries, pure QC rules)
- service.py, schemas.py               -> ViewModel (business operations, DTOs)
- router.py                            -> View      (thin HTTP)
importer.py / sources.py feed interview rows in (file upload / integrations).
"""
