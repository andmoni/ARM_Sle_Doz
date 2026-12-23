#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 21.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from sqlalchemy import Column, String, Date, DateTime, Boolean, Float, Text, ForeignKey
from sqlalchemy.orm import relationship
from sours.models.base import Base, BaseModelMixin

class CriminalCase(BaseModelMixin, Base):
    """Основная модель уголовного дела с учётом сроков, ущерба, ареста имущества и возмещённого вреда."""

    __tablename__ = "criminal_cases"

    case_number = Column(String(80), unique=True, nullable=False)
    initiation_datetime = Column(DateTime, nullable=False)
    initiation_place = Column(String(200), nullable=False)
    initiator_employee_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    initiator_snapshot = Column(String(300), nullable=True)
    initiation_grounds = Column(String(250), nullable=True)
    short_summary = Column(String(500), nullable=False)
    full_plot = Column(Text, nullable=True)

    lead_investigator_id = Column(String(36), ForeignKey("employees.id"), nullable=True)
    investigation_form = Column(String(40), nullable=False, default="preliminary_investigation")
    is_urgent_157 = Column(Boolean, default=False, nullable=False)
    status = Column(String(40), nullable=False, default="in_progress")
    current_deadline = Column(Date, nullable=True)
    parent_case_id = Column(String(36), ForeignKey("criminal_cases.id"), nullable=True)

    # Показатели материального ущерба и обеспечительных мер (руб.)
    damage_amount = Column(Float, default=0.0, nullable=False)
    suspended_operations_amount = Column(Float, default=0.0, nullable=False)
    seized_property_amount = Column(Float, default=0.0, nullable=False)
    compensated_damage_amount = Column(Float, default=0.0, nullable=False)

    # Новые реквизиты возбуждения дела («где?», «в отношении кого?») и связь с материалом КУСП
    initiated_in_division = Column(String(400), nullable=True)
    suspected_person_text = Column(String(300), nullable=True)
    source_material_id = Column(String(36), ForeignKey("inspection_materials.id"), nullable=True)

    initiator_employee = relationship("Employee", foreign_keys=[initiator_employee_id])
    lead_investigator = relationship("Employee", foreign_keys=[lead_investigator_id])
    parent_case = relationship("CriminalCase", remote_side="CriminalCase.id", backref="joined_cases")
    group_members = relationship("CaseGroupMember", back_populates="criminal_case", cascade="all, delete-orphan")
    group_members = relationship("CaseGroup", cascade="all, delete-orphan")
    episodes = relationship("CrimeEpisode", back_populates="case")
    decisions = relationship("CaseDecision", back_populates="case")
    participants = relationship("Participant", back_populates="case")
    inspections = relationship("Inspection", back_populates="case")
    examinations = relationship("Examination", back_populates="case")
    evidence = relationship("Evidence", back_populates="case")
    inventory_items = relationship("CaseInventory", back_populates="case")
    work_plans = relationship("WorkPlan", back_populates="case")
    instructions = relationship("SupervisorInstruction", back_populates="case")
