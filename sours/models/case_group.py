#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class CaseGroup(BaseModelMixin, Base):
    """Состав следственной группы / группы дознавателей (ст. 163, 223.2 УПК РФ)."""

    __tablename__ = "case_groups"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=False)
    employee_id = Column(String(36), ForeignKey("employees.id"), nullable=False)
    is_leader = Column(Boolean, default=False, nullable=False)

    employee = relationship("Employee")
