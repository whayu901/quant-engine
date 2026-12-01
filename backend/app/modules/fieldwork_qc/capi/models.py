"""Saved CAPI mapping profiles (per org).

A profile is the mapping JSON from ``capi/mapping.py`` plus a name, so the next
export from the same tool (e.g. k-oins) imports in one click.
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String, UniqueConstraint

from ....database import Base
from ....models import _uid


class FieldworkImportProfile(Base):
    __tablename__ = "fieldwork_import_profiles"
    __table_args__ = (
        UniqueConstraint("org_id", "name", name="uq_fw_import_profiles_org_name"),
    )

    id = Column(String(32), primary_key=True, default=_uid)
    org_id = Column(String(32), ForeignKey("orgs.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    source_tool = Column(String(64), nullable=True)      # surveytogo | koins | other
    mapping = Column(JSON, nullable=False)
    created_by = Column(String(32), nullable=True)       # users.id (soft ref)
    created_at = Column(DateTime, default=datetime.utcnow)
