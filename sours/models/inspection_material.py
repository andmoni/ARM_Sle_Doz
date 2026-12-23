#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Integer, Date, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin
from sours.services.uk_jurisdiction_service import UkJurisdictionService

class InspectionMaterial(BaseModelMixin, Base):
    """Материал проверки сообщения о преступлении (КУСП, ст. 144–148 УПК РФ)."""

    __tablename__ = "inspection_materials"

    kusp_number = Column(String(80), nullable=False)
    kusp_datetime = Column(DateTime, nullable=False)
    check_grounds = Column(String(200), nullable=True)
    applicant = Column(String(250), nullable=True)
    crime_place = Column(String(250), nullable=True)
    crime_datetime = Column(DateTime, nullable=True)
    uk_code = Column(Integer, nullable=True)
    uk_points = Column(String(60), nullable=True)
    crime_severity = Column(String(30), nullable=True)
    statute_of_limitations_date = Column(Date, nullable=True)
    summary = Column(Text, nullable=True)

    assignee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    status = Column(String(30), default="in_check", nullable=False)
    check_deadline = Column(Date, nullable=True)
    initiated_case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    crime_end_datetime = Column(DateTime, nullable=True)
    service_unit = Column(String(200), nullable=True)
    checker_employee_info = Column(String(300), nullable=True)

    assignee = relationship("Employee")
    participants = relationship("Participant", back_populates="material")
    inspections = relationship("Inspection", back_populates="material")
    examinations = relationship("Examination", back_populates="material")
    evidence = relationship("Evidence", back_populates="material")
    decisions = relationship("MaterialDecision", back_populates="material")

    @property
    def uk_qualification(self) -> str:
        """Возвращает форматированную предварительную квалификацию по УК РФ."""
        if not self.uk_code:
            return "—"
        return UkJurisdictionService.format_qualification(self.uk_code, self.uk_points)
