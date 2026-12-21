#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=========================
Created on 06.12.2026
Last_edit: 13.12.2026
@author: andrej (andmoni@yandex.ru)
=========================
"""

import shutil
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from sqlalchemy import or_
from sqlalchemy.orm import Session

from sours.core.audit_logger import AuditLogger
from sours.core.settings_service import SettingsService
from sours.models.user import User
from sours.models.criminal_case import CriminalCase
from sours.models.crime_episode import CrimeEpisode
from sours.models.inspection_material import InspectionMaterial
from sours.models.material_decision import MaterialDecision
from sours.models.work_plan import WorkPlan
from sours.models.case_inventory import CaseInventory
from sours.services.deadline_calculator import DeadlineCalculator
from sours.services.docx_helper import DocxHelper
from sours.services.inventory_service import InventoryService
from sours.services.uk_jurisdiction_service import UkJurisdictionService

class MaterialService:
    """Сервис досудебной проверки КУСП: сроки, продления, план проверки, опись и возбуждение УД."""

    @staticmethod
    def get_filtered_materials(
        session: Session,
        current_user: User,
        show_all_department: bool = False,
        status_filter: str = "in_check_all",
        search_text: str = "",
    ) -> List[InspectionMaterial]:
        """Возвращает отфильтрованный список материалов проверки КУСП."""
        q = session.query(InspectionMaterial).filter(InspectionMaterial.is_deleted.is_(False))
        if not show_all_department and current_user.role in ("investigator", "inquirer"):
            q = q.filter(InspectionMaterial.assignee_id == current_user.employee_id)

        if status_filter == "in_check_all":
            q = q.filter(InspectionMaterial.status.in_(("in_check", "extended_10", "extended_30")))
        elif status_filter and status_filter != "all":
            q = q.filter(InspectionMaterial.status == status_filter)

        txt = (search_text or "").strip()
        if txt:
            like_p = f"%{txt}%"
            q = q.filter(
                or_(
                    InspectionMaterial.kusp_number.ilike(like_p),
                    InspectionMaterial.applicant.ilike(like_p),
                    InspectionMaterial.summary.ilike(like_p),
                )
            )
        return q.order_by(InspectionMaterial.check_deadline.asc()).all()

    @staticmethod
    def _seed_initial_check_plan(session: Session, material: InspectionMaterial, employee_id: Optional[str]) -> None:
        """Создаёт базовый план проверки сообщения о преступлении при регистрации нового материала КУСП."""
        base_dt = material.kusp_datetime or datetime.now()
        steps = [
            (0, "Получить подробное объяснение от заявителя и очевидцев происшествия"),
            (1, "Провести осмотр места происшествия (ст. 176 УПК РФ), изъять следы и документы"),
            (1, "Направить запросы и истребовать документы, подтверждающие событие и размер ущерба"),
            (2, "Получить объяснение от лица, в отношении которого проводится проверка"),
            (2, "Принять процессуальное решение в порядке ст. 145 УПК РФ"),
        ]
        for add_days, title in steps:
            wp = WorkPlan(
                material_id=material.id,
                action_title=title,
                scheduled_datetime=base_dt + timedelta(days=add_days, hours=2),
                duration_minutes=60,
                assignee_id=employee_id,
                is_completed=False,
            )
            session.add(wp)

    @classmethod
    def save_material(
        cls,
        session: Session,
        material: Optional[InspectionMaterial],
        data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> InspectionMaterial:
        """Создаёт новый материал проверки КУСП (с планом проверки и описью) или сохраняет изменения."""
        uk_code = int(data.get("uk_code") or 1580010)
        rule = UkJurisdictionService.get_rule_by_code(uk_code)
        sev = rule.get("severity", "medium")
        kusp_dt: datetime = data.get("kusp_datetime") or datetime.now()
        stat_lim = DeadlineCalculator.calculate_statute_of_limitations(kusp_dt.date(), sev)

        is_new = material is None
        if is_new:
            material = InspectionMaterial(
                kusp_number=data["kusp_number"],
                kusp_datetime=kusp_dt,
                check_grounds=data.get("check_grounds"),
                applicant=data.get("applicant"),
                crime_place=data.get("crime_place"),
                crime_datetime=data.get("crime_datetime") or kusp_dt,
                uk_code=uk_code,
                uk_points=data.get("uk_points"),
                crime_severity=sev,
                statute_of_limitations_date=stat_lim,
                summary=data.get("summary"),
                assignee_id=data.get("assignee_id") or employee_id,
                status="in_check",
                check_deadline=kusp_dt.date() + timedelta(days=3),
            )
            session.add(material)
            session.flush()
            cls._seed_initial_check_plan(session, material, material.assignee_id)
            AuditLogger.log_create(session, material, employee_id)
        else:
            material.kusp_number = data["kusp_number"]
            material.kusp_datetime = kusp_dt
            material.check_grounds = data.get("check_grounds")
            material.applicant = data.get("applicant")
            material.crime_place = data.get("crime_place")
            material.uk_code = uk_code
            material.uk_points = data.get("uk_points")
            material.crime_severity = sev
            material.statute_of_limitations_date = stat_lim
            material.summary = data.get("summary")
            AuditLogger.log_update(session, material, employee_id)

        session.commit()
        return material

    @staticmethod
    def get_current_cycle_extensions(material: InspectionMaterial) -> Set[str]:
        """Возвращает множество уже использованных продлений ('extend_10', 'extend_30') в текущем цикле."""
        decs = sorted([d for d in material.decisions if not d.is_deleted], key=lambda x: (x.decision_date, x.created_at))
        used: Set[str] = set()
        for d in decs:
            if d.decision_type == "cancel_refusal":
                used.clear()
            elif d.decision_type in ("extend_10", "extend_30"):
                used.add(d.decision_type)
        return used

    @classmethod
    def add_decision(
        cls,
        session: Session,
        material: InspectionMaterial,
        data: Dict[str, Any],
        employee_id: Optional[str],
    ) -> MaterialDecision:
        """Регистрирует решение по материалу КУСП с контролем однократности продлений по ч. 3 ст. 144 УПК РФ."""
        dtype = data["decision_type"]
        used = cls.get_current_cycle_extensions(material)
        if dtype == "extend_10" and "extend_10" in used:
            raise ValueError("Срок проверки по данному материалу уже продлевался до 10 суток (ч. 3 ст. 144 УПК РФ).")
        if dtype == "extend_30" and "extend_30" in used:
            raise ValueError("Срок проверки по данному материалу уже продлевался до 30 суток (ч. 3 ст. 144 УПК РФ).")

        dec_date: date = data.get("decision_date") or date.today()
        base_kusp = material.kusp_datetime.date()
        new_dl: Optional[date] = data.get("new_deadline_date")

        if dtype == "extend_10":
            material.status = "extended_10"
            new_dl = new_dl or (base_kusp + timedelta(days=10))
            material.check_deadline = new_dl
        elif dtype == "extend_30":
            material.status = "extended_30"
            new_dl = new_dl or (base_kusp + timedelta(days=30))
            material.check_deadline = new_dl
        elif dtype == "cancel_refusal":
            material.status = "in_check"
            material.check_deadline = new_dl or (dec_date + timedelta(days=10))
        elif dtype == "refuse":
            material.status = "refused"
        elif dtype == "transfer":
            material.status = "transferred"

        dec = MaterialDecision(
            material_id=material.id,
            decision_type=dtype,
            decision_date=dec_date,
            grounds_article=data.get("grounds_article"),
            authorized_by_id=data.get("authorized_by_id") or employee_id,
            new_deadline_date=new_dl,
            notes=data.get("notes"),
        )
        session.add(dec)
        session.flush()
        AuditLogger.log_create(session, dec, employee_id)
        session.commit()
        return dec

    @staticmethod
    def generate_cancel_refusal_docx(
        material: InspectionMaterial,
        decision: MaterialDecision,
        current_user: User,
        extra_days: int,
    ) -> Path:
        """Формирует постановление руководителя об отмене отказа в ВУД (ч. 6 ст. 148 УПК РФ) в .docx."""
        emp = current_user.employee
        dept_name = emp.department.name if (emp and emp.department) else "Следственный отдел / Орган дознания"
        chief_line = f"{emp.position} {emp.rank or ''} {emp.full_name}".strip() if emp else "Руководитель"
        dl_str = decision.new_deadline_date.strftime("%d.%m.%Y") if decision.new_deadline_date else "—"

        doc = DocxHelper.create_centered_doc(
            "ПОСТАНОВЛЕНИЕ\nоб отмене постановления об отказе в возбуждении уголовного дела\n"
            "и возвращении материалов для дополнительной проверки\n(в порядке ч. 6 ст. 148 УПК РФ)"
        )
        doc.add_paragraph(f"Дата вынесения: {decision.decision_date.strftime('%d.%m.%Y')} г. | Орган: {dept_name}")
        doc.add_paragraph(
            f"Я, {chief_line}, рассмотрев материал проверки сообщения о преступлении "
            f"КУСП № {material.kusp_number} от {material.kusp_datetime.strftime('%d.%m.%Y')} г. "
            f"по факту: {material.summary or '—'},"
        )
        doc.add_paragraph().add_run("УСТАНОВИЛ:").bold = True
        doc.add_paragraph(
            f"Ранее по материалу КУСП № {material.kusp_number} было вынесено постановление об отказе "
            f"в возбуждении уголовного дела, которое подлежит отмене как преждевременное и необоснованное. "
            f"Основания отмены: {decision.notes or 'неполнота проведённой досудебной проверки'}."
        )
        doc.add_paragraph().add_run("ПОСТАНОВИЛ:").bold = True
        doc.add_paragraph(
            f"1. Постановление об отказе в возбуждении уголовного дела по материалу КУСП № {material.kusp_number} — отменить.\n"
            f"2. Возвратить материал для проведения дополнительной проверки, установив срок проверки "
            f"{extra_days} суток — до {dl_str} г. включительно."
        )
        doc.add_paragraph(f"\n{chief_line}")

        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}"
        out_path = kusp_dir / f"Постановление_отмена_отказа_КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}.docx"
        return DocxHelper.finalize_and_save(doc, out_path)

    @staticmethod
    def transfer_material_to_employee(
        session: Session,
        material: InspectionMaterial,
        new_employee_id: str,
        current_user: User,
    ) -> None:
        """Передаёт материал проверки КУСП в производство другому сотруднику подразделения."""
        material.assignee_id = new_employee_id
        dec = MaterialDecision(
            material_id=material.id,
            decision_type="reassigned",
            decision_date=date.today(),
            grounds_article="ст. 144 УПК РФ",
            authorized_by_id=current_user.employee_id,
            notes="Передача материала проверки другому исполнителю",
        )
        session.add(dec)
        AuditLogger.log_update(session, material, current_user.employee_id)
        session.commit()

    @classmethod
    def convert_material_to_case(
        cls,
        session: Session,
        material: InspectionMaterial,
        case_number: str,
        init_dt: datetime,
        init_place: str,
        investigation_form: str,
        is_urgent_157: bool,
        current_user: User,
    ) -> CriminalCase:
        """Преобразует материал КУСП в уголовное дело с переносом участников, осмотров, вещдоков, плана и описи."""
        emp = current_user.employee
        snap = f"{emp.full_name}, {emp.position}" if emp else current_user.login
        deadline = DeadlineCalculator.calculate_initial_deadline(init_dt.date(), investigation_form, is_urgent_157)

        new_case = CriminalCase(
            case_number=case_number,
            initiation_datetime=init_dt,
            initiation_place=init_place,
            initiator_employee_id=current_user.employee_id,
            initiator_snapshot=snap,
            initiation_grounds=f"Сообщение о преступлении КУСП № {material.kusp_number} от {material.kusp_datetime.strftime('%d.%m.%Y')}",
            short_summary=material.summary or f"Преступление по КУСП № {material.kusp_number}",
            full_plot=material.summary,
            lead_investigator_id=material.assignee_id or current_user.employee_id,
            investigation_form=investigation_form,
            is_urgent_157=is_urgent_157,
            status="in_progress",
            current_deadline=deadline,
        )
        session.add(new_case)
        session.flush()

        ep = CrimeEpisode(
            case_id=new_case.id,
            kusp_number=material.kusp_number,
            kusp_date=material.kusp_datetime.date(),
            applicant=material.applicant,
            crime_place=material.crime_place,
            crime_start_datetime=material.crime_datetime or material.kusp_datetime,
            uk_code=material.uk_code or 1580010,
            uk_points=material.uk_points,
            crime_severity=material.crime_severity,
            statute_of_limitations_date=material.statute_of_limitations_date,
        )
        session.add(ep)

        # Переносим участников, осмотры, предметы, пункты плана проверки и позиции описи в новое УД
        for p in material.participants:
            if not p.is_deleted:
                p.case_id = new_case.id
        for ins in material.inspections:
            if not ins.is_deleted:
                ins.case_id = new_case.id
        for ev in material.evidence:
            if not ev.is_deleted:
                ev.case_id = new_case.id
        for wp in session.query(WorkPlan).filter(WorkPlan.material_id == material.id, WorkPlan.is_deleted.is_(False)).all():
            wp.case_id = new_case.id
        for inv in session.query(CaseInventory).filter(CaseInventory.material_id == material.id, CaseInventory.is_deleted.is_(False)).all():
            inv.case_id = new_case.id
        InventoryService.recalculate_all_volumes(session, case_id=new_case.id)

        material.status = "case_initiated"
        material.initiated_case_id = new_case.id
        session.add(MaterialDecision(
            material_id=material.id,
            decision_type="initiate_case",
            decision_date=init_dt.date(),
            grounds_article="ст. 146 УПК РФ",
            authorized_by_id=current_user.employee_id,
            notes=f"Возбуждено уголовное дело № {case_number}",
        ))

        # Копируем все накопленные файлы из папки КУСП в каталог постановлений нового УД
        kusp_dir = SettingsService.get_export_dir() / f"КУСП_{SettingsService.sanitize_folder_name(material.kusp_number)}"
        case_dir = SettingsService.ensure_case_tree(new_case)
        if kusp_dir.exists():
            for f in kusp_dir.rglob("*"):
                if f.is_file():
                    shutil.copy2(str(f), str(case_dir / "постановления" / f.name))

        AuditLogger.log_create(session, new_case, current_user.employee_id, new_case.id)
        session.commit()
        return new_case
