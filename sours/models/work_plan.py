#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 12.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class WorkPlan(BaseModelMixin, Base):
    """Пункт плана расследования по УД, проверки по КУСП или служебной задачи планировщика (06:00–22:00)."""

    __tablename__ = "work_plans"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    action_title = Column(String(350), nullable=False)
    scheduled_datetime = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, default=60, nullable=False)
    assignee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    participant_id = Column(String(36), ForeignKey("participants.id"), nullable=True)
    room_number = Column(String(40), nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)

    case = relationship("CriminalCase", back_populates="work_plans")
    material = relationship("InspectionMaterial")
    assignee = relationship("Employee")
    participant = relationship("Participant")
