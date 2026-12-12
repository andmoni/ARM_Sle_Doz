#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class Department(BaseModelMixin, Base):
    """Справочник следственных органов, органов дознания, прокуратуры и судов."""

    __tablename__ = "departments"

    name = Column(String(300), nullable=False)
    short_name = Column(String(150), nullable=False)
    agency_type = Column(String(40), nullable=False, default="ovd_investigation")
    parent_department_id = Column(String(36), ForeignKey("departments.id"), nullable=True)
    address = Column(String(300), nullable=True)

    parent_department = relationship("Department", remote_side="Department.id")
