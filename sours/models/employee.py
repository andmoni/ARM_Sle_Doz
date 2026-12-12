#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class Employee(BaseModelMixin, Base):
    """Карточка сотрудника с привязкой к подразделению, надзирающей прокуратуре и суду."""

    __tablename__ = "employees"

    last_name = Column(String(100), nullable=False)
    first_name = Column(String(100), nullable=False)
    middle_name = Column(String(100), nullable=True)
    rank = Column(String(100), nullable=True)
    position = Column(String(150), nullable=False)
    department_id = Column(String(36), ForeignKey("departments.id"), nullable=True)
    is_head = Column(Boolean, default=False, nullable=False)
    can_approve = Column(Boolean, default=False, nullable=False)

    prosecutor_department_id = Column(String(36), ForeignKey("departments.id"), nullable=True)
    prosecutor_fio = Column(String(150), nullable=True)
    court_department_id = Column(String(36), ForeignKey("departments.id"), nullable=True)
    court_head_fio = Column(String(150), nullable=True)

    department = relationship("Department", foreign_keys=[department_id])
    prosecutor_department = relationship("Department", foreign_keys=[prosecutor_department_id])
    court_department = relationship("Department", foreign_keys=[court_department_id])

    @property
    def full_name(self) -> str:
        """Возвращает полное ФИО сотрудника."""
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)
