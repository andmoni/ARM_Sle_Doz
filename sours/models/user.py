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

class User(BaseModelMixin, Base):
    """Учётная запись пользователя с ролевой моделью доступа (investigator, inquirer, chief, admin)."""

    __tablename__ = "users"

    login = Column(String(80), unique=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(30), nullable=False, default="investigator")
    is_active = Column(Boolean, default=False, nullable=False)
    employee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)

    employee = relationship("Employee")
