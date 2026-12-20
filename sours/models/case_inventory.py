#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 15.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Integer, Date, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class CaseInventory(BaseModelMixin, Base):
    """Запись внутренней описи томов уголовного дела или материала досудебной проверки КУСП."""

    __tablename__ = "case_inventory"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    volume_number = Column(Integer, default=1, nullable=False)
    order_number = Column(Integer, default=1, nullable=False)
    force_new_volume = Column(Boolean, default=False, nullable=False)
    document_title = Column(String(350), nullable=False)
    document_date = Column(Date, nullable=True)
    chronometry_time = Column(String(20), nullable=True)
    pages_count = Column(Integer, default=1, nullable=False)
    page_start = Column(Integer, default=1, nullable=False)
    page_end = Column(Integer, default=1, nullable=False)
    participant_id = Column(String(36), ForeignKey("participants.id"), nullable=True)
    evidence_text = Column(Text, nullable=True)
    reference_text = Column(Text, nullable=True)

    case = relationship("CriminalCase", back_populates="inventory_items")
    material = relationship("InspectionMaterial")
    participant = relationship("Participant")
