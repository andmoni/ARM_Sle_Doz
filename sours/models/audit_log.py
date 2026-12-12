#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, ForeignKey
from sours.models.base import Base, BaseModelMixin

class AuditLog(BaseModelMixin, Base):
    """Запись сквозного журнала аудита информационной безопасности."""

    __tablename__ = "audit_logs"

    entity_name = Column(String(80), nullable=False)
    entity_id = Column(String(36), nullable=False)
    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    action_type = Column(String(40), nullable=False)
    changed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    changed_by_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    changed_by_snapshot = Column(String(300), nullable=True)
    changes_diff = Column(Text, nullable=True)
