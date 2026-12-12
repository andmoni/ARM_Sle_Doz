#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Date, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class Participant(BaseModelMixin, Base):
    """Участник уголовного процесса или досудебной проверки (КУСП) с анкетой и мерой пресечения."""

    __tablename__ = "participants"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    role_type = Column(String(30), nullable=False)
    is_legal_entity = Column(Boolean, default=False, nullable=False)
    full_name = Column(String(250), nullable=False)
    gender = Column(String(5), default="M", nullable=False)
    birth_date = Column(Date, nullable=True)
    birth_place = Column(String(250), nullable=True)
    citizenship = Column(String(120), nullable=True)
    registration_address = Column(String(300), nullable=True)
    actual_address = Column(String(300), nullable=True)
    mobile_phones = Column(String(150), nullable=True)
    identity_document = Column(String(250), nullable=True)
    workplace = Column(String(250), nullable=True)
    criminal_record = Column(Text, nullable=True)
    preventive_measure = Column(String(150), nullable=True)
    measure_deadline = Column(Date, nullable=True)

    case = relationship("CriminalCase", back_populates="participants")
    material = relationship("InspectionMaterial", back_populates="participants")

    @property
    def priority_address(self) -> str:
        """Возвращает фактический адрес проживания или адрес регистрации при его отсутствии."""
        return self.actual_address or self.registration_address or "—"
