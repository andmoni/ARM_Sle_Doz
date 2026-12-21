#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 20.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Text, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class Department(BaseModelMixin, Base):
    """Модель органа или подразделения в иерархии подчинения с настройками углового штампа."""

    __tablename__ = "departments"

    name = Column(String(300), nullable=False)
    short_name = Column(String(120), nullable=True)
    agency_type = Column(String(50), default="ovd_investigation", nullable=False)
    region_name = Column(String(120), nullable=True)
    is_root_system = Column(Boolean, default=False, nullable=False)

    # Контактные и служебные реквизиты подразделения
    postal_address = Column(String(350), nullable=True)
    website = Column(String(200), nullable=True)
    email = Column(String(150), nullable=True)
    phone = Column(String(150), nullable=True)
    extra_info = Column(Text, nullable=True)

    # Настройки углового штампа (ГОСТ Р 7.0.97-2016)
    has_corner_stamp = Column(Boolean, default=False, nullable=False)
    heraldic_image_path = Column(String(350), nullable=True)
    stamp_show_short_name = Column(Boolean, default=True, nullable=False)
    stamp_show_subdivision = Column(Boolean, default=False, nullable=False)
    stamp_show_website = Column(Boolean, default=True, nullable=False)
    stamp_show_email = Column(Boolean, default=True, nullable=False)
    stamp_show_phone = Column(Boolean, default=True, nullable=False)

    # Иерархия подчинения и привязки к руководителю, прокуратуре и суду
    parent_id = Column(String(36), ForeignKey("departments.id"), nullable=True)
    chief_employee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    prosecutor_dept_id = Column(String(36), ForeignKey("departments.id"), nullable=True)
    court_dept_id = Column(String(36), ForeignKey("departments.id"), nullable=True)

    parent = relationship("Department", remote_side="Department.id", foreign_keys=[parent_id], backref="children")
    chief_employee = relationship("Employee", foreign_keys=[chief_employee_id])
    prosecutor_dept = relationship("Department", remote_side="Department.id", foreign_keys=[prosecutor_dept_id])
    court_dept = relationship("Department", remote_side="Department.id", foreign_keys=[court_dept_id])
