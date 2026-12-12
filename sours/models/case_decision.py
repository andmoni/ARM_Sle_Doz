#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Integer, Date, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class CaseDecision(BaseModelMixin, Base):
    """Процессуальное решение по уголовному делу (продление, приостановление, возобновление, соединение)."""

    __tablename__ = "case_decisions"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=False)
    decision_type = Column(String(40), nullable=False)
    decision_date = Column(Date, nullable=False)
    grounds_article = Column(String(120), nullable=True)
    suspension_clause = Column(String(20), nullable=True)
    total_months = Column(Integer, nullable=True)
    extra_days = Column(Integer, nullable=True)
    new_deadline_date = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)

    case = relationship("CriminalCase", back_populates="decisions")
