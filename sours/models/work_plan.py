#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class WorkPlan(BaseModelMixin, Base):
    """Пункт плана расследования по уголовному делу и карточка ежедневного планировщика (06:00–22:00)."""

    __tablename__ = "work_plans"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=False)
    action_title = Column(String(350), nullable=False)
    scheduled_datetime = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, default=60, nullable=False)
    assignee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    participant_id = Column(String(36), ForeignKey("participants.id"), nullable=True)
    room_number = Column(String(40), nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)

    case = relationship("CriminalCase", back_populates="work_plans")
    assignee = relationship("Employee")
    participant = relationship("Participant")
