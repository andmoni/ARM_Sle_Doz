#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class Inspection(BaseModelMixin, Base):
    """Протокол следственного осмотра (ст. 176–178 УПК РФ) по УД или материалу КУСП."""

    __tablename__ = "inspections"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    inspection_type = Column(String(150), nullable=False)
    inspection_datetime = Column(DateTime, nullable=False)
    location = Column(String(300), nullable=False)
    attestors = Column(String(300), nullable=True)
    specialist = Column(String(200), nullable=True)
    summary = Column(Text, nullable=True)

    case = relationship("CriminalCase", back_populates="inspections")
    material = relationship("InspectionMaterial", back_populates="inspections")
