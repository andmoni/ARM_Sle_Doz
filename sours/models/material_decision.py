#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Date, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class MaterialDecision(BaseModelMixin, Base):
    """Процессуальное решение по материалу проверки КУСП (продление 10/30 сут., отказ, отмена отказа, ВУД)."""

    __tablename__ = "material_decisions"

    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=False)
    decision_type = Column(String(40), nullable=False)
    decision_date = Column(Date, nullable=False)
    grounds_article = Column(String(120), nullable=True)
    authorized_by_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    new_deadline_date = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)

    material = relationship("InspectionMaterial", back_populates="decisions")
    authorized_by = relationship("Employee")
