#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 11.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

from datetime import date, timedelta
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.models.participant import Participant
from sours.models.inspection import Inspection
from sours.models.examination import Examination
from sours.models.evidence import Evidence
from sours.models.criminal_case import CriminalCase
from sours.services.deadline_calculator import DeadlineCalculator

STORAGE_CATEGORY_LABELS = {
    "in_case": "Приобщено к материалам уголовного дела",
    "khvd": "Камера хранения вещественных доказательств (КХВД)",
    "parking": "Специализированная стоянка автотранспорта",
    "bank_deposit": "Финансовое / кредитное учреждение (депозит)",
    "owner_custody": "Передано на ответственное хранение владельцу",
    "other": "Иное место хранения",
}

class ParticipantAndEvidenceService:
    """Сервис управления участниками процесса, осмотрами, экспертизами/запросами и вещдоками."""

    @staticmethod
    def save_participant(
        session: Session,
        participant: Optional[Participant],
        data: Dict[str, Any],
        employee_id: Optional[str],
        case_id: Optional[str] = None,
        material_id: Optional[str] = None,
    ) -> Participant:
        """Создаёт или обновляет карточку участника уголовного процесса или проверки КУСП."""
        if participant is None:
            participant = Participant(case_id=case_id, material_id=material_id, **data)
            session.add(participant)
            session.flush()
            AuditLogger.log_create(session, participant, employee_id, case_id)
        else:
            for k, v in data.items():
                setattr(participant, k, v)
            AuditLogger.log_update(session, participant, employee_id, case_id)
        session.commit()
        return participant

    @staticmethod
    def add_inspection(
        session: Session,
        data: Dict[str, Any],
        employee_id: Optional[str],
        case_id: Optional[str] = None,
        material_id: Optional[str] = None,
    ) -> Inspection:
        """Регистрирует протокол следственного осмотра (ст. 176–178 УПК РФ)."""
        insp = Inspection(case_id=case_id, material_id=material_id, **data)
        session.add(insp)
        session.flush()
        AuditLogger.log_create(session, insp, employee_id, case_id)
        session.commit()
        return insp

    @staticmethod
    def add_examination(
        session: Session,
        data: Dict[str, Any],
        employee_id: Optional[str],
        case_id: Optional[str] = None,
        material_id: Optional[str] = None,
    ) -> Examination:
        """Регистрирует судебную экспертизу или ведомственный запрос с расчётом планового срока ответа."""
        if not data.get("expected_date"):
            base_d = data.get("appointment_date") or date.today()
            data["expected_date"] = base_d + timedelta(days=20)
        exam = Examination(case_id=case_id, material_id=material_id, **data)
        session.add(exam)
        session.flush()
        AuditLogger.log_create(session, exam, employee_id, case_id)
        session.commit()
        return exam

    @staticmethod
    def save_evidence(
        session: Session,
        evidence_obj: Optional[Evidence],
        data: Dict[str, Any],
        employee_id: Optional[str],
        case_id: Optional[str] = None,
        material_id: Optional[str] = None,
    ) -> Evidence:
        """Создаёт или обновляет запись о вещественном доказательстве / изъятом предмете."""
        if evidence_obj is None:
            evidence_obj = Evidence(case_id=case_id, material_id=material_id, **data)
            session.add(evidence_obj)
            session.flush()
            AuditLogger.log_create(session, evidence_obj, employee_id, case_id)
        else:
            for k, v in data.items():
                setattr(evidence_obj, k, v)
            AuditLogger.log_update(session, evidence_obj, employee_id, case_id)
        session.commit()
        return evidence_obj

    @staticmethod
    def get_custody_control_list(session: Session) -> List[Dict[str, Any]]:
        """Возвращает список подозреваемых/обвиняемых под стражей или домашним арестом с контролем -7 суток."""
        parts = session.query(Participant).filter(
            Participant.is_deleted.is_(False),
            Participant.measure_deadline.isnot(None),
        ).all()
        rows: List[Dict[str, Any]] = []
        for p in sorted(parts, key=lambda x: x.measure_deadline):
            if not p.case or p.case.is_deleted or p.case.status != "in_progress":
                continue
            petition_dl = DeadlineCalculator.get_custody_petition_deadline(p.measure_deadline)
            ind_text, color = DeadlineCalculator.get_deadline_indicator(petition_dl)
            rows.append({
                "case_id": p.case.id,
                "case_number": p.case.case_number,
                "full_name": p.full_name,
                "measure": p.preventive_measure or "—",
                "measure_deadline": p.measure_deadline.strftime("%d.%m.%Y"),
                "petition_deadline": ind_text,
                "color": color,
                "investigator": p.case.lead_investigator.full_name if p.case.lead_investigator else "—",
            })
        return rows

    @staticmethod
    def get_all_evidence_registry(
        session: Session,
        category_filter: str = "all",
        scope_filter: str = "all",
        search_text: str = "",
    ) -> List[Dict[str, Any]]:
        """Формирует сводный реестр вещдоков по отделу (в производстве и в архиве)."""
        q = session.query(Evidence).filter(Evidence.is_deleted.is_(False))
        if category_filter != "all":
            q = q.filter(Evidence.storage_category == category_filter)

        s_low = (search_text or "").strip().lower()
        result: List[Dict[str, Any]] = []
        for ev in q.all():
            c: Optional[CriminalCase] = ev.case
            if c and c.is_deleted:
                continue
            is_active_case = bool(c and c.status == "in_progress")
            if scope_filter == "in_progress" and not is_active_case:
                continue
            if scope_filter == "archive" and is_active_case:
                continue

            case_num = c.case_number if c else (f"КУСП № {ev.material.kusp_number}" if ev.material else "—")
            if s_low and s_low not in (ev.item_name or "").lower() and s_low not in (ev.individual_features or "").lower() and s_low not in case_num.lower():
                continue

            result.append({
                "evidence_id": ev.id,
                "case_id": c.id if c else None,
                "case_number": case_num,
                "case_status": c.status if c else "in_check",
                "item_name": ev.item_name,
                "storage_category": ev.storage_category,
                "storage_label": STORAGE_CATEGORY_LABELS.get(ev.storage_category, ev.storage_category),
                "status": ev.status,
                "features": ev.individual_features or "",
            })
        return result
