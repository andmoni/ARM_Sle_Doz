#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 20.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Date, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class CaseGroupMember(BaseModelMixin, Base):
    """Модель участника следственной группы (ст. 163 УПК РФ) или группы дознавателей (ст. 223.2 УПК РФ)."""

    __tablename__ = "case_group_members"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=False, index=True)
    employee_id = Column(String(36), ForeignKey("employees.id"), nullable=False, index=True)
    is_leader = Column(Boolean, default=False, nullable=False)
    included_date = Column(Date, nullable=True)

    criminal_case = relationship("CriminalCase", back_populates="group_members")
    employee = relationship("Employee", foreign_keys=[employee_id])
