#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 10.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Date, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class SupervisorInstruction(BaseModelMixin, Base):
    """Указание руководителя СО/ОД или прокурора по уголовному делу или материалу КУСП."""

    __tablename__ = "supervisor_instructions"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    author_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    assignee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    instruction_text = Column(Text, nullable=False)
    due_date = Column(Date, nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)
    work_plan_id = Column(String(36), ForeignKey("work_plans.id"), nullable=True)

    case = relationship("CriminalCase", back_populates="instructions")
    author = relationship("Employee", foreign_keys=[author_id])
    assignee = relationship("Employee", foreign_keys=[assignee_id])
