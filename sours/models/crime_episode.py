#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Integer, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin
from sours.services.uk_jurisdiction_service import UkJurisdictionService

class CrimeEpisode(BaseModelMixin, Base):
    """Эпизод преступной деятельности с 7-значным кодом квалификации (СССССЧЧ) и сроком давности."""

    __tablename__ = "crime_episodes"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=False)
    kusp_number = Column(String(80), nullable=False)
    kusp_date = Column(Date, nullable=True)
    applicant = Column(String(250), nullable=True)
    crime_place = Column(String(250), nullable=True)
    crime_start_datetime = Column(DateTime, nullable=True)
    uk_code = Column(Integer, nullable=False, default=1580010)
    uk_points = Column(String(60), nullable=True)
    crime_severity = Column(String(30), nullable=True)
    statute_of_limitations_date = Column(Date, nullable=True)

    case = relationship("CriminalCase", back_populates="episodes")

    @property
    def uk_qualification(self) -> str:
        """Формирует строковое представление квалификации (например, 'п. «в» ч. 2 ст. 158 УК РФ')."""
        return UkJurisdictionService.format_qualification(self.uk_code, self.uk_points)
