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

class Examination(BaseModelMixin, Base):
    """Судебная экспертиза (ст. 195–207 УПК РФ) или ведомственный запрос с плановым сроком ответа."""

    __tablename__ = "examinations"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    request_type = Column(String(30), default="examination", nullable=False)
    exam_type = Column(String(200), nullable=False)
    institution = Column(String(250), nullable=True)
    appointment_date = Column(Date, nullable=True)
    expected_date = Column(Date, nullable=True)
    status = Column(String(30), default="appointed", nullable=False)
    conclusion_number = Column(String(80), nullable=True)
    conclusion_date = Column(Date, nullable=True)
    conclusions_summary = Column(Text, nullable=True)

    case = relationship("CriminalCase", back_populates="examinations")
    material = relationship("InspectionMaterial", back_populates="examinations")
