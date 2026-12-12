#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class Evidence(BaseModelMixin, Base):
    """Вещественное доказательство / изъятый предмет (ст. 81–82 УПК РФ) с привязкой к месту хранения."""

    __tablename__ = "evidence"

    case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)
    material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)
    item_name = Column(String(250), nullable=False)
    individual_features = Column(Text, nullable=True)
    storage_category = Column(String(40), default="in_case", nullable=False)
    storage_location_detail = Column(String(250), nullable=True)
    status = Column(String(30), default="attached", nullable=False)

    case = relationship("CriminalCase", back_populates="evidence")
    material = relationship("InspectionMaterial", back_populates="evidence")
